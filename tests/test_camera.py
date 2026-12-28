"""The assistant skill's filming helper. The browser tests are skipped without Playwright and Edge or Chrome."""
import os
import sys
from pathlib import Path

import pytest
from PIL import Image
from ss2vid import Box

SCRIPTS = Path(__file__).parents[1] / "skills" / "ss2vid" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import camera  # noqa: E402

FULL = (3840, 2160)
CONFIG = """\
# my notes
voice: { engine: silent }
scenes:
  - title: "Hello"
    say: "Welcome."
  - image: a.png          # the first page
    say: "One."
    focus: [1, 2, 30, 40]
    effect: highlight
  - image: mine.png
    say: "Taken by hand."
  - image: b.png
    steps:
      - say: "Two."
        focus: [5, 6, 70, 80]
        effect: [zoom, highlight]
      - say: "Three."
        focus: [7, 8, 90, 100]
        effect: [blur, highlight]
"""
BOXES = {"a.png": [Box(100, 200, 300, 400)], "b.png": [Box(10, 20, 500, 600), Box(30, 40, 700, 800)]}


@pytest.fixture
def folders(tmp_path):
    """A video project with blank pictures, and new red pictures to put into it."""
    project, taken = tmp_path / "project", tmp_path / "taken"
    for folder, colour, names in ((project, "white", [*BOXES, "mine.png"]), (taken, "red", BOXES)):
        folder.mkdir()
        for name in names:
            Image.new("RGB", FULL, colour).save(folder / name)
    (project / "demo.yaml").write_text(CONFIG, encoding="utf-8")
    return project, taken


def contents(folder):
    return {file.name: file.read_bytes() for file in folder.iterdir()}


def config(project):
    return (project / "demo.yaml").read_text(encoding="utf-8")


def rect(x, y, width, height):
    return {"x": x, "y": y, "width": width, "height": height}


# ---------------------------------------------------------------- focus areas and the project

def test_picture_box_joins_pads_and_cuts():
    assert camera.picture_box(rect(100, 50, 200, 100), rect(250, 100, 100, 100), pad=10) == Box(180, 80, 540, 340)
    assert camera.picture_box(rect(1900, 1000, 100, 200)) == Box(3800, 2000, 40, 160)
    assert camera.picture_box(rect(-5, -5, 20, 20)) == Box(0, 0, 30, 30)


def test_update_changes_only_pictures_and_focus(folders):
    project, taken = folders
    mine = (project / "mine.png").read_bytes()
    assert camera.update_project(project, taken, BOXES) == {}
    expected = CONFIG
    for old, new in (("[1, 2, 30, 40]", "[100, 200, 300, 400]"), ("[5, 6, 70, 80]", "[10, 20, 500, 600]"),
                     ("[7, 8, 90, 100]", "[30, 40, 700, 800]")):
        expected = expected.replace(old, new)
    assert config(project) == expected
    after = contents(project)
    assert after.pop("mine.png") == mine
    del after["demo.yaml"]
    assert after == contents(taken)


def test_without_a_config_pictures_are_saved(folders):
    project, taken = folders
    for file in project.iterdir():
        file.unlink()
    assert camera.update_project(project, taken, BOXES) == BOXES
    assert contents(project) == contents(taken)


def test_a_new_picture_is_saved_and_returned(folders):
    project, taken = folders
    Image.new("RGB", FULL).save(taken / "c.png")
    assert camera.update_project(project, taken, {**BOXES, "c.png": [Box(1, 1, 9, 9)]}) == {"c.png": [Box(1, 1, 9, 9)]}
    assert (project / "c.png").read_bytes() == (taken / "c.png").read_bytes()


def test_none_leaves_a_step_alone(folders):
    project, taken = folders
    camera.update_project(project, taken, {"b.png": [None, Box(30, 40, 700, 800)]})
    assert config(project) == CONFIG.replace("[7, 8, 90, 100]", "[30, 40, 700, 800]")


def test_no_focus_updates_only_the_picture(folders):
    project, taken = folders
    assert camera.update_project(project, taken, {"b.png": []}) == {}
    assert config(project) == CONFIG
    assert (project / "b.png").read_bytes() == (taken / "b.png").read_bytes()


def test_a_step_without_an_effect_gets_no_effect(folders):
    project, taken = folders
    text = 'scenes:\n  - image: a.png\n    say: "One."\n'
    (project / "demo.yaml").write_text(text, encoding="utf-8")
    camera.update_project(project, taken, {"a.png": BOXES["a.png"]})
    assert "focus: [100, 200, 300, 400]" in config(project)
    assert "effect" not in config(project)


def _one_area_for_two_steps(project, taken, boxes):
    boxes["b.png"].pop()


def _wrong_size(project, taken, boxes):
    Image.new("RGB", (1920, 1080)).save(taken / "b.png")


def _missing_picture(project, taken, boxes):
    (taken / "b.png").unlink()


def _used_twice(project, taken, boxes):
    (project / "demo.yaml").write_text(CONFIG + "  - image: a.png\n", encoding="utf-8")


def _unknown_setting(project, taken, boxes):
    (project / "demo.yaml").write_text(CONFIG + "colour: red\n", encoding="utf-8")


@pytest.mark.parametrize("spoil, named", [
    (_one_area_for_two_steps, r"b\.png.*Change focus in film\.py, or the steps in demo\.yaml\."), (_wrong_size, r"b\.png"),
    (_missing_picture, r"b\.png"), (_used_twice, r"a\.png.*second name"), (_unknown_setting, r"demo\.yaml.*colour")])
def test_refuses_and_changes_nothing(folders, spoil, named):
    project, taken = folders
    boxes = {name: list(areas) for name, areas in BOXES.items()}
    spoil(project, taken, boxes)
    before = contents(project)
    with pytest.raises(camera.FilmError, match=named):
        camera.update_project(project, taken, boxes)
    assert contents(project) == before


@pytest.mark.parametrize("problem", [PermissionError("in use"), KeyboardInterrupt()])
def test_puts_everything_back_if_a_file_cannot_be_replaced(folders, monkeypatch, problem):
    project, taken = folders
    (project / "a.png").unlink()  # a picture that is new has to go again
    before, replace = contents(project), os.replace

    def fail_on_config(source, target):
        if Path(target) == project / "demo.yaml":
            raise problem
        replace(source, target)
    monkeypatch.setattr(os, "replace", fail_on_config)
    expected = camera.FilmError if isinstance(problem, OSError) else KeyboardInterrupt
    with pytest.raises(expected, match=r"demo\.yaml" if expected is camera.FilmError else None):
        camera.update_project(project, taken, BOXES)
    assert contents(project) == before
