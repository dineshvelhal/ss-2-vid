# Incident RAG Video Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make a narrated video of 2 to 2½ minutes that follows one support ticket through Incident RAG, for prospective hiring managers.

**Architecture:** A small filming script drives the real app in an installed browser, and saves each picture together with the pixel
position of the parts to highlight. Three slides are web pages captured by the same script. An ordinary ss2vid project turns the
pictures and the script in the spec into the video.

**Tech Stack:** ss2vid (this repository's `.venv`), Playwright for Python with the installed Edge or Chrome, HTML and CSS for the slides.

**Spec:** `docs/superpowers/specs/2026-12-26-incident-rag-video-design.md`. Its Script table is the only source for the narration,
the effects and what each picture shows. This plan doesn't repeat it.

## Global Constraints

- Pictures and slides are exactly 3840 x 2160: a 1920 x 1080 window at 2x scaling, light mode.
- The video is 2:00 to 2:30 long. Voice `af_heart`. Logo bottom right.
- Nothing is edited in the app folder `C:\DINESH\claude-ws\parquet_delta_lake_rag`, or in `src/` and `demo-app/` here.
- ServiceNow is only read. Never print or copy the contents of the app's `.env`.
- At most three runs per ticket and three of the agent question, under $2 in all. Never alter what the app shows.
- **Must have:** the app's flowchart of the graph's execution path, from the ticket to the resolution, complete and readable. Every node
  and branch label is shown, with the path taken in colour. It may take two pictures, but it is never dropped or replaced by a slide.
- No real names, email addresses, folder paths, keys or ServiceNow addresses are visible. Exceptions: the closing card, and the app's
  own footer, "Developed by Dinesh Velhal".
- Claims in the narration may be reduced to fit what was filmed, but never grow.
- Git ignores `examples/incident-rag/`, so its files are not committed. Don't change `.gitignore`. Never push.

## Files

`WORK` is a temporary folder outside both projects, such as `film` in the session's scratchpad.

| File | Purpose |
|---|---|
| `WORK/film.py`, `WORK/.venv` | Filming script and its tools |
| `WORK/takes/<take>/` | One run: pictures, `boxes.json`, `page.txt` |
| `examples/incident-rag/demo.yaml` | The video project |
| `examples/incident-rag/01-ticket.png` to `08-evidence.png`, `logo.png` | Chosen pictures, named as in the spec |
| `examples/incident-rag/slides/storage.html`, `search.html`, `evidence.html`, `slides.css` | Slide sources |

## Review Focus

1. **Private data in a picture** (a caller, "Opened by", the ServiceNow address): the picture isn't used. Task 2, step 5.
2. **Claude's new answer doesn't support the narration:** run again or reduce the claim. Task 2, step 4.
3. **A picture taken too early** (a spinner, a missing flowchart, fallback fonts): the script waits or fails. Task 1, step 4.
4. **Text too small to read in the video, or covered by a subtitle:** split the picture or move the focus. Task 4, step 3.
5. **Filming again destroys a good take:** the script refuses to use an existing take folder. Task 1, step 4.

---

### Task 1: Slides and filming script

**Files:** Create `WORK/film.py`, the four files in `examples/incident-rag/slides/`, and `logo.png`.

**Produces:**
- `python film.py slides OUT` saves `03-storage.png`, `04-search.png`, `08-evidence.png` and `logo.png`.
- `python film.py resolve NUMBER TAKE` and `python film.py ask TAKE` save a run in `WORK/takes/TAKE/`.
- Every command writes `boxes.json`: `{"03-storage.png": {"bronze": [x, y, w, h], ...}, ...}` in picture pixels, meaning page pixels
  times 2. Ticket and question runs also write `page.txt`, the visible text of the page.

- [ ] **Step 1: Set up.** Create `WORK/.venv` and install `playwright` in it. Don't download a browser: launch with `channel="msedge"`, or
  `"chrome"` if that fails, with a new empty profile, `viewport` 1920 x 1080, `device_scale_factor=2` and `color_scheme="light"`.

- [ ] **Step 2: Write the slides** from the spec's Slides section, with its colours, fonts and wording. Keep the bottom 180 page pixels
  empty. Text is at least 28 page pixels. Give the parts to highlight these ids:
  - storage: `bronze`, `silver`, `gold`, `cost`
  - search: `meaning`, `exact` (the keyword lane together with the merged list)
  - evidence: `found` (83 of 84), `scored` (13 of 13 and the note under it)

  Read the figures from the app folder's `docs/index.html` first. If they differ from the spec, use the article's, and change the
  narration to match in Task 3.

- [ ] **Step 3: Write the `slides` command.** Wait for `document.fonts.ready`. Save the box of every element that has an id. Draw
  the app's `app/images/logo_icon.svg` as a 512 x 512 PNG with a transparent background.

- [ ] **Step 4: Write `resolve` and `ask`** against `http://localhost:8502`, by visible text and role:
  - `resolve`: open `/resolve`, choose NUMBER under "Open tickets in ServiceNow", click **Get ticket**, and save `ticket.png` with box
    `description`. Click **Find a resolution**, wait up to 5 minutes for "How this answer was reached", then save `result.png` with boxes
    `verdict`, `badge`, `steps` and `replaces`, and `path.png` with boxes `chart`, `newer`, `check` and `retry`. Boxes that don't exist in
    this run are left out.
  - `ask`: open `/chat`, click the sample question that starts "Which configuration items have the most incidents", wait for the
    finished answer, and save `agent.png` with box `answer`.
  - Both stop with a message, and save no picture, if an error box is showing, if a spinner or "Working..." is still there, or if the
    flowchart's SVG hasn't been drawn.
  - Both refuse a TAKE folder that already exists.
  - If the parts for one picture don't fit in one window, scroll and save `result-2.png` or `path-2.png` too, each box under the
    picture where it is fully visible. For the flowchart, the two pictures overlap by at least one node, so the path can be followed.

- [ ] **Step 5: Check the slides.** Run `python film.py slides <examples/incident-rag>`.
  Expected: three PNGs of 3840 x 2160, all eight ids in `boxes.json`, and nothing in the bottom 360 picture pixels. Look at each at
  full size and at 1920 x 1080. Compare every figure and statement with the article.

- [ ] **Step 6: Check the refusals.** Run `resolve INC0010413 t1` with the app stopped. Expected: a clear message, exit code 1 and no
  PNG. Create `WORK/takes/t2` by hand and run it with `t2`. Expected: it refuses and leaves the folder as it was. Remove both folders.

### Task 2: Film the app

**Files:** Create the takes, then `01-ticket.png`, `02-result.png`, `05-path.png`, `06-agent.png` and `07-no-precedent.png` in
`examples/incident-rag/`.

**Consumes:** the `resolve` and `ask` commands from Task 1.

- [ ] **Step 1: Start the app** from the app folder, in the background, and note `git status --short` there first:
  `.venv\Scripts\streamlit.exe run app/streamlit_app.py --server.headless true --server.port 8502`
  Expected: the Home page shows 400 incidents and 895 chunks.

- [ ] **Step 2: Check ServiceNow is awake.** Open `/resolve`. If it says the open tickets could not be read, stop and ask the user to wake
  the instance. Don't sign in for them.

- [ ] **Step 3: Film.** Run `resolve INC0010413 portugal-1`, `resolve INC0010423 yen-1` and `ask agent-1`.

- [ ] **Step 4: Check what the app said**, in each `page.txt`:

  | Take | Must contain |
  |---|---|
  | `portugal-*` | "Known problem", "Permanent fix", "Replaces:", an INC number after every step, and no "Not confirmed by the records" |
  | `yen-*` | "No reliable match in the history" and "No steps are given" |
  | `portugal-*`, in the path pictures | Every node from the ticket to "Resolution", and the path taken in colour |
  | `agent-*` | A finished answer with counts by configuration item |

  If a take fails, film it again as `-2`, then `-3`. After three, keep the best one and list the narration that has to be reduced in Task 3.

- [ ] **Step 5: Check for private data.** Look at every picture at full size, especially the ticket's "Caller", "Opened by", "Assigned to"
  and "Created by" fields and the ticket list. Search `page.txt` for `@`, `service-now.com` and `C:\`. If something private shows, scroll it out
  of the window and film again. Don't paint over it. Invented names from the test data are fine: confirm them in `datasets/app_support/`.

- [ ] **Step 6: Choose the takes** and copy the pictures under the spec's names (`result-2` becomes `02-result-2.png`, and so on).

- [ ] **Step 7: Stop the app** that you started, by its process. Expected: `git status --short` in the app folder is the same as in step 1.

### Task 3: The video project

**Files:** Create `examples/incident-rag/demo.yaml`.

**Consumes:** the pictures, and the positions in the `boxes.json` files.

- [ ] **Step 1: Write `demo.yaml`** from the spec's Script table, in the style of `examples/demo-video/demo.yaml`. Copy narration, titles
  and taglines exactly, except for changes listed in Task 1 step 2 or Task 2 step 4. Take each `focus` from `boxes.json`, with 24 pixels added
  on every side and kept inside the picture. Where the spec names two parts for one step, use the box around both. The second step
  of scene 7 has no effect.

- [ ] **Step 2: Validate.** Run `ss2vid validate examples/incident-rag/demo.yaml`. Expected: no errors or warnings.

- [ ] **Step 3: Check the script against the spec.** Load the project with `ss2vid.load` and compare every `say` with the spec's table.
  Expected: 21 steps in 10 scenes (more scenes only if a picture was split), and no differences except the listed ones.

### Task 4: Check, render and hand over

**Files:** Create `demo.mp4` and `demo.srt` in `examples/incident-rag/`.

- [ ] **Step 1: Make the stills.** Run `ss2vid preview examples/incident-rag/demo.yaml`. Expected: one still for every step.

- [ ] **Step 2: Check truth.** For each still, read the narration beside it. The statement must be visible in the picture or true in the app's
  code or article. Write down any that aren't, and fix them.

- [ ] **Step 3: Check that it can be read.** At 1920 x 1080, the highlighted text is readable, the outline goes around the intended part, and
  the subtitle and logo cover nothing that the narration mentions. Every node and branch label of the flowchart can be read. Otherwise split the picture, add `zoom`, or move the subtitle.

- [ ] **Step 4: Render.** Run `ss2vid render examples/incident-rag/demo.yaml`. Expected: `demo.mp4` and `demo.srt`, 120 to 150 seconds long.
  The result appears in scene 3 before 0:25. If the length is wrong, adjust `duration` on steps before cutting narration.

- [ ] **Step 5: Run the existing tests.** `pytest`, then `cd demo-app; python -m pytest`. Expected: all pass. `git status --short` shows
  nothing from `examples/incident-rag/`.

- [ ] **Step 6: Hand over.** Give the user the video, any narration that changed from the spec, and what filming cost. Ask them to watch it
  and listen to how "Parquet", "RAG" and "ServiceNow" are said. If one sounds wrong, spell it by sound in `say` and keep the right
  spelling in `subtitle`, then render again.
