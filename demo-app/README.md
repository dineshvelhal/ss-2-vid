# ss2vid

A small app that runs the ss2vid library: add or choose a video project, edit its text and effects, and generate the
video. It is also the subject of the library's sample video.

It has no login, so it only accepts connections from the computer it runs on. Don't host it on a network as it is.

Built with Streamlit 1.68 and started from the streamlit-base starter. It includes:
- a neutral light and dark theme
- shared helpers in `lib/`

## Run it

From the repository root, once:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
ss2vid voices --download
```

Then, from `demo-app`:

```powershell
streamlit run app.py          # or .\run.ps1 (port 8000)
```

Projects are the folders in `examples/` that hold a config file. Set `SS2VID_PROJECTS` to use another folder.
Git ignores every project there except the sample, `demo-video`, so your own projects stay on your computer.

On the Project page, **New project** makes one from a name and your screenshots, and **Switch project** changes which one
you are working on. The other pages work on the current project, which the sidebar always shows.

**Arrange Scenes** adds, removes and re-orders scenes and steps. **Edit Scenes** changes the words and effects of one step.
They share the same unsaved changes, and nothing is written to the config file until you save on either page. A
screenshot you add is copied into the project folder at once. Removing a scene leaves its image there.

The Project page (**Config file** tab) and the Generate page both show the project's config file exactly as saved. It is
read-only there, and it still opens when the file has mistakes.

To run the tests, install `requirements-dev.txt`, then run `python -m pytest tests`.

## Layout

```
app.py                  entry point: logging, page config, logo, sidebar, navigation
app_pages/menu.py       page registry and menu
app_pages/home/         home page
app_pages/video/        Project, Arrange Scenes, Edit Scenes and Generate
lib/settings.py         app name, version, logo paths, workspace and projects folder
lib/st_lib.py           page setup, sidebar, show_info/warning/error/success, page_header, confirm_dialog
lib/projects.py         finds, chooses and creates projects, and draws their stills
lib/edits.py            the unsaved changes that Arrange Scenes and Edit Scenes share
lib/render_jobs.py      makes videos in the background
lib/json_store.py       small JSON-file record store
lib/icons.py            Material icon constants
static/home_banner.html the home page's banner; its styling is in home.css
images/                 logo.svg and logo_icon.svg, shown with st.logo
workspace/              application data files
.streamlit/config.toml  theme, fonts and client settings
tests/                  AppTest smoke tests
.claude/                Claude Code skills (/add-page, /remove-page) and the streamlit-page-developer agent
```

## Make it yours

1. Replace `images/logo.svg` and `images/logo_icon.svg`. The icon is also the browser tab icon.
2. In `.streamlit/config.toml`, set `primaryColor` and the other colours under `[theme.light]` and `[theme.dark]`.
3. Change `static/home_banner.html`, and the steps in `app_pages/home/home_page.py`, for your own home page.

