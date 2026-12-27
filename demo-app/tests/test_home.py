"""The home page: its text, and links that open the other pages without losing unsaved changes."""
from video_helpers import ARRANGE_PAGE, open_page, projects, texts  # noqa: F401  (projects is a fixture)

HOME_PAGE = "app_pages/home/home_page.py"


def test_banner_and_bottom_line(projects):
    at = open_page(HOME_PAGE)
    page = "\n".join(h.value for h in at.html) + texts(at)
    for text in ("Screenshots in, demo video out", "Natural voice", "Smooth zooms", "Subtitles included", "Runs locally"):
        assert text in page


def test_links_open_every_page_in_order(projects):
    links = open_page(HOME_PAGE).page_link
    assert [link.value for link in links] == ["Start with a project", "Project", "Arrange Scenes", "Edit Scenes", "Generate"]


def test_home_keeps_unsaved_changes(projects):
    projects()
    at = open_page(ARRANGE_PAGE)
    at.button(key="add_step-2").click().run()
    at.switch_page(HOME_PAGE).run()
    at.switch_page(ARRANGE_PAGE).run()
    assert at.button(key="edit-2-3")
