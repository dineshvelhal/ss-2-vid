"""Smoke tests: every page renders without raising.

Run from the project root:  python -m pytest tests
"""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]

# Every page of the app. Add new pages here.
PAGES = [
    "app_pages/home/home_page.py",
    "app_pages/video/project_page.py",
    "app_pages/video/arrange_scenes_page.py",
    "app_pages/video/edit_scenes_page.py",
    "app_pages/video/generate_page.py",
]


@pytest.fixture
def app(monkeypatch):
    monkeypatch.chdir(ROOT)
    return AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()


@pytest.mark.parametrize("page", PAGES)
def test_pages_render(app, page):
    app.switch_page(page).run()
    assert not app.exception, [e.value for e in app.exception]


def test_app_opens_on_home_without_a_login(app):
    assert not app.exception and not app.text_input
    assert any("Screenshots in, demo video out" in h.value for h in app.html)
