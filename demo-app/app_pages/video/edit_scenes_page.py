import ss2vid
import streamlit as st

from lib.edits import open_edit, save_and_reload
from lib.icons import EDIT_SCENES_ICON
from lib.projects import focus_text, parse_focus, scene_name, show_issues, small
from lib.st_lib import page_header, show_error

page_header("Edit Scenes", EDIT_SCENES_ICON, "Change titles, narration, subtitles and effects. Nothing is written until you save.")

edit = open_edit()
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
        save_and_reload(edit, invalid)

    with picture:
        with st.skeleton(height=300):
            try:
                still = small(ss2vid.preview(project, scene_number, step_number, outline=True))
            except ss2vid.ConfigError as e:
                show_issues(e.issues)
            else:
                st.image(still, width="stretch", alt=f"Preview of {steps[scene_number, step_number]}")
