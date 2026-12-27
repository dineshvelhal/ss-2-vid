import logging
import re
from collections.abc import Callable

import streamlit as st

from lib.edits import open_edit, save_and_reload, structure_changed
from lib.icons import ADD_ICON, ARRANGE_ICON, DELETE_ICON, DOWN_ICON, EDIT_ICON, UP_ICON
from lib.projects import IMAGE_TYPES, project_images, scene_name, show_issues, store_image, thumbnail
from lib.st_lib import confirm_dialog, page_header, show_error

LOG = logging.getLogger("arrange_scenes_page")
EDIT_PAGE = "app_pages/video/edit_scenes_page.py"
Selection = tuple[int, int] | None  # the scene and step chosen on the Edit Scenes page

page_header("Arrange Scenes", ARRANGE_ICON,
            "Add, remove and re-order scenes and steps. Nothing is written until you save.")

edit = open_edit()
project = edit["project"]


# ---------------------------------------------------------------- changes

def change(action: Callable[[], object], select: Callable[[Selection], Selection]) -> None:
    """Change the project, and keep the Edit Scenes page on the same scene and step. ``select`` finds its new place."""
    try:
        action()
    except ValueError as e:
        st.session_state["arrange_error"] = str(e)
    else:
        keep_selection(select)


def keep_selection(select: Callable[[Selection], Selection]) -> None:
    chosen = st.session_state.get("edit_step")
    structure_changed(edit, chosen and select(chosen))


def after_move(number: int, start: int, to: int) -> int:
    """Where item ``number`` is after the item at ``start`` moved to ``to``."""
    if number == start:
        return to
    return number - (start < number <= to) + (to <= number < start)


def move_scene(scene: int, to: int) -> None:
    change(lambda: project.move_scene(scene, to), lambda chosen: (after_move(chosen[0], scene, to), chosen[1]))


def move_step(scene: int, step: int, to: int) -> None:
    change(lambda: project.move_step(scene, step, to),
           lambda chosen: (scene, after_move(chosen[1], step, to)) if chosen[0] == scene else chosen)


def add_step(scene: int) -> None:
    change(lambda: project.add_step(scene), lambda chosen: chosen)


def remove_scene(scene: int) -> None:
    change(lambda: project.remove_scene(scene),
           lambda chosen: None if chosen[0] == scene else (chosen[0] - (chosen[0] > scene), chosen[1]))


def remove_step(scene: int, step: int) -> None:
    def select(chosen: Selection) -> Selection:
        if chosen[0] != scene:
            return chosen
        return None if chosen[1] == step else (scene, chosen[1] - (chosen[1] > step))
    change(lambda: project.remove_step(scene, step), select)


@st.dialog("Add scene", icon=ADD_ICON)
def add_scene_dialog() -> None:
    kind = st.segmented_control("Kind", ["Screenshot", "Title card"], key="scene_kind", default="Screenshot", required=True)
    title = upload = name = None
    if kind == "Title card":
        title = st.text_input("Title", key="scene_title")
    else:
        upload = st.file_uploader("Screenshot", type=IMAGE_TYPES, key="scene_upload",
                                  help="It is copied into the project folder. 3840 x 2160 images stay sharp when zoomed.")
        name = st.selectbox("Or use one from the project folder", project_images(edit["config"], project), index=None,
                            key="scene_image", placeholder="None", disabled=upload is not None)
    places = ["Start of the video", *(f"Scene {i}: {scene_name(scene)}" for i, scene in enumerate(project.scenes, start=1))]
    after = st.selectbox("Place after", range(len(places)), index=len(places) - 1, format_func=places.__getitem__,
                         key="scene_after")
    if not st.button("Add scene", key="confirm_add_scene", type="primary", icon=ADD_ICON):
        return

    if title is None and not upload and not name:
        show_error("Add or choose a screenshot.")
        return
    stored = None
    try:
        if upload:
            stored = store_image(edit["config"], upload.name, upload.getvalue())
        project.add_scene(title=title, image=stored or name, after=after)
    except (ValueError, OSError) as e:
        if stored:
            stored.unlink(missing_ok=True)
        show_error(str(e))
        return
    keep_selection(lambda chosen: (chosen[0] + (chosen[0] > after), chosen[1]))
    st.rerun()


# ---------------------------------------------------------------- the list

def row_buttons(number: int, count: int, key: str, opens: tuple[int, int], move: Callable[[int, int], None],
                question: str, remove: Callable[[], None]) -> None:
    """Move, Edit and Remove for a scene or a step. The only step of a scene just has Edit."""
    only_step = count == 1 and "-" in key
    with st.container(horizontal=True, horizontal_alignment="right"):
        if not only_step:
            st.button("", key=f"up-{key}", icon=UP_ICON, help="Move up", disabled=number == 1,
                      on_click=move, args=(number, number - 1))
            st.button("", key=f"down-{key}", icon=DOWN_ICON, help="Move down", disabled=number == count,
                      on_click=move, args=(number, number + 1))
        if st.button("Edit", key=f"edit-{key}", icon=EDIT_ICON):
            st.session_state["edit_step"] = opens
            st.switch_page(EDIT_PAGE)
        if not only_step and st.button("Remove", key=f"remove-{key}", icon=DELETE_ICON, disabled=count == 1):
            confirm_dialog("Remove", f"{question} You can't undo this, but Reload from file brings back the saved version.",
                           remove)


def plain(text: str) -> str:
    """Text that Markdown shows exactly as it is."""
    return re.sub(r"([!-/:-@\[-`{-~])", r"\\\1", text)


save_and_reload(edit)
if error := st.session_state.pop("arrange_error", None):
    show_error(error)
problems, settings_issues = st.container(), []

for i, scene in enumerate(project.scenes, start=1):
    steps = len(scene.steps)
    with st.container(border=True):
        picture, details, buttons = st.columns([2, 6, 5], vertical_alignment="center")
        with picture, st.skeleton(height=90):
            still = thumbnail(project, i)
            if not isinstance(still, list):
                st.image(still, width="stretch", alt=f"Scene {i}: {scene.title or scene_name(scene)}")
            elif settings_issues := [issue for issue in still if issue.scene is None]:
                st.caption("No picture, because the project's settings have an error.")
            else:
                st.caption("No picture, because this scene has an error.")
        with details:
            st.markdown(f"**Scene {i}: {plain(scene_name(scene))}**")
            if scene.title is not None:
                st.text(scene.title)
        with buttons:
            its_steps = f" and its {steps} steps" if steps > 1 else ""
            row_buttons(i, len(project.scenes), f"{i}", (i, 1), move_scene,
                        f"Remove scene {i} ({plain(scene_name(scene))}){its_steps}?", lambda i=i: remove_scene(i))

        for j, step in enumerate(scene.steps, start=1):
            with st.container(border=True):
                details, buttons = st.columns([8, 5], vertical_alignment="center")
                with details:
                    st.badge(f"Step {j}" if steps > 1 else "Step", color="blue")
                    st.text(step.say or "No narration")
                with buttons:
                    row_buttons(j, steps, f"{i}-{j}", (i, j), lambda step, to, i=i: move_step(i, step, to),
                                f"Remove step {j} of scene {i}?", lambda i=i, j=j: remove_step(i, j))
        if scene.image is not None:
            st.button("Add step", key=f"add_step-{i}", icon=ADD_ICON, type="tertiary", on_click=add_step, args=(i,))

with problems:
    show_issues(settings_issues)
if st.button("Add scene", key="add_scene", icon=ADD_ICON):
    add_scene_dialog()
