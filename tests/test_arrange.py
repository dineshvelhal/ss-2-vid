import pytest
from PIL import Image

from ss2vid import Box, Project, Scene, Step, load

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


@all_layouts
@pytest.mark.parametrize("change", [
    lambda p: p.add_scene(title='Say "hi": #1'), lambda p: p.add_scene(image="c.png", after=0),
    lambda p: p.add_scene(image="c.png", after=1), lambda p: p.add_step(2), lambda p: p.add_step(3),
])
def test_added_items_are_saved(write, text, change):
    check_saved(write(text), change)


def test_added_scene_goes_where_asked(write):
    project = load(write(CONFIG))
    assert project.add_scene(title="New", after=1) == 2 and project.scenes[1].title == "New"
    assert project.add_scene(title="End") == 5 and project.scenes[4].title == "End"


def test_added_scene_text(write):
    path = write("scenes:\n  - title: A\n\n  - title: B\n# the end\n")
    project = load(path)
    project.add_scene(title="New")
    project.save()
    assert path.read_text(encoding="utf-8") == (
        'scenes:\n  - title: A\n\n  - title: B\n\n  - title: "New"\n    say: ""\n# the end\n')


def test_short_form_becomes_steps(write):
    path = write("scenes:\n  - image: a.png  # pic\n    say: |\n      Line one\n      line two\n"
                 "    # box\n    focus: [1, 2, 300, 400]  # here\n")
    project = load(path)
    assert project.add_step(1) == 2
    project.save()
    assert path.read_text(encoding="utf-8") == (
        "scenes:\n  - image: a.png  # pic\n    steps:\n      - say: |\n          Line one\n          line two\n"
        "        # box\n        focus: [1, 2, 300, 400]  # here\n" '      - say: ""\n')


@pytest.mark.parametrize("scene", ["- image: a.png", "- say: Hi\n    image: a.png", "- { image: a.png }",
                                   "- { say: Hi, image: a.png, duration: 9 }"])
def test_any_short_form_can_get_a_step(write, scene):
    path = write(f"scenes:\n  {scene}\n  - title: End\n")
    project = load(path)
    first = load(path).scenes[0].steps[0]
    assert project.add_step(1) == 2
    assert project.scenes[0].steps == [first, Step()]
    project.save()
    assert load(path) == project


def test_new_items_can_be_edited(write):
    path = write(CONFIG)
    project = load(path)
    project.add_scene(image="c.png")
    project.add_step(4)
    project.set_text(4, 2, "say", "Hi")
    project.set_effects(4, 2, ["zoom"], Box(1, 2, 300, 400))
    project.save()
    assert load(path) == project and project.scenes[3].steps[1].effects == ("zoom",)


@pytest.mark.parametrize("options, message", [
    ({}, "either a title or an image"), ({"title": "A", "image": "a.png"}, "either a title or an image"),
    ({"title": "  "}, "needs a title"), ({"image": "missing.png"}, "missing.png was not found"),
    ({"image": "bad.png"}, "not a readable image"), ({"title": "A", "after": 9}, "no scene 9"),
])
def test_unusable_scenes_are_refused(write, options, message):
    path = write(CONFIG)
    (path.parent / "bad.png").write_bytes(b"no")
    project = load(path)
    with pytest.raises(ValueError, match=message):
        project.add_scene(**options)
    assert project == load(path)


def test_title_card_gets_no_steps(write):
    with pytest.raises(ValueError, match="title card"):
        load(write(CONFIG)).add_step(1)


def test_comments_inside_a_braces_scene_are_left_to_the_user(write):
    path = write("scenes:\n  - { image: a.png,  # pic\n      say: Hi }\n")
    project = load(path)
    with pytest.raises(ValueError, match="in the file"):
        project.add_step(1)
    assert project == load(path)


def test_adding_works_without_a_file(write):
    image = write(CONFIG).parent / "a.png"
    project = Project([Scene(title="A")])
    assert project.add_scene(image=image) == 2 and project.add_step(2) == 2
    assert project.scenes[1].image == image


def test_moving_to_the_same_place_does_nothing(write):
    path = write(CONFIG)
    project = load(path)
    project.move_step(3, 1, 1)
    project.move_scene(2, 2)
    project.save()
    assert path.read_text(encoding="utf-8") == CONFIG


TRAILING = """\
scenes:
  - image: a.png
    say: A
    # todo a
{gap}  - image: b.png
    steps:
      - say: One
        # effect: zoom

        # todo one
      - say: Two
        # todo two
    # todo b
"""


@pytest.mark.parametrize("gap", ["", "\n"])
@pytest.mark.parametrize("change, order, gone", [
    (lambda p: p.move_scene(2, 1), ["b.png", "One", "effect", "todo one", "Two", "todo two", "todo b", "a.png", "todo a"], 0),
    (lambda p: p.move_step(2, 2, 1), ["todo a", "b.png", "Two", "todo two", "One", "effect", "todo one", "todo b"], 0),
    (lambda p: p.remove_scene(1), ["b.png", "One", "effect", "todo one", "Two", "todo two", "todo b"], 1),
    (lambda p: p.remove_scene(2), ["a.png", "todo a"], 4),
    (lambda p: p.remove_step(2, 2), ["todo a", "b.png", "One", "effect", "todo one", "todo b"], 1),
    (lambda p: p.add_scene(title="New"), ["todo a", "b.png", "todo two", "todo b", "New"], 0),
    (lambda p: p.add_step(1), ["a.png", "say: A", "todo a", '- say: ""', "b.png"], 0),
    (lambda p: p.add_step(2), ["b.png", "todo one", "Two", "todo two", '- say: ""', "todo b"], 0),
])
def test_comments_at_the_end_stay_with_their_scene_or_step(write, gap, change, order, gone):
    path = write(TRAILING.replace("{gap}", gap))
    check_saved(path, change)
    text = path.read_text(encoding="utf-8")
    places = [text.index(words) for words in order]
    assert places == sorted(places), text
    assert text.count("#") == 5 - gone


ALIASES = """\
scenes:
  - image: a.png
    focus: &f [1, 2, 300, 400]

  # part two

  - image: b.png
    say: B
    focus: *f
  - title: C
  - title: D
"""


@pytest.mark.parametrize("change", [
    lambda p: p.move_scene(3, 4), lambda p: p.remove_scene(2), lambda p: p.move_scene(2, 4), lambda p: p.add_step(2),
    lambda p: p.add_scene(title="New", after=2),
])
def test_repeated_settings_can_be_arranged_when_it_is_safe(write, change):
    path = write(ALIASES)
    check_saved(path, change)
    text = path.read_text(encoding="utf-8")
    assert text.count("# part two") == 1 and text.count("\n\n") <= 2 + ("New" in text)


def test_scene_can_be_added_after_one_that_ends_in_a_repeated_setting(write):
    check_saved(write("scenes:\n  - image: a.png\n    focus: &f [1, 2, 300, 400]\n  - image: b.png\n    focus: *f\n"),
                lambda p: p.add_scene(title="New"))


def test_mixed_line_endings_can_get_a_step(write):
    path = write("# x\r\nscenes:\n  - image: a.png\n    say: A\n  - title: B\n")
    project = load(path)
    project.add_step(1)
    project.save()
    assert load(path) == project


@pytest.mark.parametrize("change", [
    lambda p: p.move_scene(1, 2), lambda p: p.add_scene(title="New"), lambda p: p.add_scene(title="New", after=1),
])
def test_comments_between_items_in_brackets_are_left_to_the_user(write, change):
    path = write("scenes: [\n  { title: A },  # note A\n  { title: B }  # note B\n]\n")
    project = load(path)
    with pytest.raises(ValueError, match="in the file"):
        change(project)
    assert project == load(path)


@pytest.mark.parametrize("before, after", [
    ("  - say: Hi  # words\n    # the picture\n    image: a.png\n    duration: 9\n",
     "  # the picture\n  - image: a.png\n    steps:\n      - say: Hi  # words\n        duration: 9\n"),
    ("  -\n    # the picture\n    image: a.png\n    say: Hi\n",
     "  # the picture\n  - image: a.png\n    steps:\n      - say: Hi\n"),
])
def test_comment_above_the_image_stays_above_it(write, before, after):
    path = write("scenes:\n" + before)
    project = load(path)
    project.add_step(1)
    project.save()
    assert path.read_text(encoding="utf-8") == "scenes:\n" + after + '      - say: ""\n'
