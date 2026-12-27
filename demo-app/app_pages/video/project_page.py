import logging

import streamlit as st

from lib.edits import has_unsaved_edits
from lib.icons import PROJECT_ICON
from lib.projects import (cached_issues, cached_still, fingerprint, load_or_explain,
                          project_switcher, scene_name, show_config, show_issues)
from lib.st_lib import page_header, show_warning

LOG = logging.getLogger("project_page")

page_header("Project", PROJECT_ICON, "Choose the project to work on, and see every scene in order. Focus areas are outlined.")

entry = project_switcher()
if entry is None:
    st.stop()

project = load_or_explain(entry.config)
if project:
    files = fingerprint(entry.config, project)
    issues = cached_issues(files, project)
    show_issues(issues)

scenes_tab, config_tab = st.tabs(["Scenes", "Config file"])

with config_tab:
    if has_unsaved_edits(entry.config):
        show_warning("You have unsaved changes to the scenes. This is the saved file, without them.")
    show_config(entry.config)

with scenes_tab:
    if project is None:
        st.caption("The scenes appear here once the config file is fixed.")
        st.stop()

    broken = {issue.scene for issue in issues if issue.level == "error"}
    voice, style = project.voice, project.style
    with st.container(border=True):
        st.markdown(
            f"**Video** {project.size[0]} × {project.size[1]}, {project.fps} fps  \n"
            f"**Voice** {voice.engine.title()}, {voice.name or 'default voice'}, speed {voice.speed:g}  \n"
            f"**Logo** {f'{project.logo.image.name}, {project.logo.corner}' if project.logo else 'none'}  \n"
            f"**Colours** accent `{style.accent}`, background `{style.background}`, text `{style.text}`")

    for number, scene in enumerate(project.scenes, start=1):
        with st.expander(f"Scene {number}: {scene_name(scene)}"):
            for n, step in enumerate(scene.steps, start=1):
                picture, details = st.columns([3, 2], divider=True, gap="large")
                with picture:
                    if None in broken or number in broken:
                        st.caption("No still, because this project or scene has an error.")
                    else:
                        with st.skeleton(height=300):
                            st.image(cached_still(files, project, number, n), width="stretch",
                                     alt=f"Scene {number}, step {n}: {step.say or scene.title or 'no narration'}")
                with details:
                    if len(scene.steps) > 1:
                        st.markdown(f"**Step {n}**")
                    if scene.title is not None:
                        st.text(scene.title)
                        if scene.tagline:
                            st.text(scene.tagline)
                    st.caption("Narration")
                    st.text(step.say or "None")
                    if not step.subtitle.visible:
                        st.caption("Subtitle hidden")
                    elif step.subtitle.text:
                        st.caption("Subtitle")
                        st.text(step.subtitle.text)
                    if step.effects:
                        st.caption(f"Effect: {', '.join(step.effects)}")
                    if step.focus:
                        box = step.focus
                        st.caption(f"Focus: {box.w:g} × {box.h:g} px at {box.x:g}, {box.y:g}")
