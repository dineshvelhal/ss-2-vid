import logging
from pathlib import Path

import streamlit as st

from lib import settings
from lib.icons import HOME_ICON
from lib.st_lib import page_header

LOG = logging.getLogger("home_page")

page_header(f"Welcome to {settings.APP_NAME}", HOME_ICON, settings.APP_DESCRIPTION)

# Streamlit 1.68 needs a Path object to load a local file; a plain string is treated as HTML.
st.html(Path("static/home.html"))
