# Incident RAG Video Updates Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Score 50 of the 100 test tickets, keep the other 50 for live demos, and update the video with the results, the full "no precedent" branch and a scale ending.

**Architecture:** A saved split file in the app's dataset decides which half a ticket is in. Scoring reads one half, the ticket list the other. The video's slides and narration then use the measured figures.

**Tech Stack:** Python 3.12, Streamlit, pytest (app); ss2vid, HTML slides, Playwright with Edge (video).

**Spec:** `docs/superpowers/specs/2026-12-26-incident-rag-video-updates-design.md`

## Global Constraints
- `APP` = `C:\DINESH\claude-ws\parquet_delta_lake_rag`. Run its Python as `.venv/Scripts/python`, from `APP`.
- The split is drawn once, with seed `2026`, before any scoring. Never redraw it or change the seed after seeing a result.
- At most $6 of Claude calls. Rerun only tickets that failed with an error. ServiceNow is only read.
- `APP` has the user's uncommitted work in `resolve_page.py`, `icons.py`, `docs/04-flows.md`, `docs/07-development.md`, `agent/resolve.py`, `tests/test_app.py`, `tests/test_resolve.py`, `trace_view.py` and `test_trace_view.py`. Don't edit or commit these, except the one hunk in `tests/test_app.py` named in Task 1.
- In `APP`, work on a new branch `scored-split`, made from `pages-article` in the same checkout. Commit by path.
- Never print the contents of `.env`. Never push. Commits show only the user as author.
- `examples/incident-rag/` in this repository stays out of git.

## Review Focus
- The manifest is missing, or belongs to another instance: every open ticket is listed. (Task 1, `test_other_servicenow_lists_everything`)
- The instance address has a trailing slash or capitals: it still counts as the same instance. (Task 1, same test file)
- A saved run holds tickets that are now demo tickets: the Test scores page leaves them out and doesn't crash. (Task 1, `test_scores_page_leaves_out_demo_tickets`)
- `dataset split` is run a second time: it refuses, and the file is unchanged. (Task 1, `test_split_is_drawn_only_once`)
- Scoring stops partway: the figures aren't used until all 50 are in. (Task 2, step 2)

---

### Task 1: Split the tickets, in scoring and in the ticket list

**Files (in `APP`):**
- Create: `src/incident_rag/synth/split.py`, `datasets/app_support/split.json`, `tests/test_split.py`
- Modify: `src/incident_rag/synth/evaluate.py`, `src/incident_rag/dataset_cli.py`, `app/lib/backend.py`, `app/app_pages/assistant/test_scores_page.py`, `docs/09-incident-dataset.md`, `tests/test_app.py` (one hunk)

**Interfaces — Produces, in `split.py`:**
- `FILMED = ("irag-test-0012", "irag-test-0022")`, `SPLIT_PATH = DATASET_DIR / "split.json"`
- `make_split(truth: list[dict], keep_for_demo: Iterable[str], seed: int) -> dict`: `{"seed": int, "scored": [ids], "demo": [ids]}`, both sorted
- `load_split(path: Path = SPLIT_PATH) -> dict`
- `demo_only(tickets: dict[str, str], manifest: Path, instance_url: str, demo: Iterable[str]) -> dict[str, str]`

- [ ] **Step 1: Branch.** `git switch -c scored-split`. Save `git status --short` first; the same files must still be listed after it.
- [ ] **Step 2: Write the failing tests** in `tests/test_split.py`. `write_manifest(tmp_path, instance)` is a local helper that writes two rows: `INC1` → `irag-test-0012`, `INC2` → `irag-test-0001`.

```python
TICKETS = {"INC3": "Not from the dataset", "INC2": "Scored", "INC1": "Demo"}
HERE = "https://dev1.service-now.com"

def test_saved_split_is_even_and_keeps_the_filmed_tickets_for_demos():
    _, test, truth = load_dataset()
    s, kind = load_split(), {t["seed_id"]: t["kind"] for t in truth}
    assert sorted(s["scored"] + s["demo"]) == sorted(t["seed_id"] for t in test)
    assert set(FILMED) <= set(s["demo"])
    for half in ("scored", "demo"):
        assert Counter(kind[i] for i in s[half]) == {"known": 30, "ambiguous": 8, "superseded": 4, "no_precedent": 8}
    assert s == make_split(truth, FILMED, 2026)

def test_split_is_drawn_only_once(tmp_path, monkeypatch):
    path = tmp_path / "split.json"
    path.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(split, "SPLIT_PATH", path)
    with pytest.raises(SystemExit, match="already"):
        cmd_split(None)
    assert path.read_text(encoding="utf-8") == "{}"

@pytest.mark.parametrize("url", [HERE, HERE + "/", "https://DEV1.service-now.com"])
def test_only_demo_tickets_are_listed(tmp_path, url):
    assert demo_only(TICKETS, write_manifest(tmp_path, HERE), url, ["irag-test-0012"]) == {"INC1": "Demo"}

def test_other_servicenow_lists_everything(tmp_path):
    assert demo_only(TICKETS, tmp_path / "none.jsonl", HERE, ["irag-test-0012"]) == TICKETS
    assert demo_only(TICKETS, write_manifest(tmp_path, "https://dev2.service-now.com"), HERE, ["irag-test-0012"]) == TICKETS

def test_only_the_scored_half_is_scored(tmp_path):
    write_manifest(tmp_path, HERE)
    s = load_split()
    assert {t["seed_id"] for t in load_inputs(Settings(data_dir=tmp_path)).test} == set(s["scored"])
    few = {t["seed_id"] for t in load_inputs(Settings(data_dir=tmp_path), 2).test}
    assert len(few) == 8 and few <= set(s["scored"])
```

- [ ] **Step 3: Run** `.venv/Scripts/python -m pytest tests/test_split.py -q`. Expected: fails, `split` module not found.
- [ ] **Step 4: Implement `split.py` and `cmd_split(args) -> None`** in `dataset_cli.py`, as `incident-rag dataset split`. For each type in `KINDS` order, sort the ids, leave out the filmed ones, and draw half of that type's full count with one `random.Random(seed)`. `cmd_split` reads `split.SPLIT_PATH` when called and exits with "already" in the message if the file exists.
- [ ] **Step 5: Draw the split.** Run `incident-rag dataset split` once.
- [ ] **Step 6: Use it.** `load_inputs` returns only scored tickets in `test`, and samples from the scored half when `per_kind` is given; `truth` stays complete. `backend.open_tickets` passes its result through `demo_only`. `dataset baseline --scored` measures the scored half, and `baseline.summarise` ends with the line `Relevant incident in the top 5: 41/42 (98%)` (numbers as measured), using `pct`-style text.
- [ ] **Step 7: Run** `tests/test_split.py` again. Expected: all pass.
- [ ] **Step 8: Scores page, test first.** In `tests/test_app.py`, the `scores` fixture patches `load_split` where `evaluate` uses it, so that `irag-test-0001` and `irag-test-0004` are scored, along with 48 others. The expected metric becomes `"2/50"`. Add `test_scores_page_leaves_out_demo_tickets`: with a third saved row for `irag-test-0012`, the page has no exception and still shows `"2/50"`. Watch both fail, then change the page: rows not in the scored half are dropped, "All 100" becomes "All 50", and the header reads "How well new tickets are resolved, measured on 50 test tickets with known answers. The other 50 are kept for demos. None are part of the knowledge base."
- [ ] **Step 9: Document** the split, the two halves and the two command changes in `docs/09-incident-dataset.md`.
- [ ] **Step 10: Run** `.venv/Scripts/python -m pytest -q`. Expected: no failures.
- [ ] **Step 11: Check the real list** (read-only): run `open_tickets()`'s two calls in a short script. Expected: 50 tickets, with `INC0010413` and `INC0010423` among them.
- [ ] **Step 12: Commit** the files above by path: "score half of the test tickets and keep the rest for demos". For `tests/test_app.py`, stage only this task's hunks with `git apply --cached`. The user's own edits must still show as uncommitted.

### Task 2: Score the 50 and update the article

**Files (in `APP`):** Create `data/eval/split-50.jsonl` (ignored by git). Modify `docs/index.html`, `tests/test_article.py`.

**Interfaces — Produces:** the figures for Task 3: `V` right decisions of 50, `S`/`E` steps found, `H` harmful steps, `F`/`P` search hits (P should be 42).

- [ ] **Step 1: Search figures (free).** `incident-rag dataset baseline --scored --misses`. Record F and P.
- [ ] **Step 2: Score (about $5), in the background.** `incident-rag dataset evaluate --run split-50`. If tickets failed with an error, run the same command again, at most twice, and only while the total is under $6. Expected: 50 rows and exit 0. If fewer, stop and tell the user.
- [ ] **Step 3: Read every wrong decision and harmful step** in the results, and note the causes for the final report. Change nothing in the app because of them.
- [ ] **Step 4: Update the article's tests first,** then `docs/index.html`. `test_facts`: replace `"83 of 84"` with `"F of P"` and `"65"` with `"S of the E expected steps"`, as measured. `test_limits_are_stated`: replace `"13 of the 100"` with `"50 of the 100"`. In the page:
  - At a glance: the first two figures become F of P and V of 50. The cost per ticket is recalculated from this run.
  - Evidence: the search and resolver items use the new figures, name any harmful steps, and say how the 50 were drawn and that the other 50 are kept for demos. "Thirteen tickets is a small sample" becomes "Fifty tickets is still a small sample". The 0.57, 0.75 and "6 of the 16" results stay, described as measured on all 100.
  - Scale: the last line becomes "The next step comes before any of these: scoring the chat assistant."
- [ ] **Step 5: Run** the full test suite. Expected: no failures. No "13 of", "87" or "83 of 84" left in `docs/index.html`.
- [ ] **Step 6: Commit** both files: "update the article with results for 50 tickets".

### Task 3: Update the video

**Files (in this repository, ignored by git, in `examples/incident-rag/`):** Create `07-no-precedent-2.png`, `slides/scale.html`, `09-scale.png`. Modify `demo.yaml`, `slides/evidence.html`, `slides/storage.html` and their pictures. Modify the capture script `film/film.py` in the scratchpad to include `("09-scale", "scale")`.

**Interfaces — Consumes:** V, S, E, H, F, P from Task 2.

- [ ] **Step 1: No precedent.** Copy `takes/yen-1/path-2.png` to `07-no-precedent-2.png`. Replace the scene with:

| Picture | Narration | Focus | Effect |
|---|---|---|---|
| `07-no-precedent` | This ticket has no precedent. | [704, 626, 2994, 280] | highlight |
| `07-no-precedent-2` | The search found similar incidents, but Claude judged that none of them fits. | [1095, 135, 735, 1025] | zoom, highlight |
| | So the path stops here, and the app gives no steps. A wrong fix costs more than none. | [1095, 685, 735, 475] | zoom, highlight |

- [ ] **Step 2: Evidence slide.** Four boxes, two by two, with the ids `decisions`, `steps`, `harmful` and `found`: "V of 50" got the right decision; "S of E" expected steps were found; "H" harmful steps; "F of P" tickets with a precedent had a relevant incident in the top five. Note: "50 of 100 invented test tickets, drawn at random within each type. Claude compared the steps with the answer key." Narration:
  - "Does it work? Fifty of the hundred invented test tickets were scored, and V got the right decision." (highlight `decisions`; if V is 50, "and all of them got the right decision")
  - "The answers held N percent of the expected steps, with H harmful ones." (highlight `steps` and `harmful` together; N is S/E rounded down)
  - "Search put a relevant incident in the top five for F out of P." (highlight `found`)
  - "The other fifty are kept for live demos." (no effect)
- [ ] **Step 3: Scale slide.** Heading "What changes at scale", then four rows, "when" on the left and "change" on the right: More data → A vector index instead of in-memory search; More near matches → A re-ranking model over the top results; More users → Sign-in and access by team; Live data → Scheduled updates from ServiceNow. Ids `data`, `matches`, `users`, `live`. It comes after the evidence. Narration, each line highlighting its rows:
  - "What would change at scale? Search runs in memory today, so more data calls for a vector index, and a re-ranking model to sort the near matches." (`data` and `matches`)
  - "More users means sign-in, and access by team." (`users`)
  - "And live data means scheduled updates from ServiceNow." (`live`)
- [ ] **Step 4: Storage scene.** Remove the memory cost step, and the cost note from the slide.
- [ ] **Step 5: Capture the slides** and take the focus boxes from the printed `slide-boxes.json`.
- [ ] **Step 6: Check.** `ss2vid validate`: exit 0. `ss2vid preview`: look at every changed still. No subtitle or logo covers a figure, a row or the "No precedent" box, and every outline fits.
- [ ] **Step 7: Render.** Expected: 2:15 to 2:45. Look at frames of the changed scenes and compare every spoken figure with Task 2.
- [ ] **Step 8: Run** this repository's tests, and check that `git status` is clean.
