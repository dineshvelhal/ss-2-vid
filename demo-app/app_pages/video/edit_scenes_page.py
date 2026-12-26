import logging

import ss2vid
import streamlit as st

from lib.icons import CANCEL_ICON, EDIT_SCENES_ICON, REFRESH_ICON, SAVE_ICON
from lib.projects import (current_project, fingerprint, focus_text, load_or_explain, parse_focus, scene_name, select_project,
                          show_issues, small)
from lib.st_lib import page_header, show_error, show_warning, toast_success

LOG = logging.getLogger("edit_scenes_page")

page_header("Edit Scenes", EDIT_SCENES_ICON, "Change titles, narration, subtitles and effects. Nothing is written until you save.")

# st.session_state["edit"]: the project being edited, kept until it is saved, reloaded or discarded.
#   name, config, project, files (fingerprint when loaded), dirty, version (makes new fields after a reload)


def forget_edits() -> None:
    st.session_state.pop("edit", None)


entry = current_project()
if entry is None:
    st.stop()

edit = st.session_state.get("edit")
if edit and edit["config"] != entry.config and edit["dirty"]:
    show_warning(f"{edit['name']} has unsaved changes.")
    with st.container(horizontal=True):
        st.button("Keep editing", key="keep_editing", type="primary", icon=EDIT_SCENES_ICON,
                  on_click=select_project, args=(edit["name"],))
        st.button("Discard changes", key="discard", icon=CANCEL_ICON, on_click=forget_edits)
    st.stop()

if (edit is None or edit["config"] != entry.config
        or (not edit["dirty"] and edit["files"] != fingerprint(entry.config, edit["project"]))):
    loaded = load_or_explain(entry.config)
    if loaded is None:
        forget_edits()
        st.stop()
    version = st.session_state["edit_version"] = st.session_state.get("edit_version", 0) + 1
    edit = st.session_state["edit"] = {"name": entry.name, "config": entry.config, "project": loaded, "dirty": False,
                                       "files": fingerprint(entry.config, loaded), "version": version}
project = edit["project"]

steps = {(i, j): f"Scene {i}, step {j}: {scene_name(scene)}" if len(scene.steps) > 1
         else f"Scene {i}: {scene_name(scene)}"
         for i, scene in enumerate(project.scenes, start=1) for j in range(1, len(scene.steps) + 1)}
if st.session_state.get("edit_step") not in steps:
    st.session_state.pop("edit_step", None)

st.markdown("#### Select a scene and step to edit")
scene_number, step_number = st.selectbox("Scene and step", list(steps), format_func=steps.get, key="edit_step",
                                         persist_state="session", label_visibility="collapsed")
scene = project.scenes[scene_number - 1]
step = scene.steps[step_number - 1]
invalid = False


def text_field(label: str, name: str, current: str | None, long: bool = False, **options) -> None:
    """A field that puts its text into the loaded project as soon as it changes."""
    global invalid
    key = f"edit-{edit['version']}-{scene_number}-{step_number}-{name}"
    st.session_state.setdefault(key, current or "")
    value = (st.text_area if long else st.text_input)(label, key=key, **options)
    if value.strip() == (current or ""):
        return
    try:
        project.set_text(scene_number, step_number, name, value)
        edit["dirty"] = True
    except ValueError as e:
        show_error(str(e))
        invalid = True


def effect_fields() -> None:
    """Effects and focus area. They are set together, because an effect needs an area."""
    global invalid
    key = f"edit-{edit['version']}-{scene_number}-{step_number}"
    st.session_state.setdefault(f"{key}-effects", list(step.effects))
    st.session_state.setdefault(f"{key}-focus", focus_text(step.focus))
    effects = st.multiselect("Effects", ss2vid.EFFECTS, key=f"{key}-effects", placeholder="None")
    text = st.text_input("Focus area", key=f"{key}-focus", placeholder="x, y, width, height",
                         help="The part of the screenshot that effects apply to, in pixels. Run "
                              "`ss2vid mark screenshot.png` to drag a box and copy its numbers, then paste them here.")
    try:
        focus = step.focus if text == focus_text(step.focus) else parse_focus(text)
        if set(effects) != set(step.effects) or focus != step.focus:
            project.set_effects(scene_number, step_number, effects, focus)
            edit["dirty"] = True
    except ValueError as e:
        show_error(str(e))
        invalid = True

with st.container(border=True):
    st.markdown(f"#### Scene {scene_number}, step {step_number}: {scene_name(scene)}")
    fields, picture = st.columns([2, 3], divider=True, gap="large")
    with fields:
        if scene.title is not None:
            text_field("Title", "title", scene.title)
            text_field("Tagline", "tagline", scene.tagline)
        text_field("Narration", "say", step.say, long=True)
        text_field("Subtitle", "subtitle", step.subtitle.text, long=True,
                   placeholder=(step.say or "") if step.subtitle.visible else "Hidden. Type here to show a subtitle.",
                   help="Leave empty to show the narration.")
        if scene.image is not None:
            effect_fields()
        with st.container(horizontal=True):
            save_clicked = st.button("Save", key="save", type="primary", icon=SAVE_ICON,
                                     disabled=invalid or not edit["dirty"])
            st.button("Reload from file", key="reload", icon=REFRESH_ICON, on_click=forget_edits,
                      help="Drop unsaved changes and read the config file again.")
        if save_clicked:
            try:
                project.save()
            except (ss2vid.ConfigChangedError, OSError) as e:
                show_error(str(e))
            else:
                edit["dirty"], edit["files"] = False, fingerprint(entry.config, project)
                LOG.info(f"Saved {entry.config}")
                toast_success("Saved. Generate the video again to use your changes.")
                st.rerun()
        elif edit["dirty"]:
            st.caption("You have unsaved changes.")

    with picture:
        with st.skeleton(height=300):
            try:
                still = small(ss2vid.preview(project, scene_number, step_number, outline=True))
            except ss2vid.ConfigError as e:
                show_issues(e.issues)
            else:
                st.image(still, width="stretch", alt=f"Preview of {steps[scene_number, step_number]}")
