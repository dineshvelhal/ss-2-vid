"""Page registry and role-based menus. Add new pages here."""
import streamlit as st

from lib import icons
from lib.user_lib import USER_TYPE

# ---------------------------------------------------------------- pages
# `help` is the tooltip shown when hovering the page in the navigation menu.
home_page = st.Page("app_pages/home/home_page.py", title="Home", icon=icons.HOME_ICON, default=True,
                    help="Welcome page")
login_page = st.Page("app_pages/home/login_page.py", title="Login", icon=icons.LOGIN_ICON, default=True,
                     help="Sign in, or create the admin account on first run")

project_page = st.Page("app_pages/video/project_page.py", title="Project", icon=icons.PROJECT_ICON,
                       help="See every scene of a video project")
edit_text_page = st.Page("app_pages/video/edit_text_page.py", title="Edit text", icon=icons.EDIT_TEXT_ICON,
                         help="Change titles, narration, subtitles and effects")
generate_page = st.Page("app_pages/video/generate_page.py", title="Generate", icon=icons.GENERATE_ICON,
                        help="Make the video, watch it and download it")

user_management_page = st.Page("app_pages/settings/user_management_page.py", title="User Management",
                               icon=icons.USERS_ICON, help="Add and remove users (admins only)")


# ---------------------------------------------------------------- menus
def no_user_pages() -> dict:
    return {"": [login_page]}


def guest_pages() -> dict:
    """Guests can look at projects and videos, but not edit text."""
    return {
        "Home": [home_page],
        "Video": [project_page, generate_page],
    }


def standard_pages() -> dict:
    return {
        "Home": [home_page],
        "Video": [project_page, edit_text_page, generate_page],
    }


def admin_pages() -> dict:
    return {
        **standard_pages(),
        "Settings": [user_management_page],
    }


def pages_for_role(user_type: USER_TYPE | None) -> dict:
    """Menu for the logged-in user's role; login only when nobody is logged in."""
    if user_type == "ADMIN":
        return admin_pages()
    if user_type == "STANDARD":
        return standard_pages()
    if user_type == "GUEST":
        return guest_pages()
    return no_user_pages()
