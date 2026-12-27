"""Data classes and exceptions shared by the whole library."""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal


class Ss2vidError(Exception):
    """Base class for every error the library raises on purpose."""


class EncodeError(Ss2vidError):
    """FFmpeg could not produce the video."""


class ConfigError(Ss2vidError):
    """The project has problems; ``issues`` lists all of them."""

    def __init__(self, issues: list[Issue]):
        self.issues = issues
        super().__init__("\n".join(issue.message for issue in issues))


class ConfigChangedError(Ss2vidError):
    """The config file changed on disk after it was loaded."""


class VoiceError(Ss2vidError):
    """The voice engine is missing, not ready or failed."""


class RenderCancelled(Ss2vidError):
    """The caller asked for the render to stop."""


StepKey = tuple[int, int]  # (scene, step), counted from 1; a title card's only step is 1


@dataclass(frozen=True)
class Box:
    x: float
    y: float
    w: float
    h: float


@dataclass(frozen=True)
class Issue:
    level: Literal["error", "warning"]
    message: str
    scene: int | None = None
    step: int | None = None
    field: str | None = None


@dataclass
class Subtitle:
    text: str | None = None  # None: use the narration
    position: Literal["auto", "top", "bottom"] = "auto"
    visible: bool = True


@dataclass
class Step:
    say: str | None = None
    focus: Box | None = None  # in pixels of the original screenshot
    effects: tuple[str, ...] = ()
    subtitle: Subtitle = field(default_factory=Subtitle)
    duration: float | None = None


@dataclass
class Scene:
    """A title card (``title``) or a screenshot (``image``)."""

    title: str | None = None
    tagline: str | None = None
    image: Path | None = None
    steps: list[Step] = field(default_factory=lambda: [Step()])


@dataclass
class Voice:
    engine: str = "kokoro"
    name: str | None = None
    speed: float = 1.0


@dataclass
class Logo:
    image: Path
    corner: Literal["top-left", "top-right", "bottom-left", "bottom-right"] = "top-right"


@dataclass
class Style:
    accent: str = "#3B82F6"
    background: str = "#0F172A"
    text: str = "#FFFFFF"
    font: Path | None = None


@dataclass
class Project:
    scenes: list[Scene]
    output: Path = Path("demo.mp4")
    size: tuple[int, int] = (1920, 1080)
    fps: int = 30
    voice: Voice = field(default_factory=Voice)
    logo: Logo | None = None
    style: Style = field(default_factory=Style)
    # Where the project was loaded from, kept so that saving preserves comments and spots outside changes.
    _source: Any = field(default=None, repr=False, compare=False)

    def set_text(self, scene: int, step: int | None, field: str, value: str | None) -> None:
        """Change ``title``, ``tagline``, ``say`` or ``subtitle``. ``step`` is ignored for the first two."""
        from .config import set_text
        set_text(self, scene, step, field, value)

    def set_effects(self, scene: int, step: int, effects: Iterable[str], focus: Box | None) -> None:
        """Set a screenshot step's effects ("zoom", "highlight", "blur") and the focus area they apply to.

        Raises ValueError, changing nothing, if an effect has no focus area or the area is outside the screenshot.
        """
        from .config import set_effects
        set_effects(self, scene, step, effects, focus)

    def add_scene(self, *, title: str | None = None, image: str | Path | None = None, after: int | None = None) -> int:
        """Add a title card or a screenshot behind scene ``after`` (0: first, None: last). Returns its number.

        A relative image path starts from the config file's folder.
        """
        from .config import add_scene
        return add_scene(self, title, image, after)

    def add_step(self, scene: int) -> int:
        """Add an empty step at the end of a screenshot scene. Returns its number."""
        from .config import add_step
        return add_step(self, scene)

    def move_scene(self, scene: int, to: int) -> None:
        """Move a scene to position ``to``. The others keep their order."""
        from .config import move_scene
        move_scene(self, scene, to)

    def move_step(self, scene: int, step: int, to: int) -> None:
        """Move a step to position ``to`` within its scene."""
        from .config import move_step
        move_step(self, scene, step, to)

    def remove_scene(self, scene: int) -> None:
        """Remove a scene, but not its image file. Raises ValueError for the only scene."""
        from .config import remove_scene
        remove_scene(self, scene)

    def remove_step(self, scene: int, step: int) -> None:
        """Remove a step. Raises ValueError for the only step of a scene."""
        from .config import remove_step
        remove_step(self, scene, step)

    def save(self, path: str | Path | None = None) -> None:
        """Write edits back to the loaded file, or the whole project to ``path``.

        Saving back writes only the changes made with this class's methods. After setting attributes yourself, pass a
        new ``path``.
        """
        from .config import save
        save(self, path)

    def validate(self) -> list[Issue]:
        """Every error and warning, errors first."""
        from .checks import check_project
        return check_project(self)
