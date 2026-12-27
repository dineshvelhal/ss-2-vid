import io
from pathlib import Path

import pytest
import ss2vid
from PIL import Image
from video_helpers import (ARRANGE_PAGE, CONFIG, EDIT_PAGE, open_page, projects, switch_project,  # noqa: F401
                           texts)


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


def png():
    data = io.BytesIO()
    Image.new("RGB", (1280, 720), "blue").save(data, "PNG")
    return data.getvalue()


def open_dialog():
    return click(open_page(ARRANGE_PAGE), "add_scene")


def upload(at, name, data):
    at.file_uploader(key="scene_upload").set_value([(name, data, "image/png")])
    return click(at, "confirm_add_scene")


def names(config):
    return [scene.title or scene.image.name for scene in ss2vid.load(config).scenes]


def test_add_title_card(projects):
    config = projects()
    at = open_dialog()
    at.segmented_control(key="scene_kind").set_value("Title card").run()
    at.text_input(key="scene_title").set_value("New")
    at.selectbox(key="scene_after").set_value(1)
    click(at, "confirm_add_scene")
    assert not at.exception and not at.error
    click(at, "save")
    assert names(config) == ["Hello", "New", "a.png"]


def test_upload_is_copied_at_once_and_config_waits_for_save(projects):
    config = projects()
    saved, original = config.read_bytes(), (config.parent / "a.png").read_bytes()
    at = upload(open_dialog(), "a.png", png())
    assert not at.exception and not at.error
    assert (config.parent / "a-2.png").read_bytes() == png()
    assert config.read_bytes() == saved and (config.parent / "a.png").read_bytes() == original
    click(at, "save")
    assert names(config) == ["Hello", "a.png", "a-2.png"]  # after the last scene, unless asked otherwise


def test_unusable_upload_is_refused_and_not_kept(projects):
    config = projects()
    at = upload(open_dialog(), "bad.png", b"no")
    assert not at.exception and "not a readable image" in at.error[0].value
    assert not (config.parent / "bad.png").exists()
    at.run()
    assert at.button(key="save").disabled


def test_image_stays_after_reload_and_can_be_picked(projects):
    config = projects()
    at = upload(open_dialog(), "b.png", png())
    assert "remove-3" in keys(at)
    click(at, "reload")
    assert "remove-3" not in keys(at)
    click(at, "add_scene")
    at.selectbox(key="scene_image").set_value("b.png")
    click(at, "confirm_add_scene")
    click(at, "save")
    assert names(config) == ["Hello", "a.png", "b.png"]


def test_logo_is_not_offered(projects):
    config = projects(text="logo: { image: logo.png }\n" + CONFIG)
    Image.new("RGB", (50, 50)).save(config.parent / "logo.png")
    assert open_dialog().selectbox(key="scene_image").options == ["a.png"]


def test_blank_title_and_missing_image_are_explained(projects):
    projects()
    at = click(open_dialog(), "confirm_add_scene")
    assert "Add or choose a screenshot." in at.error[0].value
    at.segmented_control(key="scene_kind").set_value("Title card").run()
    click(at, "confirm_add_scene")
    assert "needs a title" in at.error[0].value


def test_selection_follows_its_scene_when_one_is_added_before_it(projects):
    projects()
    at = open_page(EDIT_PAGE)
    at.selectbox(key="edit_step").set_value((2, 2)).run()
    click(at.switch_page(ARRANGE_PAGE).run(), "add_scene")
    at.selectbox(key="scene_image").set_value("a.png")
    at.selectbox(key="scene_after").set_value(0)
    click(at, "confirm_add_scene")
    at.switch_page(EDIT_PAGE).run()
    assert at.selectbox(key="edit_step").value == (3, 2)


def test_missing_logo_is_not_blamed_on_the_scenes(projects):
    projects(text="logo: { image: logo.png }\n" + CONFIG)
    at = open_page(ARRANGE_PAGE)
    assert "The logo logo.png was not found" in texts(at) and "this scene has an error" not in texts(at)


def test_upload_with_a_space_before_its_name_can_be_added(projects):
    config = projects()
    at = upload(open_dialog(), " b.png", png())
    assert not at.error
    click(at, "save")
    assert names(config)[-1] == "b.png"


def test_failed_upload_leaves_no_file(projects, monkeypatch):
    config = projects()

    def disk_full(path, data):
        with open(path, "wb") as file:
            file.write(data[:10])
        raise OSError("No space left on device")
    monkeypatch.setattr(Path, "write_bytes", disk_full)
    at = upload(open_dialog(), "b.png", png())
    assert "No space left" in at.error[0].value and not (config.parent / "b.png").exists()


def step_headlines(at):
    return [m.value for m in at.markdown if "Step" in m.value]


def test_every_step_has_a_blue_headline(projects):
    projects()
    at = open_page(ARRANGE_PAGE)
    assert step_headlines(at) == [":blue-badge[Step]", ":blue-badge[Step 1]", ":blue-badge[Step 2]"]
    press(click(at, "remove-2-1"), "Yes")
    assert step_headlines(at) == [":blue-badge[Step]", ":blue-badge[Step]"] and "Second line" in texts(at)


def test_only_step_has_no_buttons_that_do_nothing(projects):
    projects()
    at = open_page(ARRANGE_PAGE)
    assert "edit-1-1" in keys(at) and not {"up-1-1", "down-1-1", "remove-1-1"} & keys(at)
