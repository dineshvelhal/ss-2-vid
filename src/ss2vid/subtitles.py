"""Split narration into subtitles, decide where they go, and write them to an SRT file."""
from __future__ import annotations

from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from typing import Literal

from PIL import ImageFont

from .models import Box, Project, Step, Style, Subtitle
from .timeline import Timeline

MAX_WIDTH = 0.8  # of the frame
LINE_HEIGHT = 1.3  # of the font size
PADDING = 24  # at 1080p, like MARGIN
MARGIN = 48


@dataclass(frozen=True)
class Cue:
    start: float
    end: float
    text: str  # one or two lines
    scene: int
    step: int


def load_font(style: Style, size: int) -> ImageFont.FreeTypeFont:
    if style.font:
        return ImageFont.truetype(str(style.font), size)
    with resources.as_file(resources.files("ss2vid") / "assets" / "Inter.ttf") as path:
        font = ImageFont.truetype(str(path), size)
    font.set_variation_by_name("Medium")
    return font


def subtitle_font(style: Style, size: tuple[int, int]) -> ImageFont.FreeTypeFont:
    return load_font(style, round(size[1] / 27))


def subtitle_text(step: Step) -> str | None:
    return (step.subtitle.text or step.say) if step.subtitle.visible else None


def step_parts(step: Step, font: ImageFont.FreeTypeFont, size: tuple[int, int]) -> list[str]:
    text = subtitle_text(step)
    width = size[0] * MAX_WIDTH - 2 * PADDING * size[1] / 1080  # the panel, not the text, is MAX_WIDTH wide
    return split_text(text, font, width) if text else []


def split_text(text: str, font: ImageFont.FreeTypeFont, max_width: float) -> list[str]:
    """Break ``text`` into parts of at most two lines, each line no wider than ``max_width``."""
    lines, line = [], ""
    for word in text.split():
        candidate = f"{line} {word}" if line else word
        if font.getlength(candidate) <= max_width:
            line = candidate
            continue
        if line:
            lines.append(line)
        while font.getlength(word) > max_width:
            fits = 1
            while fits < len(word) - 1 and font.getlength(word[:fits + 1]) <= max_width:
                fits += 1
            lines.append(word[:fits])
            word = word[fits:]
        line = word
    if line:
        lines.append(line)
    plain = " ".join(text.split())
    return ["\n".join(_balance(lines[n:n + 2], plain, font, max_width)) for n in range(0, len(lines), 2)]


def _balance(lines: list[str], text: str, font: ImageFont.FreeTypeFont, max_width: float) -> list[str]:
    """Move words so that two lines have similar lengths, instead of leaving one word on its own."""
    joined = " ".join(lines)
    if len(lines) < 2 or joined not in text:  # the lines are pieces of one long word
        return lines
    words = joined.split()
    breaks = [(" ".join(words[:n]), " ".join(words[n:])) for n in range(1, len(words))]
    widths = {pair: (font.getlength(pair[0]), font.getlength(pair[1])) for pair in breaks}
    fitting = [pair for pair in breaks if max(widths[pair]) <= max_width]
    return list(min(fitting, key=lambda pair: abs(widths[pair][0] - widths[pair][1])))


def build_cues(project: Project, timeline: Timeline) -> list[Cue]:
    font = subtitle_font(project.style, project.size)
    cues = []
    for span in timeline.spans:
        parts = step_parts(project.scenes[span.scene - 1].steps[span.step - 1], font, project.size)
        total = sum(len(part) for part in parts)
        start, done = span.speech_start, 0
        for part in parts:
            done += len(part)
            end = span.speech_start + (span.speech_end - span.speech_start) * done / total
            cues.append(Cue(start, end, part, span.scene, span.step))
            start = end
    return cues


def panel_box(text: str, font: ImageFont.FreeTypeFont, size: tuple[int, int],
              position: Literal["top", "bottom"]) -> Box:
    """The panel behind a subtitle, in output pixels."""
    scale = size[1] / 1080
    lines = text.split("\n")
    w = max(font.getlength(line) for line in lines) + 2 * PADDING * scale
    h = len(lines) * font.size * LINE_HEIGHT + 2 * PADDING * scale
    y = MARGIN * scale if position == "top" else size[1] - MARGIN * scale - h
    return Box((size[0] - w) / 2, y, w, h)


def overlaps(a: Box, b: Box) -> bool:
    return a.x < b.x + b.w and b.x < a.x + a.w and a.y < b.y + b.h and b.y < a.y + a.h


def choose_position(subtitle: Subtitle, parts: list[str], focus: Box | None, font: ImageFont.FreeTypeFont,
                    size: tuple[int, int]) -> tuple[Literal["top", "bottom"], bool]:
    """Where all of a step's subtitles go, and whether they cover ``focus`` (in output pixels)."""
    def covers(position: Literal["top", "bottom"]) -> bool:
        return focus is not None and any(overlaps(panel_box(part, font, size, position), focus) for part in parts)

    if subtitle.position != "auto":
        return subtitle.position, covers(subtitle.position)
    if covers("bottom") and not covers("top"):
        return "top", False
    return "bottom", covers("bottom")


def write_srt(cues: list[Cue], path: Path) -> None:
    def stamp(seconds: float) -> str:
        ms = round(seconds * 1000)
        return f"{ms // 3_600_000:02}:{ms // 60_000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"

    text = "".join(f"{n}\n{stamp(cue.start)} --> {stamp(cue.end)}\n{cue.text}\n\n"
                   for n, cue in enumerate(cues, start=1))
    Path(path).write_text(text, encoding="utf-8", newline="\n")
