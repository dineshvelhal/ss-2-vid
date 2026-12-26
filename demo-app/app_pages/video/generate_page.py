import logging

import streamlit as st

from lib.icons import CANCEL_ICON, DOWNLOAD_ICON, GENERATE_ICON
from lib.projects import cached_issues, fingerprint, list_projects, load_or_explain, project_picker, show_issues
from lib.render_jobs import get_jobs
from lib.st_lib import page_header, show_error, show_info, show_success, show_warning
from lib.user_lib import current_user_is_guest, get_current_user_name

LOG = logging.getLogger("generate_page")
STAGES = {"voice": (0.0, 0.1, "Recording the narration"), "pictures": (0.1, 0.89, "Drawing the pictures"),
          "finishing": (0.99, 0.01, "Finishing")}

page_header("Generate", GENERATE_ICON, "Make the video, then watch or download it.")

entry = project_picker()
if entry is None:
    st.stop()

jobs = get_jobs()
job = jobs.latest()
running = job is not None and job.status == "running"
project = load_or_explain(entry.config)
issues = cached_issues(fingerprint(entry.config, project), project) if project else []
show_issues(issues)
broken = project is None or any(issue.level == "error" for issue in issues)


def start() -> None:
    try:
        jobs.start(entry.config)
        LOG.info(f"User '{get_current_user_name()}' started {entry.config}")
    except RuntimeError:
        pass  # someone else was quicker; the page now shows their progress


@st.fragment(run_every=1)
def progress() -> None:
    if job.status != "running":
        st.rerun()  # the whole page, to show the result
    before, share, label = STAGES[job.stage]
    st.progress(min(1.0, before + share * job.fraction), f"{label}...")
    if not current_user_is_guest():
        st.button("Cancel", key="cancel", icon=CANCEL_ICON, on_click=jobs.cancel, disabled=job.stop.is_set())


edit = st.session_state.get("edit")
if edit and edit["dirty"] and edit["config"] == entry.config:
    show_warning("You have unsaved changes on the Edit text page. The video uses the saved text.")

if not current_user_is_guest():
    st.button("Generate video", key="generate", type="primary", icon=GENERATE_ICON, on_click=start,
              disabled=running or broken)

if running:
    if job.config != entry.config:
        name = next((p.name for p in list_projects() if p.config == job.config), job.config.stem)
        show_info(f"A video is being made for {name}. You can start another when it's finished.")
    progress()
elif job is not None and job.config == entry.config:
    if job.status == "done":
        show_success(f"The video is ready: {job.result.duration:.0f} seconds long.")
    elif job.status == "cancelled":
        show_info("Generating was cancelled. Any earlier video is unchanged.")
    else:
        show_error(job.error)

if project is None:
    st.stop()
video = project.output
subtitles = video.with_suffix(".srt")
if not video.exists():
    if not running:
        st.caption("This project has no video yet.")
    st.stop()

files = fingerprint(entry.config, project)
changed = max(modified for _, modified in files) > video.stat().st_mtime_ns
if job is not None and job.status == "done" and job.config == entry.config:
    changed = changed or files != job.files  # also notices a replaced file that has an old date
if changed and not running:
    show_warning("This video is out of date: the project changed after it was made.")
with st.container(horizontal=True):
    st.download_button("Download video", video.read_bytes(), video.name, "video/mp4", icon=DOWNLOAD_ICON,
                       key="download_video", on_click="ignore")
    if subtitles.exists():
        st.download_button("Download subtitles", subtitles.read_bytes(), subtitles.name, "application/x-subrip",
                           icon=DOWNLOAD_ICON, key="download_subtitles", on_click="ignore")
st.video(str(video), alt=f"Demo video of {entry.name}", width=960)
