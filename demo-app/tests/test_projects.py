import io

import pytest
import ss2vid
from PIL import Image
from video_helpers import (CONFIG, EDIT_PAGE, GENERATE_PAGE, PROJECT_PAGE, open_page, projects, switch_project,  # noqa: F401
                           texts)

from lib.projects import create_project, list_projects


def test_lists_folders_with_a_config(projects):
    projects("beta")
    projects("alpha", file="one.yaml")
    projects("alpha", file="two.yaml")
    (projects.folder / "empty").mkdir()
    assert [p.name for p in list_projects()] == ["alpha / one", "alpha / two", "beta"]


def test_missing_folder_is_the_same_as_empty(projects):
    projects.folder.rmdir()
    assert list_projects() == []


def test_project_page_shows_every_step(projects):
    projects()
    at = open_page(PROJECT_PAGE)
    assert not at.exception and len(at.get("image")) == 3
    shown = texts(at)
    assert all(words in shown for words in ("First line", "Second line", "Hello", "World", "highlight"))


def test_project_page_shows_config_errors(projects):
    projects(text=CONFIG.replace("effect:", "efect:"))
    at = open_page(PROJECT_PAGE)
    assert not at.exception and any("did you mean 'effect'" in e.value for e in at.error)


def test_project_page_shows_file_errors(projects):
    (projects().parent / "a.png").unlink()
    at = open_page(PROJECT_PAGE)
    assert not at.exception and any("a.png was not found" in e.value for e in at.error)


def test_empty_projects_folder_explains_what_to_do(projects):
    at = open_page(PROJECT_PAGE)
    assert not at.exception and "New project" in at.info[0].value and at.button(key="new_project")
    for page in (EDIT_PAGE, GENERATE_PAGE):
        at.switch_page(page).run()
        assert not at.exception and "Project page" in at.info[0].value
    assert "None yet" in texts(at.sidebar)


def png(size=(1920, 1080)):
    data = io.BytesIO()
    Image.new("RGB", size, "white").save(data, "PNG")
    return data.getvalue()


def test_sidebar_shows_the_current_project_on_every_page(projects):
    projects("alpha")
    projects("beta")
    at = open_page(PROJECT_PAGE)
    assert "alpha" in texts(at.sidebar)
    at.selectbox(key="project").select("beta").run()
    assert "beta" in texts(at.sidebar) and "alpha" not in texts(at.sidebar)
    for page in (EDIT_PAGE, GENERATE_PAGE, "app_pages/home/home_page.py", PROJECT_PAGE):
        at.switch_page(page).run()
        assert "beta" in texts(at.sidebar)
        assert any(box.key == "project" for box in at.selectbox) == (page == PROJECT_PAGE)
    assert at.selectbox(key="project").value == "beta"


def test_edit_and_generate_use_the_current_project(projects):
    projects("alpha")
    projects("beta", text=CONFIG.replace("Hello", "Beta title"))
    at = switch_project(open_page(PROJECT_PAGE), "beta")
    at.switch_page(EDIT_PAGE).run()
    assert at.text_input[0].value == "Beta title"


def test_new_project_is_created_and_selected(projects):
    projects("alpha")
    at = open_page(PROJECT_PAGE)
    at.button(key="new_project").click().run()
    at.text_input(key="new_name").set_value("My demo")
    at.file_uploader(key="new_images").set_value([("shot-10.png", png(), "image/png"), ("shot-2.png", png(), "image/png")])
    at.button(key="create_project").click().run()
    assert not at.exception and not at.error
    assert "My demo" in texts(at.sidebar) and at.selectbox(key="project").value == "My demo"
    project = ss2vid.load(projects.folder / "My demo" / "demo.yaml")
    assert [s.title or s.image.name for s in project.scenes] == ["My demo", "shot-2.png", "shot-10.png"]


def test_problem_with_a_new_project_is_shown_in_the_dialog(projects):
    projects("alpha")
    at = open_page(PROJECT_PAGE)
    at.button(key="new_project").click().run()
    at.text_input(key="new_name").set_value("Alpha")
    at.button(key="create_project").click().run()
    assert not at.exception and at.error


def test_created_project_can_be_rendered(projects):
    entry = create_project("Éa 1", [("a.png", png())])
    project = ss2vid.load(entry.config)
    project.voice.engine = "silent"
    project.size, project.fps = (640, 360), 5
    assert ss2vid.render(project).video == entry.config.parent / "demo.mp4"


@pytest.mark.parametrize("name", ["", "  ", "..", "a/b", "a\\b", "CON", "com1", ".hidden", "ends.", "what?", "x" * 101, "taken", "TAKEN"])
def test_bad_or_used_names_are_refused(projects, name):
    projects("taken")
    with pytest.raises(ValueError):
        create_project(name, [("a.png", png())])
    assert [p.name for p in projects.folder.iterdir()] == ["taken"]


def test_failed_creation_leaves_nothing_behind(projects):
    with pytest.raises(ValueError, match="at least one"):
        create_project("New", [])
    with pytest.raises(ValueError, match="broken.png"):
        create_project("New", [("a.png", png()), ("broken.png", b"not an image")])
    assert list(projects.folder.iterdir()) == []


def test_screenshots_with_the_same_name_are_all_kept(projects):
    entry = create_project("New", [("a.png", png()), ("A.png", png()), ("../a.png", png())])
    assert len(ss2vid.load(entry.config).scenes) == 4 and len(list(entry.config.parent.glob("*.png"))) == 3


def test_projects_folder_is_made_when_missing(projects):
    projects.folder.rmdir()
    assert create_project("New", [("a.png", png())]).config.exists()


def test_starter_config_is_short_and_editable(projects):
    entry = create_project("My demo", [("it's #1.png", png((3840, 2160)))])
    assert entry.config.read_text(encoding="utf-8") == """\
output: demo.mp4
voice: { engine: kokoro, name: af_heart }

scenes:
  - title: "My demo"
    say: ""

  - image: "it's #1.png"
    say: ""
"""
    project = ss2vid.load(entry.config)
    project.set_text(2, 1, "say", "Here it is.")
    project.set_effects(2, 1, ["zoom"], ss2vid.Box(10, 20, 900, 500))
    project.save()
    assert ss2vid.load(entry.config) == project


def test_scenes_start_collapsed(projects):
    projects()
    at = open_page(PROJECT_PAGE)
    assert [e.label for e in at.expander] == ["Scene 1: Title card", "Scene 2: a.png"]
    assert not any(e.proto.expanded for e in at.expander)
    assert [len(e.get("image")) for e in at.expander] == [1, 2]


def test_menu_calls_the_page_edit_scenes(projects):
    projects()
    at = open_page(EDIT_PAGE)
    assert not at.exception and "Edit Scenes" in at.subheader[0].value


def test_screenshot_with_a_space_before_its_name_can_be_used(projects):
    entry = create_project("Spaced", [(" a.png", png())])
    assert ss2vid.load(entry.config).scenes[1].image.name == "a.png"
