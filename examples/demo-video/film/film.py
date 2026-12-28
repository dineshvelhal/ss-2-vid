"""Take every screenshot of the sample video again. See README.md."""
import argparse
import importlib.util
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from pathlib import Path

import ss2vid
from PIL import Image

HERE = Path(__file__).resolve().parent
SAMPLE = HERE.parent
APP = HERE.parents[2] / "demo-app"
WINDOW, SCALE = (1920, 1080), 2
PICTURE = (WINDOW[0] * SCALE, WINDOW[1] * SCALE)
BY_HAND = {"13-assistant.png"}  # pictures in demo.yaml that aren't filmed, and stay as they are

PROBLEM = '[data-testid="stException"], [data-testid="stAlertContentError"]'  # how the app shows an error
MESSAGE = '[data-testid="stExceptionMessage"], [data-testid="stMarkdownContainer"]'  # the words in it

Boxes = dict[str, list[ss2vid.Box]]  # picture name -> one focus area for each step, in picture pixels


class FilmError(Exception):
    """Something the person filming has to know. Nothing in the sample has changed."""


# ---------------------------------------------------------------- focus areas and the sample

def picture_box(*rects: dict, pad: float = 0) -> ss2vid.Box:
    """The area around these page rectangles in picture pixels, with some space around it, cut to the window."""
    left = max(0, min(r["x"] for r in rects) - pad)
    top = max(0, min(r["y"] for r in rects) - pad)
    right = min(WINDOW[0], max(r["x"] + r["width"] for r in rects) + pad)
    bottom = min(WINDOW[1], max(r["y"] + r["height"] for r in rects) + pad)
    x, y = round(left * SCALE), round(top * SCALE)
    return ss2vid.Box(x, y, round(right * SCALE) - x, round(bottom * SCALE) - y)


def update_sample(sample: Path, taken: Path, boxes: Boxes) -> None:
    """Put the pictures in ``taken`` and their focus areas into the sample.

    Everything is prepared in a copy first, so FilmError means that nothing has changed.
    """
    for name in boxes:
        if not (taken / name).is_file():
            raise FilmError(f"{name} wasn't saved.")
        with Image.open(taken / name) as picture:
            if picture.size != PICTURE:
                raise FilmError(f"{name} is {picture.width} x {picture.height}. It must be {PICTURE[0]} x {PICTURE[1]}.")

    # In the sample's own folder, so that the finished files only have to be renamed.
    with tempfile.TemporaryDirectory(prefix=".new-", dir=sample) as folder:
        new = Path(folder)
        shutil.copy2(sample / "demo.yaml", new)
        for name in boxes:
            shutil.copyfile(taken / name, new / name)
        try:
            _set_focus(ss2vid.load(new / "demo.yaml"), boxes)
        except (ss2vid.Ss2vidError, ValueError) as e:
            raise FilmError(f"demo.yaml can't be updated: {e}") from e
        _replace_all(new, sample, [*boxes, "demo.yaml"])


def _replace_all(new: Path, sample: Path, names: list[str]) -> None:
    """Move the new files into the sample. If one can't be replaced, or on Ctrl+C, put the old ones back."""
    old = new / "old"
    old.mkdir()
    for name in names:
        if (sample / name).exists():
            shutil.copy2(sample / name, old / name)
    tried = []
    try:
        for name in names:
            tried.append(name)
            os.replace(new / name, sample / name)
    except BaseException as e:
        for name in tried:
            with suppress(OSError):  # the file that couldn't be replaced is still the old one
                if (old / name).exists():
                    os.replace(old / name, sample / name)
                else:
                    (sample / name).unlink(missing_ok=True)
        if isinstance(e, OSError):
            raise FilmError(f"{sample / tried[-1]} can't be replaced. It may be open in another program. "
                            "Close it and try again.") from e
        raise


def _set_focus(project: ss2vid.Project, boxes: Boxes) -> None:
    unused = set(boxes)
    for number, scene in enumerate(project.scenes, start=1):
        if scene.image is None:
            continue
        name = scene.image.name
        if name in BY_HAND:
            continue
        if name not in boxes:
            raise FilmError(f"Scene {number} of demo.yaml uses {name}, which isn't filmed. Add it to film.py.")
        unused.discard(name)
        if len(scene.steps) != len(boxes[name]):
            raise FilmError(f"Scene {number} of demo.yaml has {len(scene.steps)} steps, but film.py has "
                            f"{len(boxes[name])} focus areas for {name}.")
        for n, (step, box) in enumerate(zip(scene.steps, boxes[name]), start=1):
            project.set_effects(number, n, step.effects, box)
    if unused:
        raise FilmError(f"demo.yaml doesn't use {', '.join(sorted(unused))}. Remove it from film.py, or add a scene.")
    project.save()


# ---------------------------------------------------------------- the app and the browser

@contextmanager
def running_app(work: Path) -> Iterator[str]:
    """Run the demo app on a free port with an empty projects folder, and stop it afterwards. Gives its address."""
    if importlib.util.find_spec("streamlit") is None:
        raise FilmError("Streamlit isn't installed. Run: pip install -r requirements.txt")
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    (work / "projects").mkdir()
    with open(work / "app.log", "w", encoding="utf-8") as log:
        app = subprocess.Popen(
            [sys.executable, "-m", "streamlit", "run", "app.py", "--server.headless=true", "--server.address=127.0.0.1",
             f"--server.port={port}", "--server.fileWatcherType=none"],  # else a "File change" message can appear
            cwd=APP, env={**os.environ, "SS2VID_PROJECTS": str(work / "projects")}, stdout=log, stderr=log)
        try:
            address = f"http://127.0.0.1:{port}"
            _wait_until_healthy(app, address, work / "app.log")
            yield address
        finally:
            app.terminate()
            app.wait(timeout=30)


def _wait_until_healthy(app: subprocess.Popen, address: str, log: Path) -> None:
    end = time.monotonic() + 60
    while time.monotonic() < end and app.poll() is None:
        try:
            with urllib.request.urlopen(f"{address}/_stcore/health", timeout=2):
                return
        except OSError:
            time.sleep(0.3)
    raise FilmError(f"The demo app didn't start.\n{log.read_text(encoding='utf-8', errors='replace')[-2000:]}")


@contextmanager
def open_browser() -> Iterator:
    """A page in the installed Edge or Chrome, with its own empty profile."""
    try:
        from playwright.sync_api import Error, sync_playwright
    except ImportError:
        raise FilmError(f"Playwright isn't installed. Run: pip install -r {HERE / 'requirements.txt'}") from None
    with sync_playwright() as playwright:
        for channel in ("msedge", "chrome"):
            try:
                browser = playwright.chromium.launch(channel=channel)
                break
            except Error:
                continue
        else:
            raise FilmError("Filming needs Microsoft Edge or Google Chrome.")
        try:
            yield browser.new_page(viewport={"width": WINDOW[0], "height": WINDOW[1]}, device_scale_factor=SCALE,
                                   color_scheme="light")
        finally:
            browser.close()


def film_acme(page, folder: Path) -> tuple[list[Path], dict[str, ss2vid.Box]]:
    """The three screenshots of Acme Orders, and the areas its own video points at."""
    pictures, areas = [], {}
    for number, name in enumerate(("dashboard", "orders", "report"), start=1):
        page.goto(f"{(HERE / 'acme.html').as_uri()}#{name}")
        pictures.append(folder / f"{number}-{name}.png")
        page.screenshot(path=pictures[-1])
        for area in ("sales", "filter", "status"):
            if rect := page.locator(f"#{area}").bounding_box():
                areas[area] = picture_box(rect)
    return pictures, areas


# ---------------------------------------------------------------- the shots

class Camera:
    """Drives the app by what a person would click, and takes the pictures."""

    def __init__(self, page, address: str, folder: Path):
        self.page, self.address, self.folder, self.boxes = page, address, folder, {}

    def open(self, title: str) -> None:
        self.page.get_by_test_id("stSidebar").get_by_role("link", name=title, exact=True).click()
        self.page.get_by_test_id("stMain").get_by_role("heading", name=title).first.wait_for()
        self.settle()

    def click(self, key: str) -> None:
        self.page.locator(f".st-key-{key} button").click()
        self.settle()

    def fill(self, label: str, text: str) -> None:
        self.page.get_by_label(label, exact=True).fill(text)
        self.page.evaluate("document.activeElement.blur()")  # Streamlit reads a field when the cursor leaves it
        self.settle()

    def settle(self) -> None:
        """Wait until the app has finished and everything is drawn. FilmError if it shows an error."""
        self.page.wait_for_timeout(300)  # the app needs a moment to notice a click
        self.page.locator('[data-testid="stApp"][data-test-script-state="notRunning"]').wait_for()
        for busy in ("stSkeleton", "stSpinner"):
            self.page.wait_for_function("id => !document.querySelector(`[data-testid=${id}]`)", arg=busy)
        self.page.evaluate("document.fonts.ready.then(() => true)")
        self.check()

    def check(self) -> None:
        """FilmError if the app shows an error."""
        problem = self.page.locator(PROBLEM)
        if problem.count():
            message = problem.first.locator(MESSAGE)  # without the icon's name and the buttons beside it
            raise FilmError(f"The app shows an error: {(message if message.count() else problem).first.inner_text()}")

    def wait_for_text(self, text: str, seconds: float) -> None:
        """Wait until the page shows this text. FilmError as soon as it shows an error instead."""
        self._wait_for("([problem, text]) => document.querySelector(problem) || document.body.innerText.includes(text)",
                       text, seconds)

    def wait_for_progress(self, percent: int, seconds: float) -> None:
        """Wait until the progress bar is this far. FilmError as soon as the page shows an error instead."""
        self._wait_for("([problem, percent]) => document.querySelector(problem) || "
                       "document.querySelector('[role=progressbar]')?.getAttribute('aria-valuenow') >= percent", percent, seconds)

    def _wait_for(self, ready: str, value: str | int, seconds: float) -> None:
        self.page.wait_for_function(ready, arg=[PROBLEM, value], timeout=seconds * 1000)
        self.check()

    def card(self, text: str) -> dict:
        """The bordered box around some text."""
        return self.page.get_by_text(text).first.evaluate("""start => {
            let box = start;
            while (parseFloat(getComputedStyle(box).borderTopWidth) === 0) box = box.parentElement;
            const {x, y, width, height} = box.getBoundingClientRect();
            return {x, y, width, height};
        }""")

    def rect(self, target) -> dict:
        return (self.page.locator(target) if isinstance(target, str) else target).bounding_box()

    def shoot(self, name: str, *areas: ss2vid.Box, still: bool = True) -> None:
        """Take a picture. ``areas`` holds a focus area for each of its steps. ``still``: tidy up and wait first."""
        if still:
            self.page.evaluate("document.activeElement.blur()")
            self.page.mouse.move(WINDOW[0] - 5, WINDOW[1] - 5)
            self.settle()
            self.page.wait_for_function("!document.querySelector('[data-testid=stToast]')")
            self.page.wait_for_timeout(500)  # hover effects fade out
        self.page.screenshot(path=self.folder / name)
        self.boxes[name] = list(areas)
        print(f"  {name}", flush=True)


def film_app(camera: Camera, acme: list[Path], areas: dict[str, ss2vid.Box]) -> None:
    """Make the Acme Orders video in the app, from the home page to the finished video."""
    page = camera.page
    page.goto(camera.address)
    page.locator(".st-key-home_features").wait_for()
    camera.settle()
    cards = [camera.rect(f".st-key-home_step_{n}") for n in range(1, 5)]
    page.locator(".st-key-home_step_2").hover()
    page.wait_for_timeout(600)  # the card lifts
    camera.shoot("01-home.png", picture_box(*cards, pad=10), still=False)

    camera.open("Project")
    camera.click("new_project")
    camera.fill("Name", "Acme Orders")
    dialog = page.get_by_role("dialog")
    dialog.locator("input[type=file]").set_input_files(acme)
    dialog.get_by_text("3-report.png").wait_for()
    camera.shoot("02-new-project.png", picture_box(camera.rect(dialog), pad=8))

    camera.click("create_project")
    dialog.wait_for(state="detached")
    scenes = page.get_by_test_id("stExpander")
    camera.settle()
    camera.shoot("03-project.png", picture_box(*(camera.rect(scene) for scene in scenes.all()), pad=8),
                 picture_box(camera.card("Current project"), pad=6))

    scenes.nth(1).locator("summary").click()
    camera.settle()
    camera.shoot("04-scene.png", picture_box(camera.rect(scenes.nth(1).locator("img"))))

    # Scene 2 stays silent for now: the video types its narration later.
    camera.open("Arrange Scenes")
    camera.click("add_step-3")
    edit_step(camera, "1-1", "Meet Acme Orders. Every order, in one place.", tagline="Every order in one place")
    edit_step(camera, "3-1", "Follow each order from new to shipped.", areas["status"])
    edit_step(camera, "3-2", "Filter them to find the one you need.", areas["filter"])
    edit_step(camera, "4-1", "And see your best sellers every month.")
    camera.click("save")
    camera.open("Arrange Scenes")
    # Scroll scene 2 to just below the app's header, so that scene 3 and both its steps fit with room for a subtitle.
    page.get_by_test_id("stMain").evaluate("(main, by) => main.scrollBy(0, by)", camera.card("Scene 2:")["y"] - 76)
    camera.settle()
    two, three = camera.card("Scene 2:"), camera.card("Scene 3:")
    if two["y"] < 60 or three["y"] + three["height"] > WINDOW[1]:
        raise FilmError("Scenes 2 and 3 don't fit in the window on the Arrange Scenes page.")
    camera.shoot("05-arrange.png", picture_box(two, three, pad=8), picture_box(three, pad=8))

    camera.click("add_scene")
    dialog.get_by_text("Title card", exact=True).click()
    camera.settle()
    camera.fill("Title", "Try it today")
    camera.shoot("06-add-scene.png", picture_box(camera.rect(dialog), pad=8))

    camera.click("confirm_add_scene")
    dialog.wait_for(state="detached")
    edit_step(camera, "5-1", "Try it today.")
    camera.click("save")
    edit_step(camera, "2-1", "See today's orders and sales at a glance.")
    fields = [camera.rect(area) for area in page.get_by_test_id("stTextArea").all()]
    camera.shoot("07-words.png", picture_box(*fields, pad=8))

    choose_effects(camera, ["zoom", "highlight"], areas["sales"])
    effects = [camera.rect(page.get_by_test_id("stMultiSelect")), camera.rect(page.get_by_test_id("stTextInput"))]
    camera.shoot("08-effects.png", picture_box(*effects, pad=8), picture_box(camera.rect(page.get_by_test_id("stMain").locator("img"))))

    camera.click("save")
    camera.open("Generate")
    config = page.get_by_test_id("stExpander")
    camera.shoot("09-generate.png", picture_box(camera.rect(config), pad=3))

    config.locator("summary").click()
    page.get_by_test_id("stCode").wait_for()
    page.wait_for_timeout(600)  # the section opens smoothly
    text = {**camera.rect(page.get_by_test_id("stCode")), "width": 750}  # the lines are short; a full-width area can't zoom
    camera.shoot("10-config.png", picture_box(text))

    config.locator("summary").click()
    page.wait_for_timeout(600)
    page.locator(".st-key-generate button").click()
    page.mouse.move(WINDOW[0] - 5, WINDOW[1] - 5)
    camera.wait_for_text("Drawing the pictures", 300)
    camera.wait_for_progress(40, 300)
    camera.shoot("11-progress.png", picture_box(camera.rect(page.get_by_test_id("stProgress")), pad=3), still=False)

    camera.wait_for_text("The video is ready", 600)
    page.wait_for_function("document.querySelector('video')?.readyState === 4")
    page.wait_for_timeout(2000)  # the player's loading circle fades out
    parts = [camera.rect(".st-key-download_video"), camera.rect(".st-key-download_subtitles"), camera.rect("video")]
    camera.shoot("12-ready.png", picture_box(*parts, pad=8))


def edit_step(camera: Camera, step: str, say: str, highlight: ss2vid.Box | None = None, tagline: str | None = None) -> None:
    """Fill in a step ("scene-step") on the Edit Scenes page, without saving."""
    camera.open("Arrange Scenes")
    camera.click(f"edit-{step}")
    if tagline:
        camera.fill("Tagline", tagline)
    camera.fill("Narration", say)
    if highlight:
        choose_effects(camera, ["highlight"], highlight)


def choose_effects(camera: Camera, effects: list[str], area: ss2vid.Box) -> None:
    camera.fill("Focus area", f"{area.x}, {area.y}, {area.w}, {area.h}")
    for effect in effects:
        camera.page.get_by_test_id("stMultiSelect").locator("input").click()
        camera.page.get_by_role("option", name=effect, exact=True).click()
        camera.settle()
    camera.page.keyboard.press("Escape")


# ---------------------------------------------------------------- the command

def film(keep: Path | None = None) -> None:
    """Take every picture, then update the sample, or save them in the new folder ``keep``."""
    if keep and keep.exists():
        raise FilmError(f"{keep} already exists. Choose a new folder.")
    with tempfile.TemporaryDirectory(prefix="ss2vid-film-", ignore_cleanup_errors=True) as folder:
        work = Path(folder)
        taken = work / "taken"
        taken.mkdir()
        with open_browser() as page, running_app(work) as address:
            from playwright.sync_api import Error
            camera = Camera(page, address, taken)
            try:
                film_app(camera, *film_acme(page, work))
            except Error as e:
                last = list(camera.boxes)[-1] if camera.boxes else "the start"
                raise FilmError(f"Filming stopped after {last}: {e.message.splitlines()[0]}") from e
        if keep:
            (taken / "boxes.json").write_text(json.dumps(
                {name: [[box.x, box.y, box.w, box.h] for box in boxes] for name, boxes in camera.boxes.items()}, indent=2),
                encoding="utf-8")
            shutil.copytree(taken, keep)
        else:
            update_sample(SAMPLE, taken, camera.boxes)


def main() -> int:
    parser = argparse.ArgumentParser(description="Take every screenshot of the sample video again.")
    parser.add_argument("--keep", type=Path, metavar="FOLDER",
                        help="save the pictures and boxes.json in this new folder, and leave the sample as it is")
    keep = parser.parse_args().keep
    print("Filming. This takes a few minutes.", flush=True)
    try:
        film(keep)
    except FilmError as e:
        print(f"Error: {e}\nThe sample hasn't changed.", file=sys.stderr)
        return 1
    print(f"Done. The pictures are in {keep or SAMPLE}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
