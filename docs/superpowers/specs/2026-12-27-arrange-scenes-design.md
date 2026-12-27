# Arrange Scenes: design

**Status:** built. Items marked **(my call)** were not discussed.

## Why

A new project gets a title card and one scene per screenshot, in file name order. Changing that structure means editing the config file by hand. This lets the user shape the whole story in the app.

## Goals

- Add, remove and re-order scenes.
- Add, remove and re-order the steps inside a scene.
- Keep each page simple: one page to arrange, one to edit.

## Not included

- Dragging. Streamlit has no built-in support, so arrows come first.
- Moving a step to another scene. Its focus area belongs to its own screenshot.
- Duplicating scenes, undo, or deleting image files.
- Retaking the sample video's screenshots. Any that show the menu will lack the new page.

## Approaches

| | Trade-off |
|---|---|
| **Two pages: Arrange Scenes and Edit Scenes (chosen)** | Each page has one job and the list has room for thumbnails. The user changes page between arranging and editing. |
| Everything on Edit Scenes | No page changes, but the list crowds the fields and preview. |
| Arrange on the Project page | No new page, but that page shows the saved project, so unsaved changes would confuse it. |

Saving changes only the affected parts of the config file, as it does now. Rewriting the whole file would be simpler, but would lose the user's comments and layout.

## Arrange Scenes

The menu becomes Project, Arrange Scenes, Edit Scenes, Generate.

```
Arrange Scenes                             [Save] [Reload]
 1 [img] Title card  "ss2vid"           ↑ ↓  Edit  Remove
 2 [img] 03-project.png                 ↑ ↓  Edit  Remove
         Step 1  "Each screenshot…"     ↑ ↓  Edit  Remove
         Step 2  "The sidebar…"         ↑ ↓  Edit  Remove
         + Add step
 + Add scene
```

- **Rows:** every scene in order, with a thumbnail and its title or image name. Every step has its own border inside the scene, under a blue "Step 1" headline, or "Step" when it is the only one. Every screenshot scene has Add step; title cards don't.
- **Move:** one place up or down. The arrow is disabled at either end.
- **Edit:** opens that scene or step on Edit Scenes.
- **Add scene:** a dialog with these choices:
  - A title card, which needs a title, or a screenshot.
  - A screenshot is uploaded or picked from the images already in the project folder, leaving out the logo.
  - "Place after" sets the position, with the last scene as the default **(my call)**, so a new scene needn't be moved up a long list.
- **Add step:** adds an empty step at the end of the scene: full view, no narration, no effects.
- **Remove:** asks first, because there is no undo **(my call)**. It is disabled for the only scene. The only step in a scene has just Edit, because nothing else applies to it.

## Edit Scenes

The page keeps its dropdown, fields and preview. Two things change:

- Edit on the other page chooses what it opens.
- After a move, its selection follows the same scene and step. If that step was removed, it selects the first one.

## Unsaved changes

- Both pages share one set of unsaved changes. Save and Reload work the same on either.
- Both ask before switching away from a project with unsaved changes, as Edit Scenes does now.
- An uploaded screenshot is copied into the project folder at once, because the preview needs it. The config changes only on Save. After a Reload the image stays in the folder and can be picked again.
- An upload never replaces a file: a repeated name gets a number. An unusable image is refused and not kept.
- Messages elsewhere about unsaved changes cover both pages.

## The config file

- A comment inside a scene or step, or directly above it with no blank line between, moves or goes with it **(my call)**. Other comments stay where they are.
- Adding a step to a scene written in the short form, without `steps`, first turns its settings into step 1.
- If a file is written in a way that can't be changed safely, nothing changes and the message says to edit the file instead.
- Save still refuses to overwrite a file that something else changed.

## Notes for the builder

- The `ss2vid` library gets the add, remove and move operations for scenes and steps. The app only calls them. Each checks that the new text says exactly what was asked, as `set_text` does.
- Edit Scenes names its fields by scene and step number. After any structural change they must be renewed, or old text would be written into the wrong step.
- Cached stills depend only on files today. Thumbnails must also depend on unsaved content.
- Update the main design's page table and library interface, the READMEs, the home page and the smoke tests.

## Done when

- Every action above works in the app, and the saved file loads with the expected order.
- Tests cover each operation on block, `{ }` and short-form scenes, with comments, with Windows line endings, and at the first and last positions.
- Arranging, then editing, then saving changes the right step.
- Existing tests still pass.
