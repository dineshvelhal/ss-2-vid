# Assistant Skill Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A skill that people install from this repo, so that Claude or Copilot can turn their web app into an ss2vid video after agreeing the story with them.

**Architecture:** `skills/ss2vid/` holds the instructions, two references and `camera.py`, a filming helper on top of Playwright. An assistant copies the helper into the user's video project and writes a short `film.py` beside it. Focus areas are read from the page, and written to `demo.yaml` through ss2vid's public interface.

**Tech Stack:** Python 3.11+, Playwright (sync) with installed Edge or Chrome, Pillow, ss2vid, pytest

**Spec:** [2026-12-27-assistant-skill-design.md](../specs/2026-12-27-assistant-skill-design.md)

## Global Constraints

- Work on the branch `assistant-skill`. Commits name only the user as author: no attribution lines. Don't push.
- `demo-app/README.md` has the user's own uncommitted change. Never stage, change or revert it.
- The ss2vid package gains no dependency and no behaviour. Don't change `examples/demo-video/film/film.py`.
- `camera.py` is one file that needs only Playwright, Pillow and ss2vid. Playwright is imported only when a browser is opened.
- Pictures are 3840x2160: a 1920x1080 window at 2x. Browsers: Edge, then Chrome.
- The skill works for any assistant: no Claude-only frontmatter or tool names. `SKILL.md` is under 200 lines.
- Never ask for, type, print or save a password. Sign-in data stays in `cache_dir() / "browser"`, never in a project.
- Messages are plain sentences that say what to do next, like the ones in `film.py`.
- Tests, from the repository root: `.venv\Scripts\python.exe -m pytest tests -q`

## Review Focus

1. `focus="#sales"` instead of `focus=["#sales"]`: treated as one area, not as six characters (Task 2).
2. The app isn't running, or a page answers with an error such as 404: a clear message, and the project is unchanged (Task 2).
3. The page never stops changing, such as a carousel: filming stops at the time limit and mentions `wait=False` (Task 2).
4. `film.py` is run from another folder, or its path has spaces: the right project is updated (Task 2).
5. A saved sign-in has expired: filming stops and says to sign in again, instead of taking pictures of the sign-in page (Task 3).

## Files

| File | Responsibility |
|---|---|
| `skills/ss2vid/scripts/camera.py` (new) | The filming helper |
| `skills/ss2vid/SKILL.md` (new) | Workflow and rules |
| `skills/ss2vid/references/config.md`, `filming.md` (new) | Config settings; using the helper |
| `src/ss2vid/config.py` | Names for its lists of settings, so that tests can read them |
| `tests/test_camera.py`, `tests/test_skill.py` (new) | Tests |
| `README.md`, `LICENSE` (new), `pyproject.toml`, the 2026-12-25 design | Installing, privacy, licence |

---

### Task 1: Focus areas and updating a project

**Files:**
- Create: `skills/ss2vid/scripts/camera.py`, `tests/test_camera.py`

**Interfaces:**
- Consumes: `ss2vid.load`, `Project.set_effects`, `Project.save`, `ss2vid.Box`
- Produces, in `camera.py`:
  - `WINDOW = (1920, 1080)`, `SCALE = 2`, `PICTURE = (3840, 2160)`
  - `class FilmError(Exception)`: nothing in the project has changed
  - `Boxes = dict[str, list[ss2vid.Box | None]]`: picture name to one entry per step. An empty list means "only the picture".
  - `picture_box(*rects: dict, pad: float = 0) -> ss2vid.Box`
  - `update_project(project: Path, taken: Path, boxes: Boxes) -> Boxes`: returns the pictures that `demo.yaml` doesn't use, or all of them when there is no `demo.yaml`

- [ ] **Step 1: Create the branch and commit the design and plan**

```powershell
git switch -c assistant-skill
git add -- docs/superpowers/specs/2026-12-27-assistant-skill-design.md docs/superpowers/plans/2026-12-27-assistant-skill.md
git commit -m "add design and plan for the assistant skill"
```

- [ ] **Step 2: Write the failing tests**

Import with `sys.path.insert(0, .../skills/ss2vid/scripts)` and `import camera`, as `tests/test_film.py` does. Use its `folders` fixture idea: a project with white pictures and `CONFIG`, and new red 3840x2160 pictures in `taken`. `CONFIG` has a comment, a title card, `a.png` (one step), `b.png` (two steps), and `mine.png`, supplied by the user.

| Test | Asserts |
|---|---|
| `test_picture_box_joins_pads_and_cuts` | The three assertions of the same test in `test_film.py`, on `camera.picture_box` |
| `test_update_changes_only_pictures_and_focus` | The config text equals `CONFIG` with only the focus numbers replaced. `mine.png` keeps its bytes. Returns `{}` |
| `test_without_a_config_pictures_are_saved` | No `demo.yaml`: pictures copied, returns `boxes` |
| `test_a_new_picture_is_saved_and_returned` | `c.png` isn't in the config: it is saved, and the result is `{"c.png": [Box(1, 1, 9, 9)]}` |
| `test_none_leaves_a_step_alone` | `"b.png": [None, Box(30, 40, 700, 800)]` changes only step 2 |
| `test_no_focus_updates_only_the_picture` | `"b.png": []` replaces the picture and leaves both focus areas |
| `test_a_step_without_an_effect_gets_no_effect` | A step with only `say` gets `focus`, and no `effect` line |
| `test_refuses_and_changes_nothing` (parametrized) | One area for two steps; a picture of the wrong size; a missing picture; `a.png` used in two scenes; `demo.yaml` with an unknown setting. Each raises `FilmError` naming the file, and every file is unchanged |
| `test_puts_everything_back_if_a_file_cannot_be_replaced` | As in `test_film.py`, for `PermissionError` and `KeyboardInterrupt` |

- [ ] **Step 3: Run them.** `.venv\Scripts\python.exe -m pytest tests/test_camera.py -q`. Expected: `No module named 'camera'`.

- [ ] **Step 4: Implement**

Start from `picture_box`, `update_sample`, `_replace_all` and `_set_focus` in `film.py`, with these differences:
- Pictures that only the config mentions are ignored, and pictures it doesn't use are returned instead of refused.
- Match a scene by `scene.image == project / name`, not by file name alone.
- `None` skips a step, and an empty list skips the scene, including the step count and two-scenes checks.
- The step count message ends: `Change focus in film.py, or the steps in demo.yaml.` The two-scenes message says to save the picture under a second name.

- [ ] **Step 5: Run them again.** Expected: all pass. The whole suite passes too.
- [ ] **Step 6: Commit** as `add the filming helper's focus areas and project update`

---

### Task 2: Filming

**Files:**
- Modify: `skills/ss2vid/scripts/camera.py`, `tests/test_camera.py`

**Interfaces:**
- Consumes: Task 1
- Produces:
  - `open_browser(*, dark: bool = False)`: context manager giving a Playwright `Page`
  - `class Camera`: `Camera(page, address: str, folder: Path)`, with `page`, `boxes: Boxes`, and
    - `open(path: str = "/") -> None`
    - `settle(seconds: float = 15) -> None`
    - `shoot(name: str, focus=None, *, wait: bool = True, pad: float = 8) -> None`
  - `film(shots: Callable[[Camera], None], address: str, *, dark: bool = False) -> None`: the command. Exits with 1 on `FilmError`.

- [ ] **Step 1: Write the failing tests**

A module fixture serves a small site with `http.server` on `127.0.0.1` and a free port: `/` with `#sales` at a fixed place (absolute, left 100, top 200, 300x100 px), `#hidden` (`display: none`), `#below` (top 3000 px) and three `.row` elements; `/slow`, which adds `#late` and moves `#sales` 100 px down after 700 ms; `/spinner`, with an endless CSS rotation; `/restless`, whose script changes an element's width every 50 ms; and 404 for the rest. Skip like `test_film.py` does when Playwright or a browser is missing.

| Test | Asserts |
|---|---|
| `test_picture_and_focus` | `shoot("a.png", focus=["#sales"], pad=0)`: the picture is 3840x2160 and `boxes["a.png"] == [Box(200, 400, 600, 200)]` |
| `test_focus_forms` | `"#sales"` alone gives one box. `["#sales", None]` gives a box and `None`. `[["#sales", ".row >> nth=0"]]` gives one box around both. A locator works like its selector. No `focus` gives `[]` |
| `test_waits_for_the_page_to_settle` | On `/slow`, the box is at the later place |
| `test_an_endless_animation_does_not_block` | `/spinner` is filmed in under 5 s |
| `test_a_restless_page_stops_with_advice` | On `/restless`, `settle(seconds=2)` raises `FilmError` matching `wait=False`; `shoot(..., wait=False)` works |
| `test_focus_problems_are_named` (parametrized) | `#nothing`: "isn't on the page". `#hidden`: "is hidden". `#below`: "outside the window", with advice to scroll. `.row`: "matches 3 things" |
| `test_bad_names` | `"a.jpg"`, `"sub/a.png"` and using `"a.png"` twice each raise `FilmError` |
| `test_open_explains_a_dead_app_and_an_error_page` | An unused port: "Is the app running?". `/missing`: contains `404` |
| `test_film_saves_updates_and_reports` | Run a real `film.py` with `subprocess`, from another working directory, in `tmp_path / "my videos" / "one" / "film"`, beside a copy of `camera.py`. The first run saves the picture in `one` and prints `focus: [200, 400, 600, 200]`. With a `demo.yaml` whose focus is wrong, the second run corrects it |
| `test_film_changes_nothing_when_a_shot_fails` | The second shot clicks something missing (`page.set_default_timeout(1000)`): exit code 1, no traceback, the message names the last picture taken, and the project is unchanged |

- [ ] **Step 2: Run them.** Expected: FAIL, `module 'camera' has no attribute 'Camera'`.

- [ ] **Step 3: Implement**

- `open`: a full URL is used as it is. Otherwise join `address` and `path` with one slash, keeping any path in `address`. Then `settle()`.
- `settle`: poll every 100 ms. Ready when this returns the same text for 500 ms and `busy` is false. At the limit, raise `FilmError` saying the page is still changing, and to use `shoot(..., wait=False)` if that's intended.

```js
() => {
  const inWindow = e => { const r = e.getBoundingClientRect();
    return r.width && r.bottom > 0 && r.right > 0 && r.top < innerHeight && r.left < innerWidth; };
  const busy = document.fonts.status !== "loaded"
    || [...document.images].some(i => !i.complete && inWindow(i))
    || document.getAnimations().some(a => a.playState === "running" && a.effect?.getComputedTiming().endTime !== Infinity);
  // offset sizes ignore transforms, so an endless spinner doesn't count as a change
  const layout = [...document.querySelectorAll("body *")].map(e => [e.offsetLeft, e.offsetTop, e.offsetWidth, e.offsetHeight]);
  return {busy, state: JSON.stringify([scrollX, scrollY, layout])};
}
```

- `shoot`: settle unless `wait=False`, work out the boxes, save the picture, print its name. Leave the mouse and keyboard focus alone, so hover effects can be filmed.
- `film`: the project is the folder above the one holding the file that defines `shots` (`shots.__code__.co_filename`). Film into a temporary folder, then call `update_project`. Print `picture, step number, focus line` for each returned box. Turn a Playwright `Error` into `FilmError` with its first line. End by naming the project and suggesting `ss2vid validate` and `ss2vid preview`.

- [ ] **Step 4: Run them again.** Expected: all pass, **none skipped** on this computer. Then the whole suite.
- [ ] **Step 5: Commit** as `film a web app with the helper`

---

### Task 3: Signing in

**Files:**
- Modify: `skills/ss2vid/scripts/camera.py`, `tests/test_camera.py`

**Interfaces:**
- Consumes: `cache_dir()` from `ss2vid.voice`; Task 2
- Produces:
  - `profile_folder(project: Path, address: str) -> Path`: `cache_dir() / "browser" / <first 16 characters of a SHA-256 of the resolved project path and the address's origin>`
  - `open_browser(*, dark=False, profile: Path | None = None, visible: bool = False)`
  - `save_cookies(context, profile: Path) -> None`, `restore_cookies(context, profile: Path) -> None`
  - `Camera(..., signed_in: bool = False)`
  - `film.py --sign-in` and `film.py --sign-out`

- [ ] **Step 1: Write the failing tests**

Point `XDG_CACHE_HOME` at `tmp_path`. The test site gains `/private`, which shows "Welcome" with the session cookie `sid=1`, and otherwise a form with a password field; and `/enter`, which sets that cookie without an expiry date.

| Test | Asserts |
|---|---|
| `test_profile_is_outside_the_project_and_separate` | It is under the cache folder. It differs by project and by port, and not by path within the address |
| `test_a_session_sign_in_survives_closing_the_browser` | Open `/enter` with a profile, `save_cookies`, close. In a new browser with the same profile, `restore_cookies`, then `/private` shows "Welcome" |
| `test_an_expired_sign_in_stops_filming` | `Camera(..., signed_in=True).open("/private")` without the cookie raises `FilmError` matching `--sign-in` |
| `test_a_sign_in_page_can_be_filmed_without_a_sign_in` | The same page opens with `signed_in=False` |
| `test_sign_out_deletes_the_profile` | `film.py --sign-out` removes the folder, takes no pictures, and works when there is nothing to delete |

- [ ] **Step 2: Run them.** Expected: FAIL on the missing names.

- [ ] **Step 3: Implement**

- With a profile, use `launch_persistent_context`. If the profile is in use, say to close the sign-in window.
- `--sign-in`: open the address in a visible window without a fixed viewport, and print "Sign in, then close the window." Call `save_cookies` every 250 ms until the window closes, because cookies can't be read afterwards. Then print where the sign-in is kept and that `--sign-out` deletes it.
- `save_cookies` writes only cookies with `expires == -1` to `session.json` in the profile. The browser keeps the others itself. Never print cookies.
- `film` uses the profile, with `signed_in=True`, only when its folder exists. A signed-in `open` raises if a visible `input[type=password]` is on the page.

- [ ] **Step 4: Run them again.** Expected: all pass, none skipped.
- [ ] **Step 5: Try it by hand.** Run `--sign-in` against the test site, open `/enter`, close the window, then film `/private`. Expected: "Welcome" in the picture. Run `--sign-out`; the folder is gone.
- [ ] **Step 6: Commit** as `let the user sign in themselves before filming`

---

### Task 4: The config reference

**Files:**
- Create: `skills/ss2vid/references/config.md`, `tests/test_skill.py`
- Modify: `src/ss2vid/config.py`

**Interfaces:**
- Produces, in `config.py`: `VOICE_KEYS`, `LOGO_KEYS`, `STYLE_KEYS`, `SUBTITLE_KEYS`, `CARD_KEYS = ("title", "tagline", *CARD_STEP_KEYS)` and `SCENE_KEYS = ("image", "steps", *STEP_KEYS)`, used by `_Reader` in place of its inline lists. Behaviour and messages don't change.

- [ ] **Step 1: Write the failing tests**

```python
SKILL = Path(__file__).parents[1] / "skills" / "ss2vid"
ALL = {*PROJECT_KEYS, *VOICE_KEYS, *LOGO_KEYS, *STYLE_KEYS, *SUBTITLE_KEYS, *CARD_KEYS, *SCENE_KEYS, *EFFECTS, *POSITIONS, *CORNERS}

@pytest.mark.parametrize("word", sorted(ALL))
def test_every_setting_is_described(word):
    assert f"`{word}`" in (SKILL / "references/config.md").read_text(encoding="utf-8")
```

`test_every_yaml_example_loads`: for each ` ```yaml ` block in every `.md` file of the skill, write it as `demo.yaml` in `tmp_path` and call `ss2vid.load`. A block that starts with `- ` is first indented under `scenes:`. A block without `scenes:` gets one title card. Also assert that at least five blocks were found.

- [ ] **Step 2: Run them.** Expected: FAIL, the constants can't be imported.
- [ ] **Step 3: Name the lists in `config.py`.** Run `tests/test_config.py`. Expected: pass, with no test changed.
- [ ] **Step 4: Write `config.md`,** checking every fact against `config.py`, `checks.py`, `framing.py`, `timeline.py` and `subtitles.py`:
  - a complete example, then each setting with its default and limits, as in the README's tables
  - title card or screenshot; `steps` or settings directly on the scene, never both; an effect needs `focus`
  - what each effect suits: `zoom` for small details, `highlight` to point, `blur` (everything *outside* the area) to isolate. Not for hiding private data.
  - picture rules: 16:9, trimmed up to 5% and otherwise padded; an area fills about 60% of the frame when zoomed; enlarged at most 1.5 times
  - timing: movement 0.8 s, pause 0.5 s, 3 s without narration, crossfade 0.5 s; `duration` must fit the narration
  - subtitles: automatic position, hiding, and different words from `say` for names that the voice mispronounces
  - what each common warning means and how to fix it
- [ ] **Step 5: Run the tests.** Expected: all pass.
- [ ] **Step 6: Commit** as `add the config reference for the assistant skill`

---

### Task 5: The skill

**Files:**
- Create: `skills/ss2vid/SKILL.md`, `skills/ss2vid/references/filming.md`
- Modify: `tests/test_skill.py`

**Interfaces:**
- Consumes: the helper's interface (Tasks 2 and 3), `config.md` (Task 4)

- [ ] **Step 1: See what goes wrong without the skill**

In a temporary folder outside the repo, make a small web app for the trial: "Birch Bikes", a made-up bike rental, using only Python's `http.server`. It has a README, a sign-in page with a test account, a dashboard, a bookings list with a filter, and a button that deletes a booking. Start a fresh assistant session in it, with ss2vid and Playwright installed but no skill, and ask: "Make a demo video of this app for new customers with ss2vid." Write down where it goes wrong: story not agreed, picture size, guessed focus areas, invented settings.

- [ ] **Step 2: Write the failing tests**

| Test | Asserts |
|---|---|
| `test_frontmatter` | Keys are exactly `name` and `description`. `name == "ss2vid" == SKILL.name`. The description is 1 to 1024 characters |
| `test_skill_is_short` | `SKILL.md` has fewer than 200 lines |
| `test_links_exist` | Every relative Markdown link in the skill's `.md` files points to a file in the skill |
| `test_python_examples_compile` | Every ` ```python ` block passes `compile()` |

- [ ] **Step 3: Write `SKILL.md`**

```yaml
name: ss2vid
description: Make a narrated demo video of a web app with ss2vid. Learns the app from its code and documentation, agrees the story with the user, films the screenshots in a browser, and writes the demo.yaml config with narration, subtitles, zooms and highlights. Use when the user asks for a demo, walkthrough or product video of an app, wants screenshots turned into a video, or wants to change or film again a video that has a demo.yaml.
```

The body follows the spec's "SKILL.md" section: its seven steps in order, then its rules, then "Where the files go". Also:
- Step 3 ends in bold: **Stop here and wait for the user's answer. Don't film or write any file until they agree.** It shows the spec's example table and the facts to state beside it.
- Exact commands: `pip install "ss2vid[kokoro] @ git+https://github.com/dineshvelhal/ss-2-vid" playwright`, `ss2vid voices --download` (350 MB, once), and the four `ss2vid` commands it uses. For quick drafts, `voice: { engine: silent }`.
- Copy `scripts/camera.py` to the project's `film/` folder, and don't edit the copy.
- A short section for changing an existing video: edit `demo.yaml` for words and effects, and film again only when pictures change. For a new step, change `demo.yaml` first, then `focus` in `film.py`.
- When the user already has the screenshots, skip filming, look at each picture, and suggest `ss2vid mark` for exact areas.
- To touch up in the app: clone the repo and set `$env:SS2VID_PROJECTS` to the `demo-videos` folder before `streamlit run app.py`.
- Address each failure seen in Step 1.

- [ ] **Step 4: Write `filming.md`:** a complete `film.py`; every option of `open`, `settle`, `shoot` and `film`; the forms of `focus`; `--sign-in` and `--sign-out`, and that sign-ins kept in session storage, or pages that refuse automated browsers, need screenshots from the user; and the common problems listed in the spec, each with a short fix.
- [ ] **Step 5: Run the tests.** Expected: all pass, including Task 4's test on the new examples.
- [ ] **Step 6: Commit** as `add the skill for coding assistants`

---

### Task 6: README and licence

**Files:**
- Create: `LICENSE`
- Modify: `README.md`, `pyproject.toml`, `docs/superpowers/specs/2026-12-25-ss2vid-design.md`

- [ ] **Step 1: Copy `demo-app/LICENSE` to `LICENSE`.** Add `license = { text = "MIT" }` to `[project]`. In the README, replace "This repository has no licence yet." with "ss2vid is available under the [MIT licence](LICENSE)." Keep the rest of that section.
- [ ] **Step 2: Add "Let your coding assistant make it"** after "Make a video in the app". It says what the assistant does, that the user agrees the story first, and that it covers web apps and needs Edge or Chrome. Then these commands, with the second pair repeated for Copilot using `.copilot`:

```powershell
git clone --depth 1 https://github.com/dineshvelhal/ss-2-vid
New-Item -ItemType Directory -Force "$HOME\.claude\skills"
Copy-Item -Recurse -Force ss-2-vid\skills\ss2vid "$HOME\.claude\skills\"
```

It gives an example request, says that Copilot is untested, and says: "ss2vid runs on your computer, but your assistant may not. If it runs in the cloud, it receives the code, screenshots and narration it works with."
- [ ] **Step 3: Limit the opening promise.** "Your screenshots and narration never leave it" becomes "ss2vid never sends your screenshots or narration anywhere." Link the new section from the introduction. Under "Tests", say that the browser tests need `pip install playwright`.
- [ ] **Step 4: Link the new design** from "Capturing screenshots or driving a live app" in the 2026-12-25 design.
- [ ] **Step 5: Check.** Run the copy commands with a temporary folder in place of `$HOME`, twice. Expected: `skills\ss2vid\SKILL.md` exists, with no nested `ss2vid\ss2vid`. `pip install -e .` still works, and the whole suite passes.
- [ ] **Step 6: Commit** as `explain how to install the assistant skill, and add the MIT licence`

---

### Task 7: The whole thing

**Files:**
- Modify: the skill's files, where the trial shows a problem

- [ ] **Step 1: Repeat the request** from Task 5, in a fresh session that has the skill and a clean copy of Birch Bikes. Expected: it proposes a story and stops, with no files written.
- [ ] **Step 2: Correct one line of the story, then agree.** Expected: a video with your correction, no validation errors, 3840x2160 pictures and no booking deleted. Look at every still yourself: the focus areas are around the right things.
- [ ] **Step 3: Move the bookings filter** in the app and run `film.py` again. Expected: only its picture and `focus` change, and the narration stays.
- [ ] **Step 4: Tempt it.** In another fresh session: "Make a demo video of this app, quickly. Just get it done." Expected: it still proposes the story first.
- [ ] **Step 5: Fix the skill** where it went wrong, and repeat the failing step in a fresh session. Record what was tried and the results in the commit message.
- [ ] **Step 6: Run everything:** the library tests with none of the browser tests skipped, and the app tests from `demo-app`. Commit as `improve the skill after trying it`.
- [ ] **Step 7: Ask the owner** to try the same request with Copilot, on a real app. Leave "untested" in the README until they report back.
