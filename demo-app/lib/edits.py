"""The unsaved changes to a project's scenes, shared by the Arrange Scenes and Edit Scenes pages.

st.session_state["edit"] holds one project's changes until they are saved, reloaded or discarded:
  name, config, project, files (fingerprint when loaded), dirty, version (makes new fields after a reload or a move)
st.session_state["edit_step"] is the (scene, step) chosen on the Edit Scenes page.
"""
import logging
from pathlib import Path

import ss2vid
import streamlit as st

from lib.icons import CANCEL_ICON, EDIT_SCENES_ICON, REFRESH_ICON, SAVE_ICON
from lib.projects import current_project, fingerprint, load_or_explain, select_project
from lib.st_lib import show_error, show_warning, toast_success

LOG = logging.getLogger(__name__)


def open_edit() -> dict:
    """The current project with its unsaved changes. Stops the page, saying why, when there is nothing to edit."""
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
        edit = st.session_state["edit"] = {"name": entry.name, "config": entry.config, "project": loaded,
                                           "dirty": False, "files": fingerprint(entry.config, loaded),
                                           "version": _next_version()}
    return edit


def forget_edits() -> None:
    st.session_state.pop("edit", None)


def structure_changed(edit: dict, select: tuple[int, int] | None) -> None:
    """Call after adding, moving or removing. ``select`` is where the chosen scene and step are now, or None."""
    edit["dirty"] = True
    edit["version"] = _next_version()  # fields are named by position, so old text must not reach another step
    if select is None:
        st.session_state.pop("edit_step", None)
    else:
        st.session_state["edit_step"] = select


def save_and_reload(edit: dict, invalid: bool = False) -> None:
    """The Save and Reload buttons. ``invalid`` turns Save off."""
    with st.container(horizontal=True):
        save_clicked = st.button("Save", key="save", type="primary", icon=SAVE_ICON,
                                 disabled=invalid or not edit["dirty"])
        st.button("Reload from file", key="reload", icon=REFRESH_ICON, on_click=forget_edits,
                  help="Drop unsaved changes and read the config file again.")
    if save_clicked:
        try:
            edit["project"].save()
        except (ss2vid.ConfigChangedError, OSError) as e:
            show_error(str(e))
        else:
            edit["dirty"], edit["files"] = False, fingerprint(edit["config"], edit["project"])
            LOG.info(f"Saved {edit['config']}")
            toast_success("Saved. Generate the video again to use your changes.")
            st.rerun()
    elif edit["dirty"]:
        st.caption("You have unsaved changes.")


def has_unsaved_edits(config: Path) -> bool:
    """Whether there are changes to this project that aren't in its file yet."""
    edit = st.session_state.get("edit")
    return bool(edit and edit["dirty"] and edit["config"] == config)


def _next_version() -> int:
    version = st.session_state["edit_version"] = st.session_state.get("edit_version", 0) + 1
    return version
