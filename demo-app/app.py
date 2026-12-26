"""Application entry point: `streamlit run app.py`."""
import streamlit as st

from app_pages.menu import menu_pages
from lib.projects import sidebar_project
from lib.st_lib import configure_page, configure_sidebar, page_footer, setup_logging, track_page_switch

setup_logging()
configure_page()
sidebar_project()
configure_sidebar()

page = st.navigation(menu_pages(), position="sidebar", expanded=True)
track_page_switch(page.title)
page.run()
page_footer()
