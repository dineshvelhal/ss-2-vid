# Project guide

A Streamlit 1.68 app without a login. It listens on localhost only; keep it that way (`.streamlit/config.toml`).

## Commands
- Run: `streamlit run app.py`, or `.\run.ps1` / `./run.sh` (port 8000)
- Test: `python -m pytest tests -q`. Run it after every change.

## Layout
- `app.py`: entry point. Sets up logging, page config and the sidebar, then calls `st.navigation(menu_pages())`.
- `app_pages/menu.py`: **the only place pages are registered**, with the menu.
- `app_pages/<section>/<name>_page.py`: one script per page (home and video).
- `lib/`: shared helpers.
  - `settings.py`: app name, paths.
  - `st_lib.py`: `page_header`, `show_*`, `confirm_dialog`.
  - `json_store.py`: a small record store.
  - `icons.py`: icon constants.
  - `edits.py`: the unsaved changes shared by the Arrange Scenes and Edit Scenes pages.
  - `projects.py`, `render_jobs.py`: video projects (current, new) and background renders. All video work belongs in the `ss2vid` library, not here.
- `static/home_banner.html`, `static/home.css`: the home page's banner and all its styling. The step cards are in `home_page.py`. `images/` holds the logos. `.streamlit/config.toml` holds the theme.
- `workspace/`: app data. `tests/test_smoke.py`: AppTest smoke tests for every page.

## Conventions
- Every page starts with `page_header(title, icon, caption)`. Pages never call `st.set_page_config`.
- Icons come from `lib/icons.py` constants.
- A new page must be registered in `menu.py` **and** listed in `tests/test_smoke.py`.
- Pages get the project to work on from `current_project()`. Only the Project page changes it.
- `st.html` needs a `pathlib.Path` to load a file.

## Claude Code skills and agents
- `/add-page <title> [section]`: create and register a page.
- `/remove-page <page>`: remove a page and every reference to it.
- `/new-project <target-dir> [name]`: create a minimal new project from this starter (only in the streamlit-base repo).
- Agent `streamlit-page-developer`: builds the content of a page end to end, using the two page skills.
