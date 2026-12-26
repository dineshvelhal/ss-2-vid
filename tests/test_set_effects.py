import subprocess
import sys

import pytest
from PIL import Image

from ss2vid import Box, Project, Scene, Step, load

CONFIG = """\
scenes:
  - title: Hello
  # the page
  - image: a.png
    steps:
      - say: One   # first
        focus: [10, 20, 300, 200]   # the button
        effect: highlight           # just a line
      # second
      - { say: Two }
      - say: Three
        effect:
          - zoom
          - blur
        focus: [1, 2, 300, 400]
      - duration: 5
  # short form
  - image: a.png
    say: Last  # words
"""


@pytest.fixture
def path(tmp_path):
    Image.new("RGB", (1280, 720)).save(tmp_path / "a.png")
    path = tmp_path / "demo.yaml"
    path.write_text(CONFIG, encoding="utf-8")
    return path


def comments(text):
    return [line[line.index("#"):] for line in text.splitlines() if "#" in line]


@pytest.mark.parametrize("scene, step", [(2, 1), (2, 2), (2, 3), (2, 4), (3, 1)])
@pytest.mark.parametrize("effects, focus", [
    (("zoom",), Box(5, 6, 70, 80)), (("blur", "highlight"), Box(5.5, 6, 70, 80)), ((), Box(5, 6, 70, 80)), ((), None),
])
def test_effects_are_saved_and_nothing_else_changes(path, scene, step, effects, focus):
    project = load(path)
    project.set_effects(scene, step, effects, focus)
    item = project.scenes[scene - 1].steps[step - 1]
    assert (item.effects, item.focus) == (effects, focus)
    project.save()
    assert load(path) == project
    assert comments(path.read_text(encoding="utf-8")) == comments(CONFIG)
    project.set_effects(scene, step, ("zoom",), Box(1, 1, 50, 50))  # and back again after clearing
    project.save()
    assert load(path) == project


def test_only_the_changed_line_is_written(path):
    project = load(path)
    project.set_effects(2, 1, ("highlight",), Box(1, 2, 30, 40))
    project.save()
    assert path.read_text(encoding="utf-8") == CONFIG.replace("[10, 20, 300, 200]", "[1, 2, 30, 40]")


@pytest.mark.parametrize("scene, step, effects, focus, message", [
    (2, 1, ("zoom",), None, "needs a focus area"),
    (2, 1, ("sparkle",), Box(1, 1, 5, 5), "zoom, highlight, blur"),
    (2, 1, ("zoom",), Box(1, 1, 0, 5), "above 0"),
    (2, 1, ("zoom",), Box(1200, 1, 100, 5), "past the right edge"),
    (1, 1, (), Box(1, 1, 5, 5), "title card"),
    (2, 9, (), None, "no step 9"),
    (9, 1, (), None, "no scene 9"),
])
def test_invalid_effects_are_rejected_and_change_nothing(path, scene, step, effects, focus, message):
    project = load(path)
    with pytest.raises(ValueError, match=message):
        project.set_effects(scene, step, effects, focus)
    assert project == load(path)
    project.save()
    assert path.read_text(encoding="utf-8") == CONFIG


def test_list_with_comments_inside_is_left_to_the_user(path):
    text = CONFIG.replace("- zoom\n", "- zoom  # closer\n")
    path.write_text(text, encoding="utf-8")
    project = load(path)
    with pytest.raises(ValueError, match="in the file"):
        project.set_effects(2, 3, ("zoom",), Box(1, 2, 300, 400))
    assert path.read_text(encoding="utf-8") == text


def test_works_on_a_project_built_in_python(path):
    project = Project([Scene(image=path.parent / "a.png", steps=[Step("Hi")])])
    project.set_effects(1, 1, ("zoom",), Box(1, 2, 30, 40))
    assert project.scenes[0].steps[0].effects == ("zoom",)


def test_editing_works_after_the_library_was_reloaded(path):
    """Streamlit re-imports changed modules while a session still holds a project made by the old ones."""
    code = """
import sys, ss2vid
project = ss2vid.load(sys.argv[1])
for name in [name for name in sys.modules if name.split(".")[0] == "ss2vid"]:
    del sys.modules[name]
import ss2vid
project.set_effects(2, 1, ["zoom"], project.scenes[1].steps[0].focus)
project.set_text(2, 1, "subtitle", "New")
ss2vid.preview(project, 2, 1)
project.save()
"""
    result = subprocess.run([sys.executable, "-c", code, str(path)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    step = load(path).scenes[1].steps[0]
    assert step.effects == ("zoom",) and step.subtitle.text == "New"
