"""Read, edit and write project config files."""
from __future__ import annotations

import codecs
import difflib
import hashlib
import io
import math
import os
import re
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any

from ruamel.yaml import YAML
from ruamel.yaml.error import MarkedYAMLError, YAMLError

from .arrange import add_scene_text, add_step_text, move_item, remove_item
from .edit import edit_step, edit_text
from .models import (Box, ConfigChangedError, ConfigError, Issue, Logo, Project, Scene, Step, Style, Subtitle, Voice)

EFFECTS = ("zoom", "highlight", "blur")
POSITIONS = ("auto", "top", "bottom")
CORNERS = ("top-left", "top-right", "bottom-left", "bottom-right")
PROJECT_KEYS = ("output", "size", "fps", "voice", "logo", "style", "scenes")
CARD_STEP_KEYS = ("say", "subtitle", "duration")
STEP_KEYS = ("say", "focus", "effect", "subtitle", "duration")
CARD_KEYS = ("title", "tagline", *CARD_STEP_KEYS)
SCENE_KEYS = ("image", "steps", *STEP_KEYS)
VOICE_KEYS = ("engine", "name", "speed")
LOGO_KEYS = ("image", "corner")
STYLE_KEYS = ("accent", "background", "text", "font")
SUBTITLE_KEYS = ("text", "position")


@dataclass
class _Source:
    path: Path
    text: str
    digest: str


def _yaml() -> YAML:
    yaml = YAML()
    yaml.width = 10_000  # never re-wrap long narration
    return yaml


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ---------------------------------------------------------------- reading

def load(path: str | Path) -> Project:
    """Read a config file. Raises ConfigError listing every problem found."""
    path = Path(path).resolve()
    try:
        data = path.read_bytes()
        text = data.decode("utf-8-sig")
        document = _yaml().load(text)
    except FileNotFoundError:
        raise ConfigError([Issue("error", f"Config file not found: {path}")]) from None
    except OSError as e:
        raise ConfigError([Issue("error", f"Config file can't be read: {path} ({e.strerror})")]) from e
    except UnicodeDecodeError as e:
        raise ConfigError([Issue("error", f"{path.name} is not saved as UTF-8 text.")]) from e
    except YAMLError as e:
        raise ConfigError([Issue("error", _yaml_problem(path, e))]) from e
    reader = _Reader(path.parent)
    project = reader.project(document)
    if reader.issues:
        # Also check the parts that could be read, so that everything is reported at once.
        from .checks import check_project
        known = {(issue.scene, issue.field) for issue in reader.issues}
        more = [issue for issue in check_project(project, skip={issue.scene for issue in reader.issues if issue.scene})
                if issue.level == "error" and (issue.scene, issue.field) not in known]
        raise ConfigError(sorted(reader.issues + more, key=lambda issue: (issue.scene or 0, issue.step or 0)))
    project._source = _Source(path, text, _digest(data))
    return project


def _yaml_problem(path: Path, error: YAMLError) -> str:
    if isinstance(error, MarkedYAMLError) and error.problem_mark:
        return f"{path.name} is not valid YAML at line {error.problem_mark.line + 1}: {error.problem}"
    return f"{path.name} is not valid YAML (line unknown): {error}"


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


class _Reader:
    """Turns the YAML document into a Project, collecting problems instead of stopping at the first."""

    def __init__(self, folder: Path):
        self.folder = folder
        self.issues: list[Issue] = []
        self.where: tuple[int | None, int | None] = (None, None)

    def problem(self, message: str, field: str | None = None) -> None:
        scene, step = self.where
        prefix = f"Scene {scene}, step {step}: " if step else f"Scene {scene}: " if scene else ""
        self.issues.append(Issue("error", prefix + message, scene, step, field))

    def keys(self, data: dict, allowed: tuple[str, ...], what: str) -> None:
        for key in data:
            if key not in allowed:
                close = difflib.get_close_matches(str(key), allowed, 1)
                hint = f"did you mean '{close[0]}'?" if close else f"allowed: {', '.join(allowed)}."
                self.problem(f"unknown setting '{key}' in {what}; {hint}", str(key))

    def section(self, data: dict, name: str, allowed: tuple[str, ...]) -> dict:
        value = data.get(name)
        if value is None:
            return {}
        if not isinstance(value, dict):
            self.problem(f"{name} must be a group of settings: {', '.join(allowed)}.", name)
            return {}
        self.keys(value, allowed, name)
        return value

    def text(self, data: dict, key: str) -> str | None:
        value = data.get(key)
        if value is None:
            return None
        if not (isinstance(value, str) or _is_number(value)):
            self.problem(f"{key} must be text. Put it in quotes.", key)
            return None
        return str(value).strip() or None

    def choice(self, data: dict, key: str, options: tuple[str, ...], default: str) -> Any:
        value = data.get(key, default)
        if value not in options:
            self.problem(f"{key} must be one of: {', '.join(options)}.", key)
            return default
        return value

    def path(self, data: dict, key: str) -> Path | None:
        value = self.text(data, key)
        return Path(os.path.normpath(self.folder / value)) if value else None

    def project(self, data: Any) -> Project:
        if not isinstance(data, dict):
            self.problem("The config must be a list of settings such as 'scenes:'.")
            return Project([])
        self.keys(data, PROJECT_KEYS, "the config")
        project = Project([], self.path(data, "output") or self.folder / "demo.mp4")
        self.read_size(data, project)
        fps = data.get("fps", project.fps)
        if isinstance(fps, int) and not isinstance(fps, bool) and 1 <= fps <= 60:
            project.fps = fps
        else:
            self.problem("fps must be a whole number from 1 to 60.", "fps")
        project.voice = self.read_voice(data)
        project.logo = self.read_logo(data)
        project.style = self.read_style(data)
        scenes = data.get("scenes")
        if not isinstance(scenes, list) or not scenes:
            self.problem("The config needs at least one scene under 'scenes'.", "scenes")
            return project
        for number, scene in enumerate(scenes, start=1):
            self.where = (number, None)
            project.scenes.append(self.scene(number, scene))
        self.where = (None, None)
        return project

    def read_size(self, data: dict, project: Project) -> None:
        size = data.get("size", project.size)
        if not (isinstance(size, (list, tuple)) and len(size) == 2
                and all(isinstance(v, int) and not isinstance(v, bool) and v > 0 for v in size)
                and abs(size[0] / size[1] - 16 / 9) < 0.01):
            self.problem("size must be [width, height] in a landscape 16:9 shape, such as [1920, 1080].", "size")
        elif size[0] % 2 or size[1] % 2:
            self.problem("size needs an even width and height, such as [1920, 1080].", "size")
        else:
            project.size = (int(size[0]), int(size[1]))

    def read_voice(self, data: dict) -> Voice:
        section = self.section(data, "voice", VOICE_KEYS)
        speed = section.get("speed", 1.0)
        if not _is_number(speed) or not 0.5 <= speed <= 2:
            self.problem("voice speed must be a number between 0.5 and 2.", "voice")
            speed = 1.0
        return Voice(self.text(section, "engine") or "kokoro", self.text(section, "name"), float(speed))

    def read_logo(self, data: dict) -> Logo | None:
        if data.get("logo") is None:
            return None
        section = self.section(data, "logo", LOGO_KEYS)
        image = self.path(section, "image")
        if image is None:
            self.problem("logo needs an image, such as logo: { image: logo.png }.", "logo")
            return None
        return Logo(image, self.choice(section, "corner", CORNERS, "top-right"))

    def read_style(self, data: dict) -> Style:
        section = self.section(data, "style", STYLE_KEYS)
        style = Style(font=self.path(section, "font"))
        for name in ("accent", "background", "text"):
            value = section.get(name)
            if value is None:
                continue
            if isinstance(value, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", value):
                setattr(style, name, str(value))
            else:
                self.problem(f'style {name} must be a colour written as "#RRGGBB", in quotes.', name)
        return style

    def scene(self, number: int, data: Any) -> Scene:
        if not isinstance(data, dict):
            self.problem("a scene must be a group of settings starting with title or image.")
            return Scene()
        if ("title" in data) == ("image" in data):
            self.problem("a scene needs either title or image, and not both.")
            return Scene()
        if "title" in data:
            stray = [key for key in ("steps", "focus", "effect") if key in data]
            if stray:
                self.problem(f"a title card can't have {' or '.join(stray)}.", stray[0])
            self.keys({k: v for k, v in data.items() if k not in stray}, CARD_KEYS, "a title card")
            title = self.text(data, "title")
            if title is None:
                self.problem("title is empty.", "title")
            return Scene(title, self.text(data, "tagline"), None, [self.step(number, 1, data, check_keys=False)])

        image = self.path(data, "image")
        if image is None:
            self.problem("image is empty.", "image")
        if "steps" not in data:
            self.keys(data, SCENE_KEYS, "a scene")
            return Scene(image=image, steps=[self.step(number, 1, data, check_keys=False)])
        if any(key in data for key in STEP_KEYS):
            self.problem(f"use either steps or {', '.join(STEP_KEYS)} directly on the scene, not both.", "steps")
        else:
            self.keys(data, ("image", "steps"), "a scene")
        if not isinstance(data["steps"], list) or not data["steps"]:
            self.problem("steps needs at least one step.", "steps")
            return Scene(image=image)
        return Scene(image=image, steps=[self.step(number, n, s) for n, s in enumerate(data["steps"], start=1)])

    def step(self, scene: int, number: int, data: Any, check_keys: bool = True) -> Step:
        self.where = (scene, number)
        try:
            if not isinstance(data, dict):
                self.problem("a step must be a group of settings such as say and focus.")
                return Step()
            if check_keys:
                self.keys(data, STEP_KEYS, "a step")
            return Step(self.text(data, "say"), self.focus(data), self.effects(data), self.subtitle(data),
                        self.duration(data))
        finally:
            self.where = (scene, None)

    def focus(self, data: dict) -> Box | None:
        value = data.get("focus")
        if value is None:
            return None
        if (isinstance(value, list) and len(value) == 4 and all(_is_number(v) for v in value)
                and value[2] > 0 and value[3] > 0):
            return Box(*value)
        self.problem("focus must be [x, y, width, height] in screenshot pixels, with a width and height above 0.",
                     "focus")
        return None

    def effects(self, data: dict) -> tuple[str, ...]:
        value = data.get("effect")
        if value is None:
            return ()
        names = list(value) if isinstance(value, list) else [value]
        if any(name not in EFFECTS for name in names):
            self.problem(f"effect must be one or more of: {', '.join(EFFECTS)}.", "effect")
            return ()
        if names and data.get("focus") is None:
            self.problem(f"effect {names[0]} needs a focus area.", "focus")
        return tuple(str(name) for name in names)

    def subtitle(self, data: dict) -> Subtitle:
        value = data.get("subtitle")
        if value is None or value is True:
            return Subtitle()
        if value is False:
            return Subtitle(visible=False)
        if not isinstance(value, dict):
            hint = " For a title card's second line, use tagline." if "title" in data else ""
            self.problem(f"subtitle must be false or {{ text: ..., position: ... }}.{hint}", "subtitle")
            return Subtitle()
        self.keys(value, SUBTITLE_KEYS, "subtitle")
        return Subtitle(self.text(value, "text"), self.choice(value, "position", POSITIONS, "auto"))

    def duration(self, data: dict) -> float | None:
        value = data.get("duration")
        if value is None:
            return None
        if not _is_number(value) or value <= 0:
            self.problem("duration must be a number of seconds above 0.", "duration")
            return None
        return float(value)


# ---------------------------------------------------------------- editing

def set_text(project: Project, scene: int, step: int | None, field: str, value: str | None) -> None:
    value = (value or "").strip() or None
    if field not in ("title", "tagline", "say", "subtitle"):
        raise ValueError(f"'{field}' is not a text field. Use title, tagline, say or subtitle.")
    target = _find_scene(project, scene)

    if field in ("title", "tagline"):
        if target.title is None:
            raise ValueError(f"Scene {scene} is a screenshot, so it has no {field}.")
        if field == "title" and value is None:
            raise ValueError("A title card needs a title.")
        step = None
    else:
        _check_step(target, scene, step)
    _change(project, field, lambda project: _apply(project.scenes[scene - 1], step, field, value),
            lambda text: edit_text(text, scene, step, field, value))


def set_effects(project: Project, scene: int, step: int, effects: Iterable[str], focus: Box | None) -> None:
    effects = tuple(dict.fromkeys(effects))
    target = _find_scene(project, scene)
    if target.title is not None:
        raise ValueError(f"Scene {scene} is a title card, so it has no effects.")
    _check_step(target, scene, step)
    if any(name not in EFFECTS for name in effects):
        raise ValueError(f"effect must be one or more of: {', '.join(EFFECTS)}.")
    numbers = [focus.x, focus.y, focus.w, focus.h] if focus else []
    if focus and not (all(math.isfinite(n) for n in numbers) and focus.w > 0 and focus.h > 0):
        raise ValueError("focus must be [x, y, width, height] in screenshot pixels, with a width and height above 0.")

    from .checks import check_project
    old = target.steps[step - 1]
    steps = [*target.steps[:step - 1], replace(old, effects=effects, focus=focus), *target.steps[step:]]
    scenes = [*project.scenes[:scene - 1], replace(target, steps=steps), *project.scenes[scene:]]
    for issue in check_project(replace(project, scenes=scenes), only={scene}):
        if issue.level == "error" and issue.step == step and issue.field == "focus":
            raise ValueError(issue.message)

    def apply(project: Project) -> None:
        item = project.scenes[scene - 1].steps[step - 1]
        item.effects, item.focus = effects, focus

    def edit(text: str) -> str:
        if focus != old.focus:
            value = focus and f"[{', '.join(str(int(n) if n == int(n) else n) for n in numbers)}]"
            text = edit_step(text, scene, step, "focus", value)
        if effects != old.effects:
            value = effects[0] if len(effects) == 1 else f"[{', '.join(effects)}]" if effects else None
            text = edit_step(text, scene, step, "effect", value)
        return text

    _change(project, "effect", apply, edit)


def add_scene(project: Project, title: str | None, image: str | Path | None, after: int | None) -> int:
    if (title is None) == (image is None):
        raise ValueError("A scene needs either a title or an image, and not both.")
    if title is not None:
        title = title.strip()
        if not title:
            raise ValueError("A title card needs a title.")
    if after is None:
        after = len(project.scenes)
    elif after != 0:
        _find_scene(project, after)
    if image is not None:
        from .checks import _image_problem
        folder = project._source.path.parent if project._source else None
        image = (folder / image).resolve() if folder else Path(image)
        if problem := _image_problem(image):
            raise ValueError(f"{problem}.")

    def edit(text: str) -> str:
        return add_scene_text(text, after, "image" if image else "title", _relative(image, folder) if image else title)

    _change(project, "list of scenes", lambda project: project.scenes.insert(after, Scene(title=title, image=image)), edit)
    return after + 1


def add_step(project: Project, scene: int) -> int:
    target = _find_scene(project, scene)
    if target.title is not None:
        raise ValueError(f"Scene {scene} is a title card, so it can't have more steps.")
    _change(project, "scene", lambda project: project.scenes[scene - 1].steps.append(Step()),
            lambda text: add_step_text(text, scene))
    return len(target.steps)


def move_scene(project: Project, scene: int, to: int) -> None:
    _find_scene(project, scene)
    _find_scene(project, to)
    if to == scene:
        return
    _change(project, "order", lambda project: project.scenes.insert(to - 1, project.scenes.pop(scene - 1)),
            lambda text: move_item(text, scene, None, to))


def move_step(project: Project, scene: int, step: int, to: int) -> None:
    target = _find_scene(project, scene)
    _check_step(target, scene, step)
    _check_step(target, scene, to)

    def apply(project: Project) -> None:
        steps = project.scenes[scene - 1].steps
        steps.insert(to - 1, steps.pop(step - 1))

    if to == step:
        return
    _change(project, "order", apply, lambda text: move_item(text, scene, step, to))


def remove_scene(project: Project, scene: int) -> None:
    _find_scene(project, scene)
    if len(project.scenes) == 1:
        raise ValueError("A project needs at least one scene.")
    _change(project, "scene", lambda project: project.scenes.pop(scene - 1),
            lambda text: remove_item(text, scene, None))


def remove_step(project: Project, scene: int, step: int) -> None:
    target = _find_scene(project, scene)
    _check_step(target, scene, step)
    if len(target.steps) == 1:
        raise ValueError("A scene needs at least one step. Remove the scene instead.")
    _change(project, "step", lambda project: project.scenes[scene - 1].steps.pop(step - 1),
            lambda text: remove_item(text, scene, step))


def _find_scene(project: Project, scene: int) -> Scene:
    if not 1 <= scene <= len(project.scenes):
        raise ValueError(f"There is no scene {scene}; the project has {len(project.scenes)}.")
    return project.scenes[scene - 1]


def _check_step(target: Scene, scene: int, step: int | None) -> None:
    if step is None or not 1 <= step <= len(target.steps):
        raise ValueError(f"There is no step {step} in scene {scene}; it has {len(target.steps)}.")


def _apply(scene: Scene, step: int | None, field: str, value: str | None) -> None:
    if step is None:
        setattr(scene, field, value)
    elif field == "say":
        scene.steps[step - 1].say = value
    elif value is not None or scene.steps[step - 1].subtitle.visible:
        scene.steps[step - 1].subtitle.text = value
        scene.steps[step - 1].subtitle.visible = True


def _change(project: Project, what: str, apply: Callable[[Project], Any], edit: Callable[[str], str]) -> None:
    """Change the config's text with ``edit`` and the project with ``apply``, or neither."""
    if project._source:
        project._source.text = _edit_source(project._source, what, apply, edit)
    apply(project)


def _edit_source(source: _Source, what: str, apply: Callable[[Project], Any], edit: Callable[[str], str]) -> str:
    """The config's new text, after making sure that it says exactly what was asked and nothing else changed."""
    folder = source.path.parent
    expected = _Reader(folder).project(_yaml().load(source.text))
    apply(expected)
    try:
        text = edit(source.text)
        # Compared as plain data: after a live reload, equal objects of the old and new classes would differ.
        if asdict(_Reader(folder).project(_yaml().load(text))) == asdict(expected):
            return text
    except (YAMLError, AttributeError, IndexError, ValueError):
        pass  # YAML that can't be edited in place, such as text shared between steps
    raise ValueError(f"This {what} can't be changed here because of how {source.path.name} is written. "
                     "Change it in the file instead.")


# ---------------------------------------------------------------- writing

def save(project: Project, path: str | Path | None = None) -> None:
    source = project._source
    if path is None and source is None:
        raise ValueError("This project was not loaded from a file. Give save() a path.")
    path = Path(path).resolve() if path is not None else source.path
    if source is not None and path == source.path:
        if not path.exists() or _digest(path.read_bytes()) != source.digest:
            raise ConfigChangedError(f"{path.name} was changed by something else after it was opened. "
                                     "Reload it, then make your edits again.")
        # Written as it was, with or without the invisible mark some Windows editors put first.
        text = source.text
        data = (codecs.BOM_UTF8 if path.read_bytes().startswith(codecs.BOM_UTF8) else b"") + text.encode("utf-8")
    else:
        buffer = io.BytesIO()
        _yaml().dump(_document(project, path.parent), buffer)
        data = buffer.getvalue()
        text = data.decode("utf-8")
    partial = path.with_name(path.name + ".part")
    try:
        partial.write_bytes(data)
        partial.replace(path)
    finally:
        partial.unlink(missing_ok=True)
    project._source = _Source(path, text, _digest(data))


def _relative(path: Path, folder: Path) -> str:
    try:
        return Path(os.path.relpath(Path(path).resolve(), folder)).as_posix()
    except ValueError:  # another drive
        return str(path)


def _document(project: Project, folder: Path) -> dict:
    """The whole project as plain data, leaving out anything at its default."""
    def compact(data: dict) -> dict:
        return {key: value for key, value in data.items() if value is not None}

    def step_data(step: Step) -> dict:
        focus = step.focus and [step.focus.x, step.focus.y, step.focus.w, step.focus.h]
        return compact({"say": step.say, "focus": focus, "effect": list(step.effects) or None,
                        "subtitle": _subtitle_data(step.subtitle), "duration": step.duration})

    style, voice, logo = project.style, project.voice, project.logo
    data = {
        "output": _relative(project.output, folder), "size": list(project.size), "fps": project.fps,
        "voice": compact({"engine": voice.engine, "name": voice.name, "speed": voice.speed}),
        "logo": logo and {"image": _relative(logo.image, folder), "corner": logo.corner},
        "style": compact({"accent": style.accent, "background": style.background, "text": style.text,
                          "font": style.font and _relative(style.font, folder)}),
        "scenes": [
            compact({"title": scene.title, "tagline": scene.tagline, **step_data(scene.steps[0])})
            if scene.title is not None else
            {"image": _relative(scene.image, folder), "steps": [step_data(step) for step in scene.steps]}
            for scene in project.scenes],
    }
    return compact(data)


def _subtitle_data(subtitle: Subtitle) -> dict | bool | None:
    if not subtitle.visible:
        return False
    data = {}
    if subtitle.text is not None:
        data["text"] = subtitle.text
    if subtitle.position != "auto":
        data["position"] = subtitle.position
    return data or None
