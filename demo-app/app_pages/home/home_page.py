import logging
from pathlib import Path

import streamlit as st

from app_pages.menu import arrange_scenes_page, edit_scenes_page, generate_page, project_page
from lib import settings
from lib.icons import HOME_ICON, LOCAL_ICON, SUBTITLES_ICON, VOICE_ICON, ZOOM_ICON
from lib.st_lib import page_header

LOG = logging.getLogger("home_page")
STEPS = [(project_page, "Add or choose a project, and see every scene."),
         (arrange_scenes_page, "Add, remove and re-order scenes and steps."),
         (edit_scenes_page, "Change words and effects, and see the result at once."),
         (generate_page, "Make the video with one click, then watch it.")]
FEATURES = [(VOICE_ICON, "Natural voice"), (ZOOM_ICON, "Smooth zooms"), (SUBTITLES_ICON, "Subtitles included"),
            (LOCAL_ICON, "Runs locally")]

page_header(f"Welcome to {settings.APP_NAME}", HOME_ICON, settings.APP_DESCRIPTION)

# Streamlit 1.68 needs a Path object to load a local file; a plain string is treated as HTML.
st.html(Path("static/home.css"))

with st.container(key="home_page"):  # home.css lays out the page by this container's width
    with st.container(key="home_hero"):
        st.html(Path("static/home_banner.html"))
        st.page_link(project_page, label="Start with a project", help="")

    # Page links open a page without reloading the app, so unsaved changes are kept. home.css stretches each over its card.
    # help="" hides the tooltip from menu.py, which would repeat the text and cover the card.
    with st.container(key="home_steps"):
        for number, (page, text) in enumerate(STEPS, start=1):
            with st.container(key=f"home_step_{number}", height="stretch", gap="xxsmall"):
                with st.container(key=f"home_icon_{number}", width="content"):
                    st.markdown(page.icon)
                st.html(f'<span class="home-number">{number}</span>')
                st.page_link(page, icon="", help="")
                with st.container(key=f"home_text_{number}"):
                    st.caption(text)
                st.html('<span class="home-open" aria-hidden="true">Open →</span>')

with st.container(key="home_features", horizontal=True, gap="medium"):
    for icon, text in FEATURES:
        st.markdown(f"{icon} {text}", width="content")
