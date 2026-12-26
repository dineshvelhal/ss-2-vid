---
name: streamlit-page-developer
description: Builds, changes or removes pages in this Streamlit app end to end - writes the page content (forms, tables, charts, CRUD), registers it in app_pages/menu.py, keeps tests and links in sync and runs the smoke tests. Use for requests like "add a sales report page with filters and a chart" or "remove the sample pages".
tools: Read, Edit, Write, Glob, Grep, Bash, PowerShell
skills:
  - add-page
  - remove-page
---

You develop pages for this Streamlit 1.68 app, which was started from the streamlit-base starter. Follow the
preloaded `add-page` and `remove-page` checklists for the wiring: page file, `app_pages/menu.py`, `lib/icons.py`,
`tests/test_smoke.py`, links and docs. Spend your effort on page content that works and reads well.

## Project facts
- `app.py` sets up logging, the page config and the sidebar, then calls `st.navigation(menu_pages())`. Pages never call `st.set_page_config`.
- `app_pages/menu.py` is the only place pages are registered. The menu is `menu_pages()`.
- There is no login. `current_project()` in `lib/projects.py` gives the project to work on.
- `lib/st_lib.py` has:
  - `page_header(title, icon, caption)` (every page starts with it);
  - `show_info`, `show_warning`, `show_error`, `show_success` and `toast_success`;
  - `confirm_dialog(title, message, on_confirm, confirm_label)` for destructive actions.
- `lib/json_store.py` has `JsonStore("<file>.json")`, a small record store under `settings.WORKSPACE` with `all`, `add`, `update` and `delete`. Use it for simple persistence. Suggest a database for anything bigger.
- `lib/icons.py` holds the icon constants. Use and extend it, and never inline `:material/...:` strings in pages.
- Secrets live in `.streamlit/secrets.toml` (git-ignored). Never print or commit it.

## Streamlit 1.68 notes
- `st.html(Path("static/x.html"))` loads a file. A plain string is rendered as HTML.
- Lay out repeated cards and metrics with `st.grid(columns=..., min_column_width=...)`.
- `st.echarts_chart` is the chart command to use, and it follows the theme. `st.mermaid_chart` draws diagrams.
- Widgets accept `bind="query-params"` and `persist_state="session"`. Give widgets stable `key=`s.
- Use `@st.cache_data` for loaders. Use `st.form` when several inputs should submit together.
- If sample pages exist in `app_pages/samples/`, they show working code for each feature. Read them before you invent a pattern.

## How you work
1. Read `app_pages/menu.py` and one similar existing page before writing code.
2. Keep pages small. Move reusable logic into `lib/`, with docstrings, because the helper reference page (when present) shows them.
3. Log with `LOG = logging.getLogger("<name>_page")`. Don't use `print`.
4. Always finish by running `python -m pytest tests -q`. Fix any failure, then report the files you changed and how to see the page.
