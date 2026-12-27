"""Page registry and menu. Add new pages here."""
import streamlit as st

from lib import icons

# ---------------------------------------------------------------- pages
# `help` is the tooltip shown when hovering the page in the navigation menu.
home_page = st.Page("app_pages/home/home_page.py", title="Home", icon=icons.HOME_ICON, default=True,
                    help="Welcome page")

project_page = st.Page("app_pages/video/project_page.py", title="Project", icon=icons.PROJECT_ICON,
                       help="Choose or add a project, and see every scene")
arrange_scenes_page = st.Page("app_pages/video/arrange_scenes_page.py", title="Arrange Scenes", icon=icons.ARRANGE_ICON,
                              help="Add, remove and re-order scenes and steps")
edit_scenes_page = st.Page("app_pages/video/edit_scenes_page.py", title="Edit Scenes", icon=icons.EDIT_SCENES_ICON,
                           help="Change titles, narration, subtitles and effects")
generate_page = st.Page("app_pages/video/generate_page.py", title="Generate", icon=icons.GENERATE_ICON,
                        help="Make the video, watch it and download it")


# ---------------------------------------------------------------- menu
def menu_pages() -> dict:
    return {
        "Home": [home_page],
        "Video": [project_page, arrange_scenes_page, edit_scenes_page, generate_page],
    }
