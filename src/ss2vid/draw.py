"""Draw the picture for any moment of the video."""
from __future__ import annotations

from collections import OrderedDict
from collections.abc import Hashable
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageOps

from .framing import FramePlan, blend_views, full_view, plan_frame, step_views, to_stage
from .models import Box, Logo, Project, Scene
from .subtitles import (LINE_HEIGHT, MAX_WIDTH, Cue, choose_position, load_font, panel_box, split_text, step_parts,
                        subtitle_font)
from .timeline import Crossfade, Span, Timeline

FADE = 0.3  # seconds for an effect to appear or disappear
LOGO_SHARE = 0.08  # of the frame's width and height
# Sizes in pixels at 1080p
LOGO_MARGIN = 32
HIGHLIGHT_GAP, HIGHLIGHT_LINE, OUTLINE_LINE, CORNER = 6, 5, 3, 12
BLUR_RADIUS = 12
PANEL_OPACITY = 0.82
SMOOTH = 4  # shapes are drawn this many times larger, then reduced

ORIENTATION = 274  # EXIF tag


# ---------------------------------------------------------------- files

def load_image(path: Path, background: str) -> Image.Image:
    """An upright RGB image, with any transparency on the background colour."""
    with Image.open(path) as opened:
        image = ImageOps.exif_transpose(opened)
        if image.has_transparency_data:
            image = image.convert("RGBA")
            image = Image.alpha_composite(Image.new("RGBA", image.size, background), image)
        return image.convert("RGB")


def image_size(path: Path) -> tuple[int, int]:
    """The upright size, without reading the whole image."""
    with Image.open(path) as image:
        width, height = image.size
        return (height, width) if image.getexif().get(ORIENTATION, 1) >= 5 else (width, height)


def plan_scene(scene: Scene, out_size: tuple[int, int]) -> FramePlan:
    return plan_frame(image_size(scene.image), out_size, [step.focus for step in scene.steps if step.focus])


def plan_scenes(project: Project) -> dict[int, FramePlan]:
    """How each screenshot scene fits the frame, by scene number."""
    return {n: plan_scene(scene, project.size) for n, scene in enumerate(project.scenes, start=1)
            if scene.image is not None}


def load_logo(logo: Logo, size: tuple[int, int]) -> Image.Image:
    with Image.open(logo.image) as opened:
        image = ImageOps.exif_transpose(opened).convert("RGBA")
    image.thumbnail((int(size[0] * LOGO_SHARE), int(size[1] * LOGO_SHARE)), Image.Resampling.LANCZOS)
    return image


def logo_box(logo: Logo, image: Image.Image, size: tuple[int, int]) -> Box:
    margin = round(LOGO_MARGIN * size[1] / 1080)
    x = margin if logo.corner.endswith("left") else size[0] - margin - image.width
    y = margin if logo.corner.startswith("top") else size[1] - margin - image.height
    return Box(x, y, image.width, image.height)


def on_screen(box: Box, view: Box, size: tuple[int, int]) -> Box:
    """A box in stage pixels, as output pixels under ``view``."""
    scale = size[0] / view.w
    return Box((box.x - view.x) * scale, (box.y - view.y) * scale, box.w * scale, box.h * scale)


# ---------------------------------------------------------------- shapes

def _grow(box: Box, by: float) -> Box:
    return Box(box.x - by, box.y - by, box.w + 2 * by, box.h + 2 * by)


def _keep_sides(line: Box, focus: Box, size: tuple[int, int]) -> Box:
    """Move a line around ``focus`` back into the frame, except on sides where the focus itself is out of view."""
    left = max(line.x, 0) if focus.x > -1 else line.x
    top = max(line.y, 0) if focus.y > -1 else line.y
    right = min(line.x + line.w, size[0]) if focus.x + focus.w < size[0] + 1 else line.x + line.w
    bottom = min(line.y + line.h, size[1]) if focus.y + focus.h < size[1] + 1 else line.y + line.h
    return Box(left, top, right - left, bottom - top)


def _paint_shape(image: Image.Image, box: Box, radius: float, colour: str, opacity: float,
                 line: float | None = None) -> None:
    """Paint a smooth rounded box onto ``image``: filled, or only an outline of width ``line``."""
    left, top = int(box.x // 1) - 1, int(box.y // 1) - 1
    width, height = int(box.w) + 4, int(box.h) + 4
    mask = Image.new("L", (width * SMOOTH, height * SMOOTH), 0)
    shape = [(box.x - left) * SMOOTH, (box.y - top) * SMOOTH,
             (box.x - left + box.w) * SMOOTH - 1, (box.y - top + box.h) * SMOOTH - 1]
    level = round(255 * opacity)
    draw = ImageDraw.Draw(mask)
    if line is None:
        draw.rounded_rectangle(shape, radius * SMOOTH, fill=level)
    else:
        draw.rounded_rectangle(shape, radius * SMOOTH, outline=level, width=max(1, round(line * SMOOTH)))
    image.paste(colour, (left, top, left + width, top + height), mask.resize((width, height), Image.Resampling.BOX))


class Renderer:
    """Draws the pictures of one project. Not safe to share between threads."""

    def __init__(self, project: Project, timeline: Timeline, cues: list[Cue]):
        self.project, self.timeline, self.cues = project, timeline, cues
        self.size = project.size
        self.scale = project.size[1] / 1080
        self.plans = plan_scenes(project)
        self.views = {n: step_views(project.scenes[n - 1], plan, self.size) for n, plan in self.plans.items()}
        self.font = subtitle_font(project.style, self.size)
        self.logo = load_logo(project.logo, self.size) if project.logo else None
        self._stages: OrderedDict[int, dict[str, Image.Image]] = OrderedDict()
        self._cards: dict[int, Image.Image] = {}
        self._positions: dict[tuple[int, int], str] = {}
        self._fade_ends: tuple[tuple[int, int], Image.Image, Image.Image] | None = None

    # ------------------------------------------------------------ public

    def frame(self, t: float) -> Image.Image:
        part = self.timeline.at(t)
        if isinstance(part, Crossfade):
            return self._crossfade(part, t)
        return self._draw(part.scene, *self._state(part, t))

    def state_key(self, t: float) -> Hashable:
        """Two moments with equal keys look identical."""
        part = self.timeline.at(t)
        if isinstance(part, Crossfade):
            return "crossfade", part.from_scene, t
        view, effects, cue = self._state(part, t)
        seen = tuple((name, self._focus(part.scene, step), strength) for name, step, strength in effects)
        return part.scene, view, seen, cue

    def still(self, scene: int, step: int, outline: bool = False) -> Image.Image:
        """One step once everything has settled, with its first subtitle."""
        effects = tuple((name, step, 1.0) for name in self._effects(scene, step))
        cue = next((cue for cue in self.cues if (cue.scene, cue.step) == (scene, step)), None)
        view = self.views[scene][step - 1] if scene in self.views else None
        if outline and self._focus(scene, step) and not any(name == "highlight" for name, _, _ in effects):
            effects += (("outline", step, 1.0),)
        return self._draw(scene, view, effects, cue)

    # ------------------------------------------------------------ what is on screen

    def _effects(self, scene: int, step: int) -> tuple[str, ...]:
        # Blur goes first so that it never softens the highlight.
        return tuple(name for name in ("blur", "highlight") if name in self.project.scenes[scene - 1].steps[step - 1].effects)

    def _focus(self, scene: int, step: int) -> Box | None:
        focus = self.project.scenes[scene - 1].steps[step - 1].focus
        return to_stage(self.plans[scene], focus) if focus and scene in self.plans else None

    def _state(self, span: Span, t: float) -> tuple[Box | None, tuple[tuple[str, int, float], ...], Cue | None]:
        """The view, the effects as (name, step it belongs to, strength), and the subtitle at ``t``."""
        t += 1e-6  # as in Timeline.at
        scene, step = span.scene, span.step
        cue = next((c for c in self.cues if (c.scene, c.step) == (scene, step) and c.start <= t < c.end), None)
        if scene not in self.views:
            return None, (), cue
        settled = self.views[scene][step - 1]
        previous = self.views[scene][step - 2] if step > 1 else full_view(self.plans[scene])
        moved = 1.0 if t >= span.move_end else (t - span.start) / (span.move_end - span.start)
        view = blend_views(previous, settled, moved)

        now, before = self._effects(scene, step), self._effects(scene, step - 1) if step > 1 else ()
        same_focus = step > 1 and self._focus(scene, step) == self._focus(scene, step - 1)
        appearing = min(1.0, max(0.0, (t - span.move_end) / FADE))
        fading = max(0.0, 1.0 - (t - span.start) / FADE)
        effects = []
        for name in ("blur", "highlight"):
            kept = same_focus and name in now and name in before
            if name in before and not kept and fading > 0.001:
                effects.append((name, step - 1, round(fading, 3)))
            if name in now and (kept or appearing > 0.001):
                effects.append((name, step, 1.0 if kept else round(appearing, 3)))
        return view, tuple(effects), cue

    # ------------------------------------------------------------ drawing

    def _draw(self, scene: int, view: Box | None, effects: tuple[tuple[str, int, float], ...],
              cue: Cue | None) -> Image.Image:
        if view is None:
            image = self._card(scene).copy()
        else:
            image = self._look(self._stage(scene)["sharp"], view)
            for name, step, strength in effects:
                self._effect(image, scene, view, name, on_screen(self._focus(scene, step), view, self.size), strength)
            if self.logo is not None:
                box = logo_box(self.project.logo, self.logo, self.size)
                image.paste(self.logo, (box.x, box.y), self.logo)
        if cue is not None:
            self._subtitle(image, cue)
        return image

    def _look(self, stage: Image.Image, view: Box) -> Image.Image:
        return stage.resize(self.size, Image.Resampling.BICUBIC,
                            box=(view.x, view.y, view.x + view.w, view.y + view.h))

    def _stage(self, scene: int) -> dict[str, Image.Image]:
        """The screenshot fitted to the video's shape. Only two are kept, enough for a crossfade."""
        if scene not in self._stages:
            plan = self.plans[scene]
            stage = Image.new("RGB", plan.stage_size, self.project.style.background)
            stage.paste(load_image(self.project.scenes[scene - 1].image, self.project.style.background), plan.offset)
            self._stages[scene] = {"sharp": stage}
            while len(self._stages) > 2:
                self._stages.popitem(last=False)
        self._stages.move_to_end(scene)
        return self._stages[scene]

    def _effect(self, image: Image.Image, scene: int, view: Box, name: str, focus: Box, strength: float) -> None:
        radius = CORNER * self.scale
        if name == "blur":
            stage = self._stage(scene)
            if "blurred" not in stage:
                amount = BLUR_RADIUS * self.scale * stage["sharp"].width / self.size[0]
                stage["blurred"] = stage["sharp"].filter(ImageFilter.GaussianBlur(amount))
            blurred = Image.blend(image, self._look(stage["blurred"], view), strength)
            keep = Image.new("L", self.size, 0)
            _paint_shape(keep, focus, 0, 255, 1.0)
            blurred.paste(image, (0, 0), keep)
            image.paste(blurred)
            return
        line = HIGHLIGHT_LINE * self.scale if name == "highlight" else max(2.0, OUTLINE_LINE * self.scale)
        gap = HIGHLIGHT_GAP * self.scale + line
        _paint_shape(image, _keep_sides(_grow(focus, gap), focus, self.size), radius, self.project.style.accent, strength, line)

    def _subtitle(self, image: Image.Image, cue: Cue) -> None:
        style = self.project.style
        box = panel_box(cue.text, self.font, self.size, self._position(cue.scene, cue.step))
        _paint_shape(image, box, CORNER * self.scale, style.background, PANEL_OPACITY)
        self._lines(image, cue.text.split("\n"), self.font, box.y + box.h / 2, style.text)

    def _position(self, scene: int, step: int) -> str:
        if (scene, step) not in self._positions:
            item = self.project.scenes[scene - 1].steps[step - 1]
            focus = self._focus(scene, step)
            seen = on_screen(focus, self.views[scene][step - 1], self.size) if focus else None
            parts = step_parts(item, self.font, self.size)
            self._positions[scene, step] = choose_position(item.subtitle, parts, seen, self.font, self.size)[0]
        return self._positions[scene, step]

    def _lines(self, image: Image.Image, lines: list[str], font, middle: float, colour: str) -> None:
        height = font.size * LINE_HEIGHT
        draw = ImageDraw.Draw(image)
        for n, line in enumerate(lines):
            draw.text((self.size[0] / 2, middle + (n - (len(lines) - 1) / 2) * height), line, colour, font, "mm")

    def _card(self, scene: int) -> Image.Image:
        if scene in self._cards:
            return self._cards[scene]
        item, style = self.project.scenes[scene - 1], self.project.style
        image = Image.new("RGB", self.size, style.background)
        shrink = 1.0
        while True:  # a very long title gets smaller until it fits
            title_font = load_font(style, max(8, round(self.size[1] / 12 * shrink)))
            tag_font = load_font(style, max(8, round(self.size[1] / 24 * shrink)))
            title, tagline = (
                "\n".join(split_text(text or "", font, self.size[0] * MAX_WIDTH)).splitlines()
                for text, font in ((item.title, title_font), (item.tagline, tag_font)))
            title_h = len(title) * title_font.size * LINE_HEIGHT
            tag_h = len(tagline) * tag_font.size * LINE_HEIGHT
            gap = tag_font.size * 0.6 if tagline else 0
            if title_h + gap + tag_h <= self.size[1] * 0.6 or shrink < 0.2:
                break
            shrink *= 0.85
        top = (self.size[1] - title_h - gap - tag_h) / 2
        self._lines(image, title, title_font, top + title_h / 2, style.text)
        soft = Image.blend(Image.new("RGB", (1, 1), style.background), Image.new("RGB", (1, 1), style.text), 0.75)
        self._lines(image, tagline, tag_font, top + title_h + gap + tag_h / 2, soft.getpixel((0, 0)))
        self._cards[scene] = image
        return image

    def _crossfade(self, fade: Crossfade, t: float) -> Image.Image:
        key = (fade.from_scene, fade.to_scene)
        if self._fade_ends is None or self._fade_ends[0] != key:
            last = len(self.project.scenes[fade.from_scene - 1].steps)
            effects = tuple((name, last, 1.0) for name in self._effects(fade.from_scene, last))
            view = self.views[fade.from_scene][-1] if fade.from_scene in self.views else None
            opening = full_view(self.plans[fade.to_scene]) if fade.to_scene in self.plans else None
            self._fade_ends = (key, self._draw(fade.from_scene, view, effects, None),
                               self._draw(fade.to_scene, opening, (), None))
        _, before, after = self._fade_ends
        return Image.blend(before, after, min(1.0, max(0.0, (t - fade.start) / (fade.end - fade.start))))
