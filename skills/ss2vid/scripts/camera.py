"""Films a web app for an ss2vid video: sharp pictures, with focus areas read from the page.

Copy this file beside a film.py that says what to click. See references/filming.md in the ss2vid skill.
https://github.com/dineshvelhal/ss-2-vid
"""
from __future__ import annotations

import os
import shutil
import tempfile
from contextlib import suppress
from pathlib import Path

import ss2vid
from PIL import Image

WINDOW, SCALE = (1920, 1080), 2
PICTURE = (WINDOW[0] * SCALE, WINDOW[1] * SCALE)

Boxes = dict[str, list[ss2vid.Box | None]]  # picture name -> a focus area for each step; empty: only the picture


class FilmError(Exception):
    """Something the person filming has to know. Nothing in the project has changed."""


# ---------------------------------------------------------------- focus areas and the project

def picture_box(*rects: dict, pad: float = 0) -> ss2vid.Box:
    """The area around these page rectangles in picture pixels, with some space around it, cut to the window."""
    left = max(0, min(r["x"] for r in rects) - pad)
    top = max(0, min(r["y"] for r in rects) - pad)
    right = min(WINDOW[0], max(r["x"] + r["width"] for r in rects) + pad)
    bottom = min(WINDOW[1], max(r["y"] + r["height"] for r in rects) + pad)
    x, y = round(left * SCALE), round(top * SCALE)
    return ss2vid.Box(x, y, round(right * SCALE) - x, round(bottom * SCALE) - y)


def update_project(project: Path, taken: Path, boxes: Boxes) -> Boxes:
    """Put the pictures in ``taken`` into the project, and their focus areas into its demo.yaml.

    Returns the pictures that demo.yaml doesn't use, or all of them without a demo.yaml. Everything is prepared in a
    copy first, so FilmError means that nothing has changed.
    """
    project = project.resolve()
    for name in boxes:
        if not (taken / name).is_file():
            raise FilmError(f"{name} wasn't saved.")
        with Image.open(taken / name) as picture:
            if picture.size != PICTURE:
                raise FilmError(f"{name} is {picture.width} x {picture.height}. It must be {PICTURE[0]} x {PICTURE[1]}. "
                                "Don't change the window's size while filming.")

    # In the project's own folder, so that the finished files only have to be renamed.
    with tempfile.TemporaryDirectory(prefix=".new-", dir=project) as folder:
        new = Path(folder).resolve()
        for name in boxes:
            shutil.copyfile(taken / name, new / name)
        names, unused = list(boxes), dict(boxes)
        if (project / "demo.yaml").exists():
            shutil.copy2(project / "demo.yaml", new)
            names.append("demo.yaml")
            try:
                unused = _set_focus(ss2vid.load(new / "demo.yaml"), new, boxes)
            except (ss2vid.Ss2vidError, ValueError) as e:
                raise FilmError(f"demo.yaml can't be updated: {e}") from e
        _replace_all(new, project, names)
    return unused


def _set_focus(project: ss2vid.Project, folder: Path, boxes: Boxes) -> Boxes:
    unused = dict(boxes)
    for name, areas in boxes.items():
        scenes = [(number, scene) for number, scene in enumerate(project.scenes, start=1) if scene.image == folder / name]
        if scenes:
            del unused[name]
        if not scenes or not areas:
            continue
        if len(scenes) > 1:
            raise FilmError(f"Scenes {' and '.join(str(number) for number, _ in scenes)} of demo.yaml both use {name}. "
                            "Save the picture under a second name for one of them.")
        number, scene = scenes[0]
        if len(scene.steps) != len(areas):
            raise FilmError(f"Scene {number} of demo.yaml has {len(scene.steps)} step(s), but film.py has {len(areas)} "
                            f"focus area(s) for {name}. Change focus in film.py, or the steps in demo.yaml.")
        for n, (step, box) in enumerate(zip(scene.steps, areas), start=1):
            if box:
                project.set_effects(number, n, step.effects, box)
    project.save()
    return unused


def _replace_all(new: Path, project: Path, names: list[str]) -> None:
    """Move the new files into the project. If one can't be replaced, or on Ctrl+C, put the old ones back."""
    old = new / "old"
    old.mkdir()
    for name in names:
        if (project / name).exists():
            shutil.copy2(project / name, old / name)
    tried = []
    try:
        for name in names:
            tried.append(name)
            os.replace(new / name, project / name)
    except BaseException as e:
        for name in tried:
            with suppress(OSError):  # the file that couldn't be replaced is still the old one
                if (old / name).exists():
                    os.replace(old / name, project / name)
                else:
                    (project / name).unlink(missing_ok=True)
        if isinstance(e, OSError):
            raise FilmError(f"{project / tried[-1]} can't be replaced. It may be open in another program. "
                            "Close it and try again.") from e
        raise
