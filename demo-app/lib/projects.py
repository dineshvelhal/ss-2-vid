"""Find video projects and draw their stills. All video work is done by the ss2vid library."""
from dataclasses import dataclass
from pathlib import Path

import ss2vid
import streamlit as st

from lib import settings
from lib.st_lib import show_error, show_info, show_warning

STILL_WIDTH = 960


@dataclass(frozen=True)
class ProjectEntry:
    name: str
    config: Path


def list_projects() -> list[ProjectEntry]:
    """One entry for each config file directly inside a project folder."""
    entries = []
    folders = sorted(settings.PROJECTS_DIR.iterdir()) if settings.PROJECTS_DIR.is_dir() else []
    for folder in folders:
        configs = sorted(folder.glob("*.yaml")) if folder.is_dir() else []
        for config in configs:
            name = folder.name if len(configs) == 1 else f"{folder.name} / {config.stem}"
            entries.append(ProjectEntry(name, config))
    return entries


def project_picker() -> ProjectEntry | None:
    """The project to work on, shared by all video pages. Explains what to do when there is none."""
    entries = {entry.name: entry for entry in list_projects()}
    if not entries:
        show_info(f"There are no projects yet. Put a folder with screenshots and a config file (.yaml) in "
                  f"{settings.PROJECTS_DIR}, then reload this page.")
        return None
    # The widget's own value is dropped on pages that don't show it, so the choice is also kept separately.
    chosen = st.session_state.get("project", st.session_state.get("chosen_project"))
    st.session_state["project"] = chosen if chosen in entries else next(iter(entries))
    st.session_state["chosen_project"] = st.selectbox("Project", list(entries), key="project")
    return entries[st.session_state["chosen_project"]]


def load_or_explain(config: Path) -> ss2vid.Project | None:
    """The loaded project, or None after showing every problem in its config."""
    try:
        return ss2vid.load(config)
    except ss2vid.ConfigError as e:
        show_issues(e.issues)
        return None


def show_issues(issues: list[ss2vid.Issue]) -> None:
    for issue in issues:
        (show_error if issue.level == "error" else show_warning)(issue.message)


def fingerprint(config: Path, project: ss2vid.Project) -> tuple:
    """Changes whenever the config or a file it uses changes, so cached results stay right."""
    files = [config, *(scene.image for scene in project.scenes if scene.image)]
    files += [project.logo.image] if project.logo else []
    files += [project.style.font] if project.style.font else []
    return tuple((str(file), file.stat().st_mtime_ns if file.exists() else 0) for file in files)


@st.cache_data(max_entries=20, show_spinner=False)
def cached_issues(files: tuple, _project: ss2vid.Project) -> list[ss2vid.Issue]:
    return _project.validate()


@st.cache_data(max_entries=200, show_spinner=False)
def cached_still(files: tuple, _project: ss2vid.Project, scene: int, step: int):
    """A step's still with its focus area outlined, small enough for a page."""
    return small(ss2vid.preview(_project, scene, step, outline=True))


def small(image):
    image.thumbnail((STILL_WIDTH, STILL_WIDTH))
    return image


def focus_text(focus: ss2vid.Box | None) -> str:
    return f"{focus.x:.10g}, {focus.y:.10g}, {focus.w:.10g}, {focus.h:.10g}" if focus else ""


def parse_focus(text: str) -> ss2vid.Box | None:
    """Read "x, y, width, height", or the whole line that ss2vid mark copies. Blank means no focus area."""
    numbers = text.strip().removeprefix("focus:").strip().removeprefix("[").removesuffix("]")
    if not numbers.strip():
        return None
    try:
        return ss2vid.Box(*(float(n) for n in numbers.split(",")))
    except (TypeError, ValueError):
        raise ValueError("The focus area must be four numbers: x, y, width, height.") from None


def scene_name(scene: ss2vid.Scene) -> str:
    return "Title card" if scene.title is not None else scene.image.name
