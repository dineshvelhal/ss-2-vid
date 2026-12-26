"""Find problems in a project before any rendering starts."""
from __future__ import annotations

from collections.abc import Collection
from pathlib import Path

from PIL import Image, ImageFont

from .config import EFFECTS
from .draw import image_size, load_logo, logo_box, on_screen, plan_scene
from .framing import MAX_ENLARGE, focus_view, full_view, to_stage
from .models import Box, Issue, Project, Scene
from .subtitles import choose_position, load_font, overlaps, step_parts, subtitle_font
from .voice import ENGINES


def check_project(project: Project, only: Collection[int] | None = None,
                  skip: Collection[int] = ()) -> list[Issue]:
    """Check the shared settings and every scene, or ``only`` some scenes, or all but ``skip``."""
    checker = _Checker(project)
    checker.settings()
    for number, scene in enumerate(project.scenes, start=1):
        if (only is None or number in only) and number not in skip:
            checker.scene(number, scene)
    return sorted(checker.issues, key=lambda issue: issue.level != "error")


def _image_problem(path: Path) -> str | None:
    if not path.is_file():
        return f"{path.name} was not found in {path.parent}"
    try:
        with Image.open(path) as image:
            image.load()  # finds damaged files that open normally
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        return f"{path.name} is not a readable image"
    return None


class _Checker:
    def __init__(self, project: Project):
        self.project = project
        self.issues: list[Issue] = []
        self.logo: Box | None = None
        self.font: ImageFont.FreeTypeFont | None = None

    def add(self, level: str, message: str, scene: int | None = None, step: int | None = None,
            field: str | None = None) -> None:
        prefix = f"Scene {scene}, step {step}: " if step else f"Scene {scene}: " if scene else ""
        self.issues.append(Issue(level, prefix + message, scene, step, field))

    def settings(self) -> None:
        project = self.project
        if not project.scenes:
            self.add("error", "The project needs at least one scene.", field="scenes")
        if Path(project.output).suffix.lower() != ".mp4":
            self.add("error", f"The output file must end in .mp4, not '{Path(project.output).name}'.", field="output")
        if project.voice.engine not in ENGINES:
            self.add("error", f"Unknown voice engine '{project.voice.engine}'. "
                              f"Available: {', '.join(sorted(ENGINES))}.", field="voice")
        try:
            self.font = subtitle_font(project.style, project.size)
        except OSError:
            self.add("error", f"The font {project.style.font} was not found or is not a font file.", field="font")
        if project.logo:
            if problem := _image_problem(Path(project.logo.image)):
                self.add("error", f"The logo {problem}.", field="logo")
            else:
                self.logo = logo_box(project.logo, load_logo(project.logo, project.size), project.size)

    def scene(self, number: int, scene: Scene) -> None:
        before = len(self.issues)
        if (scene.title is None) == (scene.image is None):
            self.add("error", "a scene needs either title or image, and not both.", number)
            return
        self.letters(number, scene)
        if scene.image is None:
            return
        path = Path(scene.image)
        if problem := _image_problem(path):
            self.add("error", problem + ".", number, field="image")
            return
        self.steps(number, scene, path)
        if any(issue.level == "error" for issue in self.issues[before:]) or self.font is None:
            return
        self.picture(number, scene, path)

    def letters(self, number: int, scene: Scene) -> None:
        """Warn about characters that the font would show as empty boxes."""
        if self.font is None:
            return
        texts = [scene.title, scene.tagline]
        texts += [step.subtitle.text or step.say for step in scene.steps if step.subtitle.visible]
        small = load_font(self.project.style, 20)
        missing = bytes(small.getmask("\U0010ffff"))
        unknown = sorted({c for text in texts if text for c in text
                          if ord(c) > 126 and not c.isspace() and bytes(small.getmask(c)) == missing})
        if unknown:
            self.add("warning", f"the font can't show {' '.join(unknown)}, so an empty box will appear instead.",
                     number)

    def steps(self, number: int, scene: Scene, path: Path) -> None:
        width, height = image_size(path)
        for n, step in enumerate(scene.steps, start=1):
            if any(effect not in EFFECTS for effect in step.effects):
                self.add("error", f"effect must be one or more of: {', '.join(EFFECTS)}.", number, n, "effect")
            if step.focus is None:
                if step.effects:
                    self.add("error", f"effect {step.effects[0]} needs a focus area.", number, n, "focus")
                continue
            box = step.focus
            for excess, edge in ((box.x + box.w - width, "right"), (box.y + box.h - height, "bottom"),
                                 (-box.x, "left"), (-box.y, "top")):
                if excess > 0:
                    self.add("error", f"focus extends {excess:g} px past the {edge} edge of {path.name} "
                                      f"({width}x{height})", number, n, "focus")

    def picture(self, number: int, scene: Scene, path: Path) -> None:
        size = self.project.size
        plan = plan_scene(scene, size)
        if plan.padded:
            self.add("warning", f"{path.name} doesn't have the video's 16:9 shape, so the whole screenshot is shown "
                                "with the background colour around it.", number, field="image")
        sharper = "Use a higher-resolution screenshot, such as one taken at 2x scaling."
        if size[0] / plan.stage_size[0] > MAX_ENLARGE:
            self.add("warning", f"{path.name} is small for this video and will look soft. {sharper}", number,
                     field="image")
        for n, step in enumerate(scene.steps, start=1):
            if step.focus is None:
                continue
            view = full_view(plan)
            if "zoom" in step.effects:
                view, limited = focus_view(plan, step.focus, size)
                if limited:
                    self.add("warning", f"the zoom was reduced to keep the picture sharp. {sharper}", number, n, "focus")
            seen = on_screen(to_stage(plan, step.focus), view, size)
            parts = step_parts(step, self.font, size)
            if parts and choose_position(step.subtitle, parts, seen, self.font, size)[1]:
                self.add("warning", "the subtitle covers part of the focus area.", number, n, "subtitle")
            if self.logo and overlaps(self.logo, seen):
                self.add("warning", "the logo covers part of the focus area.", number, n, "logo")
