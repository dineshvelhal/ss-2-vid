"""Take every screenshot of the sample video again. See README.md."""
import os
import shutil
import tempfile
from pathlib import Path

import ss2vid
from PIL import Image

HERE = Path(__file__).resolve().parent
SAMPLE = HERE.parent
WINDOW, SCALE = (1920, 1080), 2
PICTURE = (WINDOW[0] * SCALE, WINDOW[1] * SCALE)

Boxes = dict[str, list[ss2vid.Box]]  # picture name -> one focus area for each step, in picture pixels


class FilmError(Exception):
    """Something the person filming has to know. Nothing in the sample has changed."""


# ---------------------------------------------------------------- focus areas and the sample

def picture_box(*rects: dict, pad: float = 0) -> ss2vid.Box:
    """The area around these page rectangles in picture pixels, with some space around it, cut to the window."""
    left = max(0, min(r["x"] for r in rects) - pad)
    top = max(0, min(r["y"] for r in rects) - pad)
    right = min(WINDOW[0], max(r["x"] + r["width"] for r in rects) + pad)
    bottom = min(WINDOW[1], max(r["y"] + r["height"] for r in rects) + pad)
    x, y = round(left * SCALE), round(top * SCALE)
    return ss2vid.Box(x, y, round(right * SCALE) - x, round(bottom * SCALE) - y)


def update_sample(sample: Path, taken: Path, boxes: Boxes) -> None:
    """Put the pictures in ``taken`` and their focus areas into the sample.

    Everything is prepared in a copy first, so FilmError means that nothing has changed.
    """
    for name in boxes:
        if not (taken / name).is_file():
            raise FilmError(f"{name} wasn't saved.")
        with Image.open(taken / name) as picture:
            if picture.size != PICTURE:
                raise FilmError(f"{name} is {picture.width} x {picture.height}. It must be {PICTURE[0]} x {PICTURE[1]}.")

    # In the sample's own folder, so that the finished files only have to be renamed.
    with tempfile.TemporaryDirectory(prefix=".new-", dir=sample) as folder:
        new = Path(folder)
        shutil.copy2(sample / "demo.yaml", new)
        for name in boxes:
            shutil.copyfile(taken / name, new / name)
        try:
            _set_focus(ss2vid.load(new / "demo.yaml"), boxes)
        except (ss2vid.Ss2vidError, ValueError) as e:
            raise FilmError(f"demo.yaml can't be updated: {e}") from e
        for name in (*boxes, "demo.yaml"):
            os.replace(new / name, sample / name)


def _set_focus(project: ss2vid.Project, boxes: Boxes) -> None:
    unused = set(boxes)
    for number, scene in enumerate(project.scenes, start=1):
        if scene.image is None:
            continue
        name = scene.image.name
        if name not in boxes:
            raise FilmError(f"Scene {number} of demo.yaml uses {name}, which isn't filmed. Add it to film.py.")
        unused.discard(name)
        if len(scene.steps) != len(boxes[name]):
            raise FilmError(f"Scene {number} of demo.yaml has {len(scene.steps)} steps, but film.py has "
                            f"{len(boxes[name])} focus areas for {name}.")
        for n, (step, box) in enumerate(zip(scene.steps, boxes[name]), start=1):
            project.set_effects(number, n, step.effects, box)
    if unused:
        raise FilmError(f"demo.yaml doesn't use {', '.join(sorted(unused))}. Remove it from film.py, or add a scene.")
    project.save()
