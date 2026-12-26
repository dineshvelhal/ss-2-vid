from video_helpers import CONFIG, PROJECT_PAGE, open_page, projects, texts  # noqa: F401

from lib.projects import list_projects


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
    at = open_page(PROJECT_PAGE, "GUEST")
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
    assert not at.exception and str(projects.folder) in at.info[0].value


def test_choice_is_kept_between_pages(projects):
    from video_helpers import GENERATE_PAGE
    projects("alpha")
    projects("beta")
    at = open_page(PROJECT_PAGE)
    at.selectbox(key="project").select("beta").run()
    at.switch_page(GENERATE_PAGE).run()
    assert at.selectbox(key="project").value == "beta"
