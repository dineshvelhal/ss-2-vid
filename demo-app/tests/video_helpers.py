"""Shared pieces for the video page tests."""
from pathlib import Path

import pytest
import streamlit as st
from PIL import Image
from streamlit.testing.v1 import AppTest

from lib import settings

ROOT = Path(__file__).resolve().parents[1]
PROJECT_PAGE = "app_pages/video/project_page.py"
ARRANGE_PAGE = "app_pages/video/arrange_scenes_page.py"
EDIT_PAGE = "app_pages/video/edit_scenes_page.py"
GENERATE_PAGE = "app_pages/video/generate_page.py"

CONFIG = """\
# my notes
size: [640, 360]
fps: 10
voice: { engine: silent }
scenes:
  - title: Hello
    tagline: World
  - image: a.png
    steps:
      - { say: First line, focus: [400, 200, 600, 300], effect: highlight }
      - { say: Second line }
"""


@pytest.fixture
def projects(tmp_path, monkeypatch):
    """An empty projects folder; call the result to add a project to it."""
    monkeypatch.chdir(ROOT)
    folder = tmp_path / "projects"
    folder.mkdir()
    monkeypatch.setattr(settings, "PROJECTS_DIR", folder)
    monkeypatch.setenv("SS2VID_CACHE", str(tmp_path / "cache"))
    st.cache_data.clear()
    st.cache_resource.clear()

    def add(name="sample", text=CONFIG, file="demo.yaml"):
        (folder / name).mkdir(exist_ok=True)
        Image.new("RGB", (1280, 720), "white").save(folder / name / "a.png")
        config = folder / name / file
        config.write_text(text, encoding="utf-8")
        return config
    add.folder = folder
    return add


def open_page(page):
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60)
    at.run()
    return at.switch_page(page).run()


def switch_project(at, name):
    """Choose a project on the Project page, then return to the page that was open."""
    at.switch_page(PROJECT_PAGE).run()
    return at.selectbox(key="project").select(name).run()


def texts(at) -> str:
    return "\n".join(str(e.value) for group in (at.markdown, at.text, at.caption, at.info, at.error, at.warning, at.success)
                     for e in group)
