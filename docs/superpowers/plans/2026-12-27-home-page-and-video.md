# New Home Page and Sample Video Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A polished home page, a filming script that retakes every screenshot of the sample with one command, and a new sample video.

**Architecture:** The home page uses Streamlit's own page links inside containers with keys, styled by one CSS file. The filming script
drives the real app in an installed browser, using a temporary projects folder, and measures the focus areas on the page. It copies
the pictures and focus areas into the sample only after every picture is taken.

**Tech Stack:** Python 3.12, Streamlit 1.68, ss2vid (this repository), Playwright for Python with the installed Edge or Chrome.

**Spec:** `docs/superpowers/specs/2026-12-27-home-page-and-video-design.md`

## Global Constraints

- Work on branch `home-page-and-video`. Never push. Commits name only the user as author, with no attribution lines.
- Use `.venv\Scripts\python.exe` from the repository root. The system Python has no ss2vid.
- Library tests: `.venv\Scripts\python.exe -m pytest tests -q` (356 pass today). App tests, from `demo-app`:
  `..\.venv\Scripts\python.exe -m pytest tests -q` (104 pass today).
- Before changing Streamlit code, read `references/layouts.md`, `accessibility.md` and `theme.md` in
  `.venv/Lib/site-packages/streamlit/.agents/skills/developing-with-streamlit/`.
- `.streamlit/config.toml` and the other pages don't change. CSS targets only `.st-key-*` classes and our own `home-*` classes.
- Pictures are exactly 3840 x 2160: a 1920 x 1080 window at 2x scaling, light mode. The video is 50 to 65 seconds long.
- No real names, email addresses or folder paths are visible. Filming never reads or writes the user's own projects.

## Changes to the approved narration

With the real voice, the approved words come to 65.9 seconds, over the limit. Two lines are shortened, which keeps the Add scene
picture. This version measured 64.5 seconds.

| Row | Approved | Now |
|---|---|---|
| 6 | Arrange your scenes to tell the story your way. | Put your scenes in the order you want. |
| 7 | And add a new scene whenever you need one. | And add new ones anytime. |

If the finished video is still over 65 seconds, row 7 goes, as the spec says.

## What a throwaway test showed

- `st.page_link` keeps unsaved changes when it opens a page. A `::after` on its link that covers the card makes the whole card
  clickable, but only if the card's direct children are `position: static`. Streamlit makes them `relative`.
- `st.page_link(page, icon="")` hides the page's own icon. `icon=None` doesn't.
- `light-dark(light, dark)` in CSS follows the app's theme, because Streamlit sets `color-scheme`.
- Start the app with `--server.fileWatcherType=none`, or a "File change" message can appear in a picture.
- Playwright works with the installed Edge (`channel="msedge"`), with no browser download.

## Files

| File | Purpose |
|---|---|
| `demo-app/app_pages/home/home_page.py` | The page: banner, four cards, bottom line |
| `demo-app/static/home.css` (new) | All styling of the home page |
| `demo-app/static/home_banner.html` (new) | The banner's text and drawing. Replaces `static/home.html`, which is deleted. |
| `demo-app/tests/test_home.py` (new) | Text, links and unsaved changes |
| `examples/demo-video/film/film.py` (new) | The filming command |
| `examples/demo-video/film/acme.html`, `requirements.txt`, `README.md` (new) | Acme Orders pages, Playwright, how to film |
| `tests/test_film.py` (new) | Tests for the parts of `film.py` that need no browser |
| `examples/demo-video/demo.yaml` and its pictures | The new sample |

## Review Focus

1. **Unsaved changes, then a click on a home card:** the changes are still there. Task 1, step 1.
2. **Keyboard or touch instead of a mouse:** every card can be reached and shows where it leads. Task 1, step 5.
3. **Filming fails halfway:** the sample's pictures and config are untouched, and the app that was started is stopped. Task 2, step 1
   and Task 3, step 4.
4. **`demo.yaml` was edited so that a scene's picture or step count no longer matches the filming:** it stops and says which scene.
   Task 2, step 1.
5. **Another app already uses the port, for example the user's own on 8000:** filming picks a free port and never closes the other app.
   Task 3, step 4.

---

### Task 1: The home page

**Files:** `home_page.py`, `static/home.css`, `static/home_banner.html`, `tests/test_home.py`; delete `static/home.html`; modify
`demo-app/CLAUDE.md`, `demo-app/README.md` and `demo-app/.claude/skills/remove-page/SKILL.md`, which name `home.html`.

**Produces:** container keys `home_hero`, `home_steps` and `home_step_1` to `home_step_4`, used by Task 3.

- [ ] **Step 1: Write the failing tests** in `demo-app/tests/test_home.py`, using `projects`, `open_page` and the page constants from
  `video_helpers.py`:

```python
HOME_PAGE = "app_pages/home/home_page.py"

def test_banner_and_bottom_line(projects):
    at = open_page(HOME_PAGE)
    page = "\n".join(h.value for h in at.html) + texts(at)
    for text in ("Screenshots in, demo video out", "Natural voice", "Smooth zooms", "Subtitles included", "Runs locally"):
        assert text in page

def test_links_open_every_page_in_order(projects):
    links = open_page(HOME_PAGE).page_link
    assert [link.value for link in links] == ["Start with a project", "Project", "Arrange Scenes", "Edit Scenes", "Generate"]

def test_home_keeps_unsaved_changes(projects):
    projects()
    at = open_page(ARRANGE_PAGE)
    at.button(key="add_step-2").click().run()
    at.switch_page(HOME_PAGE).run()
    at.switch_page(ARRANGE_PAGE).run()
    assert at.button(key="edit-2-3")
```

- [ ] **Step 2: Run them.** From `demo-app`: `..\.venv\Scripts\python.exe -m pytest tests/test_home.py -q`
  Expected: the first two fail (no "Runs locally", no page links). The third passes already; it guards against a regression.

- [ ] **Step 3: Write the page.** After `page_header`, load `Path("static/home.css")` with `st.html`. Import the pages from
  `app_pages.menu`.
  - `home_hero`: `st.html(Path("static/home_banner.html"))`, then `st.page_link(project_page, label="Start with a project")`.
  - `home_steps`: one container `home_step_{n}` per step, holding `st.markdown(page.icon)` in container `home_icon_{n}`, the number,
    `st.page_link(page, icon="")`, `st.caption(text)` and `Open →` (`aria-hidden`, class `home-open`).
  - Bottom line, container `home_features`: icon and text for "Natural voice" (`graphic_eq`), "Smooth zooms" (`zoom_in`), "Subtitles
    included" (`subtitles`) and "Runs locally" (`lock`). Add the icon constants to `lib/icons.py`.

  Exact copy. Banner: "Screenshots in, demo video out" and "Turn a folder of screenshots into a narrated product demo, with smooth zooms,
  highlights and subtitles." Cards: "Add or choose a project, and see every scene." / "Add, remove and re-order scenes and steps." /
  "Change words and effects, and see the result at once." / "Make the video with one click, then watch it."

- [ ] **Step 4: Write the CSS.**
  - Banner: `linear-gradient(120deg, #0F1B3D, #2348C7 65%, #7C3AED)`, white text, radius 14px, shadow `0 12px 28px rgba(35,72,199,.28)`.
    White button with `#1D3FB8` text. The drawing (stacked screenshots, arrow, video) is `aria-hidden`, at the right, and hidden when
    the banner is under 700px wide.
  - Cards: CSS grid, `repeat(auto-fit, minmax(210px, 1fr))`, equal heights. Background `light-dark(#FFFFFF, #141D3A)`, border
    `light-dark(#DCE5FA, #2C3A66)`, soft shadow. The whole card is the link, as described above.
  - Colours for icon and "Open →", light then dark, on a tile of the same colour at 14%: blue `#2458DB`/`#8FB0FF`, violet
    `#7C3AED`/`#C4A5FF`, pink `#BE2A74`/`#F9A8D4`, teal `#0F766E`/`#5EEAD4`.
  - On hover and `:focus-within`: up 6px, deeper shadow, border in the card's colour, icon `scale(1.12) rotate(-5deg)`, "Open →" fades
    in, all over 0.2s. A visible focus ring for the keyboard. With `(hover: none)`, "Open →" always shows.
  - With `prefers-reduced-motion: reduce`: no transitions and no movement. Colour and shadow still change.

- [ ] **Step 5: Look at it in the real app,** at 1920 x 1080, 1280 x 800 and 375 x 812, in light and dark mode. Expected: matches
  mockup A; nothing cut off or overlapping; text contrast at least 4.5 to 1; Tab reaches the button and all four cards in order, with a
  visible ring, and Enter opens the page; a click near a card's bottom right corner opens its page; after Add step, going Home and
  back through the card still shows the unsaved step.

- [ ] **Step 6: Run all app tests.** Expected: 107 pass. Update the `static/home.html` lines in the docs listed above.

- [ ] **Step 7: Commit:** `give the home page a banner, icons and clickable cards`

### Task 2: The parts of filming that need no browser

**Files:** Create `examples/demo-video/film/film.py`, `requirements.txt` (`playwright`) and `tests/test_film.py`.

**Produces**, for Task 3:

```python
Boxes = dict[str, list[ss2vid.Box]]           # picture name -> one focus area for each step, in picture pixels

class FilmError(Exception): ...               # its message is shown to the user; exit code 1

def picture_box(*rects: dict, pad: float = 0) -> ss2vid.Box
    # Page rects {"x", "y", "width", "height"} -> the box around them all, padded, cut to 1920 x 1080, times 2, whole numbers.

def update_sample(sample: Path, taken: Path, boxes: Boxes) -> None
    # Checks everything, then copies the pictures and saves the focus areas. Raises FilmError, changing nothing, if it doesn't fit.
```

- [ ] **Step 1: Write the failing tests.** Import `film` by adding its folder to `sys.path`; importing it must not need Playwright.
  The sample is a small one in `tmp_path`: a comment, a title card, `a.png` with one step and `b.png` with two.
  - `test_picture_box_joins_pads_and_cuts`: rects (100, 50, 200, 100) and (250, 100, 100, 100) with `pad=10` give `Box(180, 80, 540, 340)`;
    a rect past the right and bottom edges ends at 3840 and 2160.
  - `test_update_changes_only_pictures_and_focus`: the new `focus` values are in the config, the pictures' bytes are the new ones, and
    every other line, including the comment, narration and effects, is the same.
  - `test_update_refuses_and_changes_nothing`, for each of: a picture in the config that wasn't filmed; two boxes for a scene with
    one step; a filmed picture that isn't in the config; a taken picture that isn't 3840 x 2160. Expected: `FilmError` naming the
    picture, and every file in the sample has the same bytes as before.

- [ ] **Step 2: Run them.** `.venv\Scripts\python.exe -m pytest tests/test_film.py -q` Expected: FAIL, no module named `film`.

- [ ] **Step 3: Implement.** Set focus areas with `project.set_effects(scene, step, step.effects, box)` and `project.save()`, which
  keep comments. Import Playwright only inside the function that films.

- [ ] **Step 4: Run all library tests.** Expected: all pass.

- [ ] **Step 5: Commit:** `add the checks and focus areas for filming the sample`

### Task 3: Film the app

**Files:** Modify `film.py`; create `acme.html` and `film/README.md`.

**Consumes:** Task 1's container keys; Task 2's functions.

**Produces:** `python examples/demo-video/film/film.py` retakes the sample. `--keep FOLDER` saves the pictures and `boxes.json` in a
new folder instead, and leaves the sample alone.

- [ ] **Step 1: Draw Acme Orders** in one `acme.html` that shows `#dashboard`, `#orders` or `#report`, looking like the pictures inside
  today's `04-scene.png` and `06-effects.png`: dark green sidebar, 128 orders, $9,640 sales, 34 ready to ship, weekly bars. Orders is a
  table with order number, customer company, status and total. Report is best sellers this month. Everything is invented, with
  companies rather than people, and no outside fonts or files. Give "Sales today" the id `sales`, the orders table's filter `filter`, and its
  status column `status`.

- [ ] **Step 2: Write the app start and stop.** A temporary folder holds `projects/` and the uploads. Start Streamlit from `demo-app` with
  `sys.executable`, on a free port at 127.0.0.1, with `SS2VID_PROJECTS` set to the temporary folder and `--server.fileWatcherType=none`.
  Wait up to 60 seconds for `/_stcore/health`. Always stop that process, and delete the temporary folder, in `finally`. Try `msedge`, then
  `chrome`. If neither or no Playwright, raise `FilmError` saying what to install.

- [ ] **Step 3: Write the shots,** clicking by visible text, role or `.st-key-*`. Before each picture: fonts loaded, no spinner or skeleton,
  no toast, no error box and no exception, or `FilmError`. Move the mouse away except in the first shot.

| Picture | Before taking it | Focus areas |
|---|---|---|
| `01-home` | Point at card 2 until it has lifted | the four cards |
| `02-new-project` | Name "Acme Orders", upload `1-dashboard.png`, `2-orders.png`, `3-report.png` | the dialog |
| `03-project` | Create the project | the scene list; the sidebar's project box |
| `04-scene` | Open scene 2 | its picture |
| `05-arrange` | Add a step to scene 3, then on Edit Scenes fill in every narration except scene 2's, and save | every scene card that is fully visible; scene 3's card |
| `06-add-scene` | Add scene, Title card, "Try it today", after scene 4 | the dialog |
| `07-words` | Add it, give it narration, save, then type scene 2's narration | Narration and Subtitle |
| `08-effects` | Choose zoom and highlight, and the `sales` area | Effects and Focus area; the preview |
| `09-generate` | Save, then open Generate | the closed config section |
| `10-config` | Open the section | the config text |
| `11-progress` | Close it, choose Generate video, wait for "Drawing the pictures" at 40% or more | the progress bar |
| `12-ready` | Wait up to 10 minutes for "The video is ready" and the player's first frame | the downloads and the player |

  Narration typed into Acme Orders: title "Meet Acme Orders. Every order, in one place." with tagline "Every order in one place"; scene 2 "See
  today's orders and sales at a glance."; scene 3 "Follow each order from new to shipped." and "Filter them to find the one you need.",
  with highlight on `status` and `filter`; scene 4 "And see your best sellers every month."; scene 5 "Try it today."

  Scene 2 stays silent until picture 7, so that the story's "Type what the voice should say" is true.

- [ ] **Step 4: Check it for real.**
  1. `pip install -r examples/demo-video/film/requirements.txt` into `.venv`, then film twice, with `--keep` and two new folders. Expected: twelve
     pictures of 3840 x 2160 each time, and the same `boxes.json`.
  2. Make it fail after picture 5 with a temporary wrong button name, without `--keep`. Expected: a clear message, exit code 1, clean
     `git status` for `examples/demo-video` apart from `film/`, no app left running, no temporary folder left. Undo the wrong name.
  3. Film while another copy of the app runs on port 8000. Expected: it works, and the other app is still running.
  4. Look at all twelve pictures at full size. Expected: each shows what the table says, with no real name, email or path.

- [ ] **Step 5: Write `film/README.md`:** what it does, how to install Playwright, the two forms of the command, and that narration is
  edited in `demo.yaml`. If a new scene needs a new picture, add a shot to `film.py`.

- [ ] **Step 6: Run all library tests, then commit:** `add a script that films the sample video's screenshots`

### Task 4: The new sample video

**Files:** `examples/demo-video/demo.yaml` and pictures; `docs/superpowers/specs/2026-12-25-ss2vid-design.md` (section 14),
`2026-12-26-sample-video-story-design.md`, `2026-12-27-home-page-and-video-design.md`; `README.md`.

- [ ] **Step 1: Write the new `demo.yaml`** from the spec's table with the two shortened lines above, keeping the header comments,
  voice, logo, title cards and the "S S 2 vid" spelling. Pictures are named as in Task 3. Use the focus areas from a kept `boxes.json`.

- [ ] **Step 2: Replace the pictures.** `git rm` the old `05-words.png` to `10-ready.png`, whose names change, then run `film.py` without
  `--keep`. Expected: it finishes, and `demo.yaml` still has exactly the narration from step 1.

- [ ] **Step 3: Check the stills.** `ss2vid validate examples/demo-video/demo.yaml` reports no problems, including no "covers" or
  "zoom was reduced" warnings. Run `ss2vid preview` and look at every still: the highlight sits on the right part, and nothing important is
  under the subtitle or logo. Fix a wrong area in `film.py`, not in `demo.yaml`, and film again.

- [ ] **Step 4: Make the video** with `ss2vid render examples/demo-video/demo.yaml`. Expected: 50 to 65 seconds. Over 65: remove row 7
  and its picture, in `demo.yaml` and `film.py`. The closing title card is still added while filming.
  Take a frame from the middle of every step and check it against its subtitle.

- [ ] **Step 5: Update the documents.** Section 14: the new story, the Arrange Scenes part, and the filming command. Story design: a line at
  the top that points to this spec. This spec: status "built", and the two shortened lines. README: how to retake the screenshots.

- [ ] **Step 6: Run both test suites.** Expected: all pass.

- [ ] **Step 7: Commit:** `film the sample video again with the new home page and Arrange Scenes`

- [ ] **Step 8: Send the video to the user to watch.** The spec isn't done until they have.
