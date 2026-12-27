"""Find, choose and create video projects, and draw their stills. All video work is done by the ss2vid library."""
import json
import logging
import re
import shutil
import uuid
from dataclasses import dataclass
from pathlib import Path

import ss2vid
import streamlit as st

from lib import settings
from lib.icons import ADD_ICON
from lib.st_lib import show_error, show_info, show_warning, toast_success

LOG = logging.getLogger(__name__)
STILL_WIDTH = 960
THUMBNAIL_WIDTH = 320
MAX_NAME = 100
IMAGE_TYPES = ["png", "jpg", "jpeg", "webp"]
STARTER = """\
output: demo.mp4
voice: { engine: kokoro, name: af_heart }

scenes:
"""
RESERVED = re.compile(r"(con|prn|aux|nul|com\d|lpt\d)(\..*)?", re.IGNORECASE)  # names Windows keeps for itself


@dataclass(frozen=True)
class ProjectEntry:
    name: str
    config: Path


def list_projects() -> list[ProjectEntry]:
    """One entry for each config file directly inside a project folder."""
    entries = []
    folders = sorted(settings.PROJECTS_DIR.iterdir()) if settings.PROJECTS_DIR.is_dir() else []
    for folder in folders:
        hidden = folder.name.startswith(".")
        configs = sorted(folder.glob("*.yaml")) if folder.is_dir() and not hidden else []
        for config in configs:
            name = folder.name if len(configs) == 1 else f"{folder.name} / {config.stem}"
            entries.append(ProjectEntry(name, config))
    return entries


def _current() -> ProjectEntry | None:
    """The project chosen on the Project page, or the first one."""
    entries = list_projects()
    chosen = st.session_state.get("current_project")
    return next((entry for entry in entries if entry.name == chosen), entries[0] if entries else None)


def select_project(name: str) -> None:
    """Make this the project that every page works on."""
    st.session_state["current_project"] = name


def current_project() -> ProjectEntry | None:
    """The project to work on. Says where to add one when there is none."""
    entry = _current()
    if entry is None:
        show_info("There are no projects yet. Add one on the Project page.")
    return entry


def sidebar_project() -> None:
    """Show the current project in the sidebar of every page."""
    entry = _current()
    with st.sidebar.container(border=True, gap="xxsmall"):
        st.caption("Current project")
        st.text(entry.name if entry else "None yet")


def project_switcher() -> ProjectEntry | None:
    """The Project page's controls: choose the current project, or add a new one."""
    entry = _current()
    with st.container(horizontal=True, vertical_alignment="bottom"):
        if entry:
            st.session_state["project"] = entry.name
            st.selectbox("Switch project", [p.name for p in list_projects()], key="project",
                         on_change=lambda: select_project(st.session_state["project"]))
        if st.button("New project", key="new_project", icon=ADD_ICON):
            new_project_dialog()
    if entry is None:
        show_info("There are no projects yet. Choose New project to make one from your screenshots.")
    return entry


@st.dialog("New project", icon=ADD_ICON)
def new_project_dialog() -> None:
    name = st.text_input("Name", key="new_name", placeholder="My product demo", max_chars=MAX_NAME)
    images = st.file_uploader("Screenshots", type=IMAGE_TYPES, accept_multiple_files=True,
                              key="new_images", help="Each becomes a scene, in file name order. 3840 x 2160 images "
                                                     "stay sharp when zoomed.")
    st.caption("Your screenshots are copied into a new project folder, with a starter demo.yaml.")
    if st.button("Create project", key="create_project", type="primary", icon=ADD_ICON):
        try:
            entry = create_project(name, [(image.name, image.getvalue()) for image in images])
        except (ValueError, OSError) as e:
            show_error(str(e))
            return
        select_project(entry.name)
        toast_success(f"Created {entry.name}. Add narration on the Edit Scenes page.")
        st.rerun()


def create_project(name: str, images: list[tuple[str, bytes]]) -> ProjectEntry:
    """Make a project folder with these screenshots, a title card and one scene for each screenshot.

    Raises ValueError, leaving nothing behind, when the name or a screenshot can't be used.
    """
    name = name.strip()
    if (not re.fullmatch(r"\w[\w .-]*", name) or name.endswith(".") or len(name) > MAX_NAME
            or RESERVED.fullmatch(name)):
        raise ValueError("Give the project a name using letters, numbers, spaces, hyphens or underscores.")
    folder = settings.PROJECTS_DIR / name
    if folder.exists():
        raise ValueError(f"There is already a project folder called {name}.")
    if not images:
        raise ValueError("Add at least one screenshot.")

    settings.PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
    # Built under a temporary name, so that a half-made project is never listed.
    partial = settings.PROJECTS_DIR / f".new-{uuid.uuid4().hex[:8]}"
    partial.mkdir()
    try:
        # json.dumps gives a quoted string that is also valid YAML.
        scenes = [f"  - title: {json.dumps(name, ensure_ascii=False)}\n"]
        for file_name, data in sorted(images, key=lambda image: _natural(image[0])):
            path = _unused(partial / _file_name(file_name))
            path.write_bytes(data)
            scenes.append(f"  - image: {json.dumps(path.name, ensure_ascii=False)}\n")
        config = partial / "demo.yaml"
        config.write_text(STARTER + "\n".join(scene + '    say: ""\n' for scene in scenes), encoding="utf-8")
        if errors := [issue.message for issue in ss2vid.load(config).validate() if issue.level == "error"]:
            raise ValueError(" ".join(errors))
        partial.rename(folder)
    except BaseException:
        shutil.rmtree(partial, ignore_errors=True)
        raise
    LOG.info(f"Created project {folder}")
    return ProjectEntry(name, folder / "demo.yaml")


def project_images(config: Path, project: ss2vid.Project) -> list[str]:
    """Names of the images in the project folder that a scene can use. The logo is left out."""
    logo = project.logo.image if project.logo else None
    return sorted((file.name for file in config.parent.iterdir()
                   if file.suffix.lower().removeprefix(".") in IMAGE_TYPES and file.is_file() and file.resolve() != logo), key=_natural)


def store_image(config: Path, name: str, data: bytes) -> Path:
    """Copy an uploaded image into the project folder, without replacing a file that is there."""
    path = _unused(config.parent / _file_name(name))
    try:
        path.write_bytes(data)
    except OSError:
        path.unlink(missing_ok=True)  # it may be half written
        raise
    return path


def _file_name(name: str) -> str:
    """An uploaded file's name as a config can hold it: without folders, or spaces around it."""
    return Path(name).name.strip()


def _natural(name: str) -> list:
    """Sorts shot-2 before shot-10."""
    return [int(part) if part.isdecimal() else part.lower() for part in re.split(r"(\d+)", name)]


def _unused(path: Path) -> Path:
    n, wanted = 2, path
    while path.exists():
        path, n = wanted.with_stem(f"{wanted.stem}-{n}"), n + 1
    return path


def load_or_explain(config: Path) -> ss2vid.Project | None:
    """The loaded project, or None after showing every problem in its config."""
    try:
        return ss2vid.load(config)
    except ss2vid.ConfigError as e:
        show_issues(e.issues)
        return None


def show_config(config: Path) -> None:
    """The config file exactly as saved, read-only. Also works when it has mistakes."""
    try:
        text = config.read_text(encoding="utf-8-sig", errors="replace")
    except OSError as e:
        show_error(f"{config.name} can't be read: {e.strerror}")
        return
    st.code(text, language="yaml", line_numbers=True, wrap_lines=True)


def show_issues(issues: list[ss2vid.Issue]) -> None:
    for issue in issues:
        (show_error if issue.level == "error" else show_warning)(issue.message)


def fingerprint(config: Path, project: ss2vid.Project) -> tuple:
    """Changes whenever the config or a file it uses changes, so cached results stay right."""
    return _stamps(project, config, *(scene.image for scene in project.scenes if scene.image))


def _stamps(project: ss2vid.Project, *files: Path) -> tuple:
    """When these files, the logo and the font were last changed."""
    files += (project.logo.image,) if project.logo else ()
    files += (project.style.font,) if project.style.font else ()
    return tuple((str(file), file.stat().st_mtime_ns if file.exists() else 0) for file in files)


@st.cache_data(max_entries=20, show_spinner=False)
def cached_issues(files: tuple, _project: ss2vid.Project) -> list[ss2vid.Issue]:
    return _project.validate()


@st.cache_data(max_entries=200, show_spinner=False)
def cached_still(files: tuple, _project: ss2vid.Project, scene: int, step: int):
    """A step's still with its focus area outlined, small enough for a page."""
    return small(ss2vid.preview(_project, scene, step, outline=True))


def thumbnail(project: ss2vid.Project, scene: int):
    """A small still of a scene's first step, or the issues that prevent it. Includes unsaved changes."""
    item = project.scenes[scene - 1]
    # Without the scene's number, so that moving a scene doesn't draw it again.
    looks = repr((item, project.size, project.logo, project.style))
    return _cached_thumbnail(looks, _stamps(project, *([item.image] if item.image else [])), project, scene)


@st.cache_data(max_entries=500, show_spinner=False)
def _cached_thumbnail(looks: str, files: tuple, _project: ss2vid.Project, _scene: int):
    try:
        return small(ss2vid.preview(_project, _scene), THUMBNAIL_WIDTH)
    except ss2vid.ConfigError as e:
        return e.issues


def small(image, width: int = STILL_WIDTH):
    image.thumbnail((width, width))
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
