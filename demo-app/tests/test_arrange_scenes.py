import pytest
import ss2vid
from video_helpers import ARRANGE_PAGE, EDIT_PAGE, open_page, projects, switch_project, texts  # noqa: F401


def click(at, key):
    return at.button(key=key).click().run()


def press(at, label):
    """Press a dialog button, then redraw the page as the browser does."""
    return next(b for b in at.button if b.label == label).click().run()


def keys(at):
    return {b.key for b in at.button}


def says(config, scene=2):
    return [step.say for step in ss2vid.load(config).scenes[scene - 1].steps]


def narration(at):
    return next(w for w in at.text_area if w.label == "Narration")


def test_moves_are_saved_only_on_save(projects):
    config = projects()
    saved = config.read_bytes()
    at = click(open_page(ARRANGE_PAGE), "down-1")
    assert not at.exception and config.read_bytes() == saved
    click(at, "save")
    scenes = ss2vid.load(config).scenes
    assert scenes[0].image and scenes[1].title == "Hello" and "# my notes" in config.read_text(encoding="utf-8")


def test_arrows_stop_at_the_ends(projects):
    projects()
    at = open_page(ARRANGE_PAGE)
    for key in ("up-1", "down-2", "up-2-1", "down-2-2"):
        assert at.button(key=key).disabled, key
    for key in ("down-1", "up-2", "down-2-1", "up-2-2"):
        assert not at.button(key=key).disabled, key


def test_steps_move_and_are_added(projects):
    config = projects()
    at = open_page(ARRANGE_PAGE)
    assert "add_step-1" not in keys(at)
    for key in ("down-2-1", "add_step-2", "save"):
        click(at, key)
    assert says(config) == ["Second line", "First line", None]


def test_remove_asks_first(projects):
    config = projects()
    at = click(open_page(ARRANGE_PAGE), "remove-2-1")
    press(at, "No")
    assert "remove-2-2" in keys(at) and at.button(key="save").disabled
    press(click(at, "remove-2-1"), "Yes")
    assert "remove-2-2" not in keys(at)
    click(at, "save")
    assert says(config) == ["Second line"]


def test_only_scene_cant_be_removed(projects):
    projects(text="scenes:\n  - title: Hello\n")
    assert open_page(ARRANGE_PAGE).button(key="remove-1").disabled


def test_edit_opens_the_chosen_step(projects):
    projects()
    at = click(open_page(ARRANGE_PAGE), "edit-2-2")
    assert not at.exception and "Edit Scenes" in at.subheader[0].value and narration(at).value == "Second line"


def test_editing_after_a_move_changes_the_right_step(projects):
    config = projects()
    at = open_page(EDIT_PAGE)
    at.selectbox(key="edit_step").set_value((2, 1)).run()
    narration(at).set_value("Typed").run()
    click(at.switch_page(ARRANGE_PAGE).run(), "down-2-1")
    at.switch_page(EDIT_PAGE).run()
    assert at.selectbox(key="edit_step").value == (2, 2) and narration(at).value == "Typed"
    narration(at).set_value("Again").run()
    click(at, "save")
    assert says(config) == ["Second line", "Again"]


def test_selection_follows_its_scene(projects):
    projects()
    at = open_page(EDIT_PAGE)
    at.selectbox(key="edit_step").set_value((2, 2)).run()
    click(at.switch_page(ARRANGE_PAGE).run(), "down-1")
    at.switch_page(EDIT_PAGE).run()
    assert at.selectbox(key="edit_step").value == (1, 2)


def test_selection_after_its_step_is_removed(projects):
    projects()
    at = open_page(EDIT_PAGE)
    at.selectbox(key="edit_step").set_value((2, 2)).run()
    press(click(at.switch_page(ARRANGE_PAGE).run(), "remove-2-2"), "Yes")
    at.switch_page(EDIT_PAGE).run()
    assert not at.exception and at.selectbox(key="edit_step").value == (1, 1)


def test_scene_with_a_missing_image_can_be_removed(projects):
    config = projects()
    (config.parent / "a.png").unlink()
    at = open_page(ARRANGE_PAGE)
    assert not at.exception and "No picture" in texts(at)
    press(click(at, "remove-2"), "Yes")
    click(at, "save")
    assert len(ss2vid.load(config).scenes) == 1


def test_text_is_shown_as_typed(projects):
    projects(text='scenes:\n  - title: "*Hi* [x](y)"\n')
    assert "*Hi* [x](y)" in [t.value for t in open_page(ARRANGE_PAGE).text]


@pytest.mark.parametrize("key", ["down-1", "remove-1"])
def test_refused_change_is_explained(projects, key):
    config = projects(text="scenes:\n  - { image: a.png, focus: &f [1, 2, 300, 400] }\n"
                           "  - { image: a.png, focus: *f }\n")
    at = click(open_page(ARRANGE_PAGE), key)
    if key == "remove-1":
        press(at, "Yes")
    assert not at.exception and "in the file" in at.error[0].value and at.button(key="save").disabled
    assert not at.run().error
    assert len(ss2vid.load(config).scenes) == 2


def test_unsaved_changes_ask_before_switching_project(projects):
    projects("alpha")
    projects("beta")
    at = click(open_page(ARRANGE_PAGE), "down-1")
    switch_project(at, "beta").switch_page(ARRANGE_PAGE).run()
    assert at.warning and "down-1" not in keys(at)
    click(at, "keep_editing")
    assert "alpha" in texts(at.sidebar) and not at.button(key="save").disabled


def test_file_names_are_shown_as_they_are(projects):
    config = projects(text='scenes:\n  - image: "a–b _c_.png"\n')
    (config.parent / "a.png").rename(config.parent / "a–b _c_.png")
    at = open_page(ARRANGE_PAGE)
    assert r"**Scene 1: a–b \_c\_\.png**" in [m.value for m in at.markdown]


def test_moving_draws_no_thumbnail_again(projects, monkeypatch):
    projects()
    at = open_page(ARRANGE_PAGE)
    monkeypatch.setattr(ss2vid, "preview", lambda *args, **options: pytest.fail("drawn again"))
    assert not click(at, "down-1").exception
