# Arrange Scenes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let the user add, remove and re-order scenes and steps in the demo app, on a new Arrange Scenes page.

**Architecture:** The `ss2vid` library gains six operations that change the config text in place, so comments and layout survive. The unsaved-changes handling moves out of the Edit Scenes page into a shared app module. The new page calls the operations through that module.

**Tech Stack:** Python 3.12, ruamel.yaml, Streamlit 1.68, pytest, Streamlit AppTest

**Spec:** [2026-12-27-arrange-scenes-design.md](../specs/2026-12-27-arrange-scenes-design.md)

## Global Constraints

- Work on the branch `arrange-scenes`. Don't touch `main`. Commits name only the user as author: no attribution lines.
- No new dependencies and no dragging.
- Scenes and steps count from 1 everywhere.
- All config changes go through the public `ss2vid` interface. The app never edits YAML.
- The config file is written only by Save. Uploaded images are the one exception.
- Icons come from `lib/icons.py`. Messages use the `show_*` helpers.
- Library tests, from the repository root: `.venv\Scripts\python.exe -m pytest tests -q`
- App tests, from `demo-app`: `..\.venv\Scripts\python.exe -m pytest tests -q`

## Review Focus

1. A scene's screenshot is missing from the folder: the page still opens, and that scene can be moved or removed (Task 4).
2. Scenes share settings through a YAML anchor: a change that would break them is refused with an explanation, and nothing changes (Task 1).
3. The file has no final newline, or ends in comments: moving or adding at the end still gives a valid file (Tasks 1 and 2).
4. A short-form scene has narration written over several lines (`say: |`): Add step keeps every line (Task 2).
5. A title or narration contains Markdown such as `*` or `[`: the list shows it exactly as typed (Task 4).

## Files

| File | Responsibility |
|---|---|
| `src/ss2vid/arrange.py` (new) | Text changes: move, remove and add list items |
| `src/ss2vid/config.py`, `models.py` | The six operations, their checks and public methods |
| `demo-app/lib/edits.py` (new) | The shared unsaved changes, Save and Reload |
| `demo-app/app_pages/video/arrange_scenes_page.py` (new) | The list and the Add scene dialog |
| `demo-app/lib/projects.py` | Project images, storing an upload, thumbnails |
| `tests/test_arrange.py`, `demo-app/tests/test_arrange_scenes.py` (new) | Tests |

---

### Task 1: Move and remove, in the library

**Files:**
- Create: `src/ss2vid/arrange.py`, `tests/test_arrange.py`
- Modify: `src/ss2vid/config.py`, `src/ss2vid/models.py`

**Interfaces:**
- Consumes: `_child`, `_end`, `_line_end` from `edit.py`
- Produces, on `Project`:
  - `move_scene(scene: int, to: int) -> None`
  - `move_step(scene: int, step: int, to: int) -> None`
  - `remove_scene(scene: int) -> None`
  - `remove_step(scene: int, step: int) -> None`
- Produces, in `arrange.py`: `move_item(text, scene, step, to) -> str` and `remove_item(text, scene, step) -> str`. `step=None` means the scene itself.
- Produces, in `config.py`: `_edit_source(source, what: str, apply: Callable[[Project], None], edit) -> str`

**How the text is changed.** Split the list into items and the gaps between them. Gaps never move.

- A block item starts at the line holding its dash (search upwards from the item's start for `-` in the list's own column). It extends up over comment lines directly above, stopping at a blank line. It ends at the end of the line where its last value ends, without the line break.
- An item in a `[ ]` list is just its own text, and the gaps hold the commas.
- **Move:** put the items' texts in the new order into the same places.
- **Remove:** delete the item and the gap after it, or the gap before it when it is last. A comment in that gap stays: in a block list, delete only line breaks and blank lines. In a `[ ]` list, raise ValueError if the deleted gap has a `#`.
- Raise ValueError if items overlap or are out of order, which happens when a YAML alias is used.

- [ ] **Step 1: Write the failing tests** in `tests/test_arrange.py`

```python
CONFIG = """\
# my notes
scenes:
  # opening
  - title: Hello

  # detached

  # the page
  - image: a.png
    steps:
      # first
      - say: One   # note 1
        focus: [10, 20, 300, 200]
      - { say: Two }

  - image: b.png   # note b
    say: Last
# the end
"""

MOVED = """\
# my notes
scenes:
  # the page
  - image: a.png
    steps:
      # first
      - say: One   # note 1
        focus: [10, 20, 300, 200]
      - { say: Two }

  # detached

  # opening
  - title: Hello

  - image: b.png   # note b
    say: Last
# the end
"""

LAYOUTS = {
    "block": CONFIG,
    "windows": CONFIG.replace("\n", "\r\n"),
    "no final newline": CONFIG.removesuffix("\n# the end\n"),
    "dashes not indented": "scenes:\n- title: Hello\n- image: a.png\n  steps:\n  - say: One\n  - say: Two\n- image: b.png\n",
    "braces": "scenes:\n  - { title: Hello }\n  - { image: a.png, steps: [{ say: One }, { say: Two }] }\n  - { image: b.png }\n",
    "one line": "scenes: [{ title: Hello }, { image: a.png, steps: [{ say: One }, { say: Two }] }, { image: b.png }]\n",
}
```

The fixture `write(text)` writes bytes (so `\r\n` survives) beside 1280x720 images `a.png`, `b.png` and `c.png`, and returns the path.

```python
def test_moving_a_scene_takes_its_comments(write):
    path = write(CONFIG)
    project = load(path)
    project.move_scene(2, 1)
    project.save()
    assert path.read_text(encoding="utf-8") == MOVED

@pytest.mark.parametrize("text", LAYOUTS.values(), ids=LAYOUTS)
@pytest.mark.parametrize("change", [
    lambda p: p.move_scene(1, 3), lambda p: p.move_scene(3, 1), lambda p: p.move_step(2, 1, 2),
    lambda p: p.remove_scene(1), lambda p: p.remove_scene(2), lambda p: p.remove_scene(3),
    lambda p: p.remove_step(2, 1), lambda p: p.remove_step(2, 2),
])
def test_saved_file_matches_the_project(write, text, change):
    path = write(text)
    project = load(path)
    change(project)
    assert project != load(path)
    project.save()
    assert load(path) == project
    data = path.read_bytes()
    assert data.count(b"\n") == data.count(b"\r\n") or b"\r\n" not in data

def test_moving_there_and_back_restores_the_file(write)       # move_scene(1, 3), move_scene(3, 1): the bytes are the same

def test_removing_keeps_other_comments(write)
    # remove_scene(2): "# the page", "# first", "# note 1" are gone;
    # "# my notes", "# opening", "# detached", "# note b", "# the end" remain

@pytest.mark.parametrize("change, message", [
    (lambda p: p.move_scene(9, 1), "no scene 9"), (lambda p: p.move_scene(1, 0), "no scene 0"),
    (lambda p: p.move_step(2, 1, 3), "no step 3"), (lambda p: p.remove_step(3, 1), "at least one step"),
])
def test_impossible_changes_change_nothing(write, change, message)  # ValueError; project == load(path)

def test_the_only_scene_stays(write)           # ValueError "at least one scene"

def test_shared_settings_are_left_to_the_user(write)
    # "- { image: a.png, focus: &f [1, 2, 300, 400] }" then "- { image: b.png, focus: *f }":
    # move_scene(1, 2) and remove_scene(1) raise ValueError "in the file"; project == load(path)

def test_text_edit_after_a_move_reaches_the_moved_step(write)
    # move_scene(2, 1), then set_text(1, 1, "say", "New"), save: scenes[0].steps[0].say == "New"

def test_works_without_a_file()                # Project([Scene(title="A"), Scene(title="B")]).move_scene(2, 1)
```

- [ ] **Step 2: Run them.** `.venv\Scripts\python.exe -m pytest tests/test_arrange.py -q`. Expected: FAIL, `Project` has no `move_scene`.
- [ ] **Step 3: Change `_edit_source`** to pass `apply` the whole expected `Project`, and update `set_text` and `set_effects` to match. Run `tests/test_config.py` and `tests/test_set_effects.py`: all pass.
- [ ] **Step 4: Write `arrange.py` and the four operations.** Each `Project` method calls a `config.py` function, like `set_text` does. Messages: `There is no scene 9; the project has 3.`, `There is no step 3 in scene 2; it has 2.`, `A project needs at least one scene.`, `A scene needs at least one step. Remove the scene instead.` The limits are checked before "at least one". The same `apply` function changes the expected and the real project.
- [ ] **Step 5: Run all library tests.** Expected: PASS.
- [ ] **Step 6: Commit** `src/ss2vid` and `tests/test_arrange.py`: "move and remove scenes and steps in the library"

---

### Task 2: Add scenes and steps, in the library

**Files:**
- Modify: `src/ss2vid/arrange.py`, `src/ss2vid/config.py`, `src/ss2vid/models.py`, `tests/test_arrange.py`, `README.md`, `docs/superpowers/specs/2026-12-25-ss2vid-design.md`

**Interfaces:**
- Consumes: Task 1's item splitting and `_edit_source`; `_quoted` from `edit.py`; `_image_problem` from `checks.py`
- Produces, on `Project`:
  - `add_scene(*, title: str | None = None, image: str | Path | None = None, after: int | None = None) -> int`. `after=None` means last and `0` means first. A relative image path is relative to the config file. Returns the new scene's number.
  - `add_step(scene: int) -> int`. Adds an empty step at the end and returns its number.

**What is written**

- New scene in a block list, at the list's own indentation: `- title: "Name"` or `- image: "c.png"`, then `say: ""` on the next line. This matches new projects. In a `[ ]` list: `{ title: "Name", say: "" }`.
- New step: `- say: ""`, or `{ say: "" }` in a `[ ]` list.
- A new scene has a blank line before it if the existing scenes are separated by one. With only one scene, it gets the blank line.
- Image paths are written relative to the config file with forward slashes, or in full when on another drive.
- **Short form, block scene:** the `image` line stays, with its comment. Next comes `steps:` in the same column. Every other line of the scene follows, indented 4 more, with `- ` placed 2 before the first setting. A scene with only `image` gets `- say: ""` as step 1. Blank lines stay blank.
- **Short form, `{ }` scene:** `{ image: a.png, steps: [{ <the other settings> }, { say: "" }] }`. Raise ValueError if the scene contains a `#`.

- [ ] **Step 1: Write the failing tests**

```python
@pytest.mark.parametrize("text", LAYOUTS.values(), ids=LAYOUTS)
@pytest.mark.parametrize("change", [
    lambda p: p.add_scene(title='Say "hi": #1'), lambda p: p.add_scene(image="c.png", after=0),
    lambda p: p.add_scene(image="c.png", after=1), lambda p: p.add_step(2), lambda p: p.add_step(3),
])
def test_added_items_are_saved(write, text, change)
    # same body as test_saved_file_matches_the_project

def test_added_scene_goes_where_asked(write)
    # add_scene(title="New", after=1) returns 2, scenes[1].title == "New"; with no `after` it returns 4

def test_added_scene_text(write):
    path = write("scenes:\n  - title: A\n\n  - title: B\n# the end\n")
    project = load(path)
    project.add_scene(title="New")
    project.save()
    assert path.read_text(encoding="utf-8") == (
        'scenes:\n  - title: A\n\n  - title: B\n\n  - title: "New"\n    say: ""\n# the end\n')

def test_short_form_becomes_steps(write):
    path = write("scenes:\n  - image: a.png  # pic\n    say: |\n      Line one\n      line two\n"
                 "    # box\n    focus: [1, 2, 300, 400]  # here\n")
    project = load(path)
    assert project.add_step(1) == 2
    project.save()
    assert path.read_text(encoding="utf-8") == (
        "scenes:\n  - image: a.png  # pic\n    steps:\n      - say: |\n          Line one\n          line two\n"
        "        # box\n        focus: [1, 2, 300, 400]  # here\n" '      - say: ""\n')

@pytest.mark.parametrize("scene", ["- image: a.png", "- say: Hi\n    image: a.png", "- { image: a.png }",
                                   "- { say: Hi, image: a.png, duration: 9 }"])
def test_any_short_form_can_get_a_step(write, scene)   # add_step(1) returns 2, step 1 unchanged, reload == project

def test_new_items_can_be_edited(write)
    # add_scene(image="c.png"); add_step(4); set_text(4, 2, "say", "Hi");
    # set_effects(4, 2, ["zoom"], Box(1, 2, 300, 400)); save; reload == project

@pytest.mark.parametrize("options, message", [
    ({}, "either a title or an image"), ({"title": "A", "image": "a.png"}, "either a title or an image"),
    ({"title": "  "}, "needs a title"), ({"image": "missing.png"}, "missing.png was not found"),
    ({"title": "A", "after": 9}, "no scene 9"),
])
def test_unusable_scenes_are_refused(write, options, message)  # ValueError; project == load(path)

def test_unreadable_image_is_refused(write)    # bad.png holding b"no": "not a readable image"

def test_title_card_gets_no_steps(write)       # add_step(1): ValueError "title card"
```

- [ ] **Step 2: Run them.** Expected: FAIL, `Project` has no `add_scene`.
- [ ] **Step 3: Implement both operations.** Titles are stripped. Without a source file, the image path is kept as given.
- [ ] **Step 4: Run all library tests.** Expected: PASS.
- [ ] **Step 5: Document them.** In `README.md`, add `project.add_scene(image="new.png", after=2)`, `project.move_scene(3, 1)` and `project.remove_step(2, 1)` to the Python example, and make the `save()` note cover every editing method. Do the same in the `save` docstring and section 10 of the main design.
- [ ] **Step 6: Commit** the files above: "add scenes and steps in the library"

---

### Task 3: Share unsaved changes between pages

**Files:**
- Create: `demo-app/lib/edits.py`
- Modify: `demo-app/app_pages/video/edit_scenes_page.py`, `demo-app/lib/projects.py`, `demo-app/app_pages/video/project_page.py`, `demo-app/app_pages/video/generate_page.py`
- Test: `demo-app/tests/test_edit_scenes.py`

**Interfaces:**
- Produces, in `lib/edits.py`:
  - `open_edit() -> dict`: the current project's unsaved changes, with the keys the page uses today (`name`, `config`, `project`, `files`, `dirty`, `version`). Shows the unsaved-changes prompt or loading problems and stops the page when there is nothing to edit.
  - `forget_edits() -> None`
  - `structure_changed(edit: dict, select: tuple[int, int] | None) -> None`: marks it dirty, gives it a new `version`, and sets `st.session_state["edit_step"]` to `select`, or drops it for `None`.
  - `save_and_reload(edit: dict, invalid: bool = False) -> None`: the two buttons (keys `save` and `reload`), saving, its messages and the "You have unsaved changes." caption.
  - `has_unsaved_edits(config: Path) -> bool`: moved from `lib/projects.py`.

This moves code without changing behaviour, except the wording below.

- [ ] **Step 1: Write the failing test.** `test_unsaved_warning_covers_both_pages`: after an unsaved title change, the Project and Generate pages both show a warning containing `You have unsaved changes to the scenes.`
- [ ] **Step 2: Run it.** Expected: FAIL on the wording.
- [ ] **Step 3: Move the code** and update the imports. The warnings become `You have unsaved changes to the scenes. This is the saved file, without them.` and `You have unsaved changes to the scenes. The video uses the saved version.`
- [ ] **Step 4: Run all app tests.** Expected: PASS, with no other test changed.
- [ ] **Step 5: Commit** `demo-app`: "share unsaved scene changes between pages"

---

### Task 4: The Arrange Scenes page: list, move, remove, edit, add step

**Files:**
- Create: `demo-app/app_pages/video/arrange_scenes_page.py`, `demo-app/tests/test_arrange_scenes.py`
- Modify: `demo-app/app_pages/menu.py`, `demo-app/lib/icons.py`, `demo-app/lib/projects.py`, `demo-app/tests/test_smoke.py`, `demo-app/tests/video_helpers.py`

**Interfaces:**
- Consumes: Task 1 and 2 methods; everything in `lib/edits.py`; `confirm_dialog` from `lib/st_lib.py`
- Produces:
  - `thumbnail(project: ss2vid.Project, scene: int) -> Image | None` in `lib/projects.py`: step 1's preview, at most 320 px wide, or None when the scene has an error.
  - `change(action: Callable[[], object], select: Callable[[tuple[int, int] | None], tuple[int, int] | None]) -> None` on the page: runs a library operation, then `structure_changed` with the new selection. `select` is given the old one. A ValueError is kept in `st.session_state["arrange_error"]` and shown once at the top of the page.
  - Icons `ARRANGE_ICON` (`:material/swap_vert:`), `UP_ICON` (`:material/arrow_upward:`), `DOWN_ICON` (`:material/arrow_downward:`)
  - `ARRANGE_PAGE` in `video_helpers.py`
  - Button keys: `up-2`, `down-2`, `edit-2`, `remove-2` for a scene, `up-2-1` and so on for a step, `add_step-2`

**Rules**

- Menu order: Project, Arrange Scenes, Edit Scenes, Generate. Caption: `Add, remove and re-order scenes and steps. Nothing is written until you save.`
- `save_and_reload` goes at the top of the page.
- A scene row shows its number, thumbnail, `scene_name`, and its title or first narration. Step rows appear only when a scene has more than one step. Titles and narration use `st.text`, not Markdown. A scene without a thumbnail shows the caption `No picture, because this scene has an error.`
- Move and add step run as `on_click` callbacks. The arrows have tooltips `Move up` and `Move down`.
- Edit sets `edit_step` and switches to Edit Scenes. A scene row opens its step 1.
- Remove opens `confirm_dialog`. Messages: `Remove scene 2 (a.png) and its 2 steps? You can't undo this, but Reload from file brings back the saved version.` and `Remove step 1 of scene 2? ...` with the same ending. The image file is not touched.
- The selection follows its scene and step through a move. After a removal, later ones shift down by one, and a removed one becomes `None`. Adding a step leaves it alone.
- The thumbnail cache must not depend on the scene's number, so that moving is instant. Its key is `repr` of the scene, `repr` of the project's size, logo and style, and the modified times of the scene's image, the logo and the font.

- [ ] **Step 1: Write the failing tests** in `test_arrange_scenes.py`, using `CONFIG` from `video_helpers.py` (scene 1 is the title card "Hello"; scene 2 is `a.png` with "First line" and "Second line"). Add the page to `PAGES` in `test_smoke.py`.

```python
def click(at, key): return at.button(key=key).click().run()

def test_moves_are_saved_only_on_save(projects):
    config = projects()
    saved = config.read_bytes()
    at = click(open_page(ARRANGE_PAGE), "down-1")
    assert not at.exception and config.read_bytes() == saved
    click(at, "save")
    scenes = ss2vid.load(config).scenes
    assert scenes[0].image and scenes[1].title == "Hello" and "# my notes" in config.read_text(encoding="utf-8")

def test_arrows_stop_at_the_ends(projects)
    # up-1, down-2, up-2-1, down-2-2 are disabled; down-1, up-2, down-2-1, up-2-2 are not

def test_steps_move_and_are_added(projects)
    # down-2-1 then add_step-2, save: says are ["Second line", "First line", None]
    # there is no add_step-1 button

def test_remove_asks_first(projects)
    # remove-2-1 opens the dialog and nothing changes; "No" keeps both steps;
    # again, then "Yes": only "Second line" is left, and remove-2-2 is gone

def test_only_scene_cant_be_removed(projects)   # one title card: remove-1 is disabled

def test_edit_opens_the_chosen_step(projects)
    # edit-2-2: the subheader is Edit Scenes and Narration is "Second line"

def test_editing_after_a_move_changes_the_right_step(projects)
    # Edit Scenes: choose (2, 1), type "Typed". Arrange: down-2-1.
    # Edit Scenes: selection is (2, 2), Narration is "Typed". Type "Again", save.
    # Saved says are ["Second line", "Again"]

def test_selection_after_its_step_is_removed(projects)   # choose (2, 2), remove it: Edit Scenes shows scene 1

def test_scene_with_a_missing_image_can_be_removed(projects)
    # delete a.png: no exception, the "No picture" caption shows, remove-2 then "Yes" leaves one scene

def test_text_is_shown_as_typed(projects)       # title "*Hi* [x](y)" is in at.text exactly

def test_refused_change_is_explained(projects)  # the anchor config from Task 1: down-1 shows an error with "in the file"

def test_unsaved_changes_ask_before_switching_project(projects)  # as in test_edit_scenes.py, for this page
```

- [ ] **Step 2: Run them.** Expected: FAIL, the page file doesn't exist.
- [ ] **Step 3: Build the page,** the helpers and the menu entry.
- [ ] **Step 4: Run all app tests.** Expected: PASS.
- [ ] **Step 5: Commit** `demo-app`: "add the Arrange Scenes page"

---

### Task 5: Add scene, documentation and a look at the real app

**Files:**
- Modify: `demo-app/app_pages/video/arrange_scenes_page.py`, `demo-app/lib/projects.py`, `demo-app/tests/test_arrange_scenes.py`, `demo-app/README.md`, `demo-app/static/home.html`, `docs/superpowers/specs/2026-12-25-ss2vid-design.md`

**Interfaces:**
- Consumes: `add_scene` from Task 2; `change` from Task 4
- Produces, in `lib/projects.py`:
  - `project_images(config: Path, project: ss2vid.Project) -> list[str]`: names of the png, jpg, jpeg and webp files directly in the project folder, without the logo, in natural order.
  - `store_image(config: Path, name: str, data: bytes) -> Path`: copies an upload into the project folder and returns its path. It uses `_unused`, so a repeated name becomes `a-2.png`.

**The dialog**, opened by the button `add_scene`:

- `Kind` (key `scene_kind`): Screenshot, the default, or Title card.
- **Screenshot:** an uploader (key `scene_upload`) and a list `Or use one from the project folder` (key `scene_image`, nothing chosen at first). An upload wins if both are given.
- **Title card:** `Title` (key `scene_title`).
- `Place after` (key `scene_after`): `Start of the video`, then every scene as `Scene 2: a.png`. The last scene is the default.
- `Add scene` (key `confirm_add_scene`). Problems show in the dialog, which stays open. With no image given: `Add or choose a screenshot.` If `add_scene` refuses an uploaded image, the copy is deleted.
- Scenes at or after the new one shift up by one in the Edit Scenes selection.

- [ ] **Step 1: Write the failing tests**

```python
def test_add_title_card(projects)              # after scene 1: saved scene 2 has title "New"; scene 3 is a.png

def test_place_after_defaults_to_the_last_scene(projects)

def test_upload_is_copied_at_once_and_config_waits_for_save(projects)
    # upload a PNG named a.png: a-2.png exists, the original a.png bytes and the config are unchanged;
    # after save the last scene's image is a-2.png

def test_unusable_upload_is_refused_and_not_kept(projects)
    # b"no" as bad.png: error in the dialog, no bad.png in the folder, still 2 scenes

def test_image_stays_after_reload_and_can_be_picked(projects)
    # upload b.png, reload: 2 scenes; scene_image offers "b.png"; picking it adds the scene

def test_logo_is_not_offered(projects)

def test_blank_title_and_missing_image_are_explained(projects)
```

- [ ] **Step 2: Run them.** Expected: FAIL, no `add_scene` button.
- [ ] **Step 3: Build the dialog and the two helpers.**
- [ ] **Step 4: Run both test suites.** Expected: PASS.
- [ ] **Step 5: Update the documentation.** In the demo app's README, cover the new page in the text and layout list. On the home page, add `Arrange Scenes: Add, remove and re-order scenes and steps.` as step 2 and renumber. In the main design, add the page to the table in section 13 and to the sentence about the current project.
- [ ] **Step 6: Look at the real app.** Copy `examples/demo-video` to a temporary projects folder, set `SS2VID_PROJECTS` to its parent and run the app. Check in the browser: the list at 1920 and 1280 px wide, a move, Add scene with an upload, Edit, Save, and the four home page steps. Moving a scene should feel immediate once thumbnails are drawn. Confirm `git status` shows no change under `examples/`.
- [ ] **Step 7: Commit** the files above: "add scenes from the Arrange Scenes page"
