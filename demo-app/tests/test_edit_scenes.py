import pytest
from video_helpers import (EDIT_PAGE, GENERATE_PAGE, PROJECT_PAGE, open_page, projects, switch_project,  # noqa: F401
                           texts)


def field(at, label):
    return next(w for w in [*at.text_input, *at.text_area] if w.label == label)


def choose(at, scene, step):
    return at.selectbox(key="edit_step").set_value((scene, step)).run()


def image(at):
    return at.get("image")[0].proto.imgs[0].url


def test_edit_and_save_writes_the_file(projects):
    config = projects()
    at = choose(open_page(EDIT_PAGE), 2, 1)
    field(at, "Narration").set_value("Changed – “line”").run()
    at.button(key="save").click().run()
    assert not at.exception
    text = config.read_text(encoding="utf-8")
    assert "Changed – “line”" in text and "# my notes" in text and "Second line" in text
    assert at.button(key="save").disabled


def test_unsaved_edit_redraws_still_without_writing(projects):
    config = projects()
    at = choose(open_page(EDIT_PAGE), 2, 1)
    before, saved = image(at), config.read_bytes()
    field(at, "Narration").set_value("Something else").run()
    assert image(at) != before and config.read_bytes() == saved
    assert not at.button(key="save").disabled


def test_edits_to_several_steps_are_saved_together(projects):
    config = projects()
    at = open_page(EDIT_PAGE)
    field(at, "Title").set_value("New title").run()
    choose(at, 2, 2)
    field(at, "Subtitle").set_value("Shown text").run()
    choose(at, 1, 1)
    assert field(at, "Title").value == "New title"
    at.button(key="save").click().run()
    text = config.read_text(encoding="utf-8")
    assert "New title" in text and "Shown text" in text


def test_outside_change_is_not_overwritten(projects):
    config = projects()
    at = open_page(EDIT_PAGE)
    field(at, "Title").set_value("Mine").run()
    config.write_text(config.read_text(encoding="utf-8").replace("Hello", "Theirs"), encoding="utf-8")
    at.button(key="save").click().run()
    assert at.error and "Theirs" in config.read_text(encoding="utf-8")
    at.button(key="reload").click().run()
    assert field(at, "Title").value == "Theirs"


def test_outside_change_is_picked_up_when_nothing_is_unsaved(projects):
    config = projects()
    at = open_page(EDIT_PAGE)
    config.write_text(config.read_text(encoding="utf-8").replace("Hello", "Theirs"), encoding="utf-8")
    at.run()
    assert field(at, "Title").value == "Theirs"


def test_blank_title_is_rejected(projects):
    config = projects()
    saved = config.read_bytes()
    at = open_page(EDIT_PAGE)
    field(at, "Title").set_value("  ").run()
    assert at.error and at.button(key="save").disabled and config.read_bytes() == saved


def test_switching_project_with_unsaved_edits_asks_first(projects):
    projects("alpha")
    projects("beta")
    at = open_page(EDIT_PAGE)
    field(at, "Title").set_value("Mine").run()
    switch_project(at, "beta").switch_page(EDIT_PAGE).run()
    assert at.warning and not at.text_input
    at.button(key="keep_editing").click().run()
    assert "alpha" in texts(at.sidebar) and field(at, "Title").value == "Mine"
    switch_project(at, "beta").switch_page(EDIT_PAGE).run()
    at.button(key="discard").click().run()
    assert "beta" in texts(at.sidebar) and field(at, "Title").value == "Hello"


def test_unsaved_edits_survive_a_visit_to_another_page(projects):
    projects()
    at = open_page(EDIT_PAGE)
    field(at, "Title").set_value("Mine").run()
    at.switch_page(PROJECT_PAGE).run()
    at.switch_page(EDIT_PAGE).run()
    assert field(at, "Title").value == "Mine" and not at.button(key="save").disabled


def effects(at):
    return next(w for w in at.multiselect if w.label == "Effects")


def test_effects_and_focus_are_edited_and_saved(projects):
    config = projects()
    at = choose(open_page(EDIT_PAGE), 2, 1)
    assert effects(at).value == ["highlight"] and field(at, "Focus area").value == "400, 200, 600, 300"
    before = image(at)
    effects(at).set_value(["zoom", "blur"]).run()
    field(at, "Focus area").set_value("focus: [100, 50, 640, 360]").run()  # as copied by ss2vid mark
    assert not at.exception and not at.error and image(at) != before
    at.button(key="save").click().run()
    text = config.read_text(encoding="utf-8")
    assert "[zoom, blur]" in text and "focus: [100, 50, 640, 360]" in text and "# my notes" in text


def test_effects_can_be_added_and_removed(projects):
    config = projects()
    at = choose(open_page(EDIT_PAGE), 2, 2)
    effects(at).set_value(["zoom"]).run()
    assert "needs a focus area" in at.error[0].value and at.button(key="save").disabled
    field(at, "Focus area").set_value("10, 20, 640, 360").run()
    assert not at.error
    choose(at, 2, 1)
    effects(at).set_value([]).run()
    field(at, "Focus area").set_value("").run()
    at.button(key="save").click().run()
    lines = config.read_text(encoding="utf-8").splitlines()
    assert "effect" not in lines[-2] and "focus" not in lines[-2]
    assert "effect: zoom" in lines[-1] and "focus: [10, 20, 640, 360]" in lines[-1]


@pytest.mark.parametrize("text", ["1, 2, 3", "left side", "1200, 0, 500, 100", "0, 0, 0, 10", "nan, 0, 1, 1"])
def test_wrong_focus_area_is_explained_and_not_saved(projects, text):
    config = projects()
    saved = config.read_bytes()
    at = choose(open_page(EDIT_PAGE), 2, 1)
    field(at, "Focus area").set_value(text).run()
    assert not at.exception and at.error and at.button(key="save").disabled and config.read_bytes() == saved


def test_title_card_has_no_effect_fields(projects):
    projects()
    at = open_page(EDIT_PAGE)
    assert not at.multiselect


def test_unsaved_warning_covers_both_pages(projects):
    projects()
    at = open_page(EDIT_PAGE)
    field(at, "Title").set_value("Mine").run()
    for page in (PROJECT_PAGE, GENERATE_PAGE):
        at.switch_page(page).run()
        assert "You have unsaved changes to the scenes." in at.warning[0].value
