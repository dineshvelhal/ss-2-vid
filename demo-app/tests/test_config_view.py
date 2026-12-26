import pytest
from video_helpers import CONFIG, EDIT_PAGE, GENERATE_PAGE, PROJECT_PAGE, open_page, projects, switch_project, texts  # noqa: F401

PAGES = [PROJECT_PAGE, GENERATE_PAGE]


@pytest.mark.parametrize("page", PAGES)
def test_config_is_shown_exactly_as_saved(projects, page):
    projects(text=CONFIG + "# Café “quotes” 🎬\n")
    at = open_page(page)
    assert not at.exception and len(at.code) == 1
    assert at.code[0].value.strip() == (CONFIG + "# Café “quotes” 🎬").strip()
    assert at.code[0].language == "yaml" and at.code[0].proto.show_line_numbers


@pytest.mark.parametrize("page", PAGES)
@pytest.mark.parametrize("text", [CONFIG.replace("effect:", "efect:"), "scenes: [oops\n"])
def test_config_with_mistakes_is_still_shown(projects, page, text):
    projects(text=text)
    at = open_page(page)
    assert not at.exception and at.error and at.code[0].value.strip() == text.strip()


def test_config_that_is_not_utf8_is_still_shown(projects):
    projects().write_bytes(b"scenes:\n  - title: caf\xe9\n")
    at = open_page(PROJECT_PAGE)
    assert not at.exception and at.error and "title: caf" in at.code[0].value


def test_project_page_has_scenes_and_config_tabs(projects):
    projects()
    at = open_page(PROJECT_PAGE)
    assert [tab.label for tab in at.tabs] == ["Scenes", "Config file"]
    assert len(at.tabs[0].get("image")) == 3 and len(at.tabs[1].code) == 1


def test_generate_page_opens_the_config_only_when_it_has_errors(projects):
    config = projects()
    at = open_page(GENERATE_PAGE)
    assert "demo.yaml" in at.expander[0].label and not at.expander[0].proto.expanded
    config.write_text(CONFIG.replace("effect:", "efect:"), encoding="utf-8")
    assert open_page(GENERATE_PAGE).expander[0].proto.expanded


def test_unsaved_edits_are_pointed_out_beside_the_config(projects):
    projects("alpha")
    projects("beta")
    at = open_page(EDIT_PAGE)
    at.text_input[0].set_value("Not saved").run()
    at.switch_page(PROJECT_PAGE).run()
    assert "unsaved" in texts(at.tabs[1]) and "Not saved" not in at.code[0].value
    switch_project(at, "beta")
    assert "unsaved" not in texts(at)
