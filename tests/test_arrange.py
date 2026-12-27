import pytest
from PIL import Image

from ss2vid import Project, Scene, load

CONFIG = """\
# my notes
scenes:
  # opening
  - title: Hello

  # detached

  # the page
  - image: a.png
    steps:
      # first
      - say: One   # note 1
        focus: [10, 20, 300, 200]
      - { say: Two }

  - image: b.png   # note b
    say: Last
# the end
"""

MOVED = """\
# my notes
scenes:
  # the page
  - image: a.png
    steps:
      # first
      - say: One   # note 1
        focus: [10, 20, 300, 200]
      - { say: Two }

  # detached

  # opening
  - title: Hello

  - image: b.png   # note b
    say: Last
# the end
"""

LAYOUTS = {
    "block": CONFIG,
    "windows": CONFIG.replace("\n", "\r\n"),
    "no final newline": CONFIG.removesuffix("\n# the end\n"),
    "dashes not indented": "scenes:\n- title: Hello\n- image: a.png\n  steps:\n  - say: One\n  - say: Two\n"
                           "- image: b.png\n",
    "braces": "scenes:\n  - { title: Hello }\n  - { image: a.png, steps: [{ say: One }, { say: Two }] }\n"
              "  - { image: b.png }\n",
    "one line": "scenes: [{ title: Hello }, { image: a.png, steps: [{ say: One }, { say: Two }] }, { image: b.png }]\n",
}
all_layouts = pytest.mark.parametrize("text", LAYOUTS.values(), ids=LAYOUTS)


@pytest.fixture
def write(tmp_path):
    for name in ("a.png", "b.png", "c.png"):
        Image.new("RGB", (1280, 720)).save(tmp_path / name)

    def _write(text):
        path = tmp_path / "demo.yaml"
        path.write_bytes(text.encode("utf-8"))
        return path
    return _write


def check_saved(path, change):
    """The change is made, saved and read back the same, without mixing line endings."""
    project = load(path)
    change(project)
    assert project != load(path)
    project.save()
    assert load(path) == project
    data = path.read_bytes()
    assert b"\r\n" not in data or data.count(b"\n") == data.count(b"\r\n")


def test_moving_a_scene_takes_its_comments(write):
    path = write(CONFIG)
    project = load(path)
    project.move_scene(2, 1)
    project.save()
    assert path.read_text(encoding="utf-8") == MOVED


@all_layouts
@pytest.mark.parametrize("change", [
    lambda p: p.move_scene(1, 3), lambda p: p.move_scene(3, 1), lambda p: p.move_step(2, 1, 2),
    lambda p: p.remove_scene(1), lambda p: p.remove_scene(2), lambda p: p.remove_scene(3),
    lambda p: p.remove_step(2, 1), lambda p: p.remove_step(2, 2),
])
def test_saved_file_matches_the_project(write, text, change):
    check_saved(write(text), change)


@all_layouts
def test_moving_there_and_back_restores_the_file(write, text):
    path = write(text)
    project = load(path)
    project.move_scene(1, 3)
    project.move_scene(3, 1)
    project.save()
    assert path.read_bytes() == text.encode("utf-8")


def test_removing_keeps_other_comments(write):
    path = write(CONFIG)
    project = load(path)
    project.remove_scene(2)
    project.save()
    text = path.read_text(encoding="utf-8")
    assert not any(comment in text for comment in ("# the page", "# first", "# note 1"))
    assert all(comment in text for comment in ("# my notes", "# opening", "# detached", "# note b", "# the end"))


@pytest.mark.parametrize("change, message", [
    (lambda p: p.move_scene(9, 1), "no scene 9"), (lambda p: p.move_scene(1, 0), "no scene 0"),
    (lambda p: p.move_step(2, 1, 3), "no step 3"), (lambda p: p.remove_step(3, 1), "at least one step"),
    (lambda p: p.remove_step(3, 2), "no step 2"), (lambda p: p.remove_scene(0), "no scene 0"),
])
def test_impossible_changes_change_nothing(write, change, message):
    path = write(CONFIG)
    project = load(path)
    with pytest.raises(ValueError, match=message):
        change(project)
    assert project == load(path)
    project.save()
    assert path.read_text(encoding="utf-8") == CONFIG


def test_the_only_scene_stays(write):
    project = load(write("scenes:\n  - title: Hello\n"))
    with pytest.raises(ValueError, match="at least one scene"):
        project.remove_scene(1)


@pytest.mark.parametrize("change", [lambda p: p.move_scene(1, 2), lambda p: p.remove_scene(1)])
def test_shared_settings_are_left_to_the_user(write, change):
    path = write("scenes:\n  - { image: a.png, focus: &f [1, 2, 300, 400] }\n  - { image: b.png, focus: *f }\n")
    project = load(path)
    with pytest.raises(ValueError, match="in the file"):
        change(project)
    assert project == load(path)


def test_scenes_that_are_the_same_yaml_are_left_to_the_user(write):
    path = write("scenes:\n  - &x { image: a.png }\n  - title: B\n  - *x\n")
    project = load(path)
    with pytest.raises(ValueError, match="in the file"):
        project.move_scene(1, 2)
    assert project == load(path)


def test_text_edit_after_a_move_reaches_the_moved_step(write):
    path = write(CONFIG)
    project = load(path)
    project.move_scene(2, 1)
    project.set_text(1, 1, "say", "New")
    project.save()
    assert load(path).scenes[0].steps[0].say == "New"


def test_works_without_a_file():
    project = Project([Scene(title="A"), Scene(title="B")])
    project.move_scene(2, 1)
    assert [scene.title for scene in project.scenes] == ["B", "A"]
