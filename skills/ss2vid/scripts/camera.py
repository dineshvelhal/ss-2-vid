"""Films a web app for an ss2vid video: sharp pictures, with focus areas read from the page.

Copy this file beside a film.py that says what to click. See references/filming.md in the ss2vid skill.
https://github.com/dineshvelhal/ss-2-vid
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from pathlib import Path
from urllib.parse import urlsplit

import ss2vid
from PIL import Image
from ss2vid.voice import cache_dir

WINDOW, SCALE = (1920, 1080), 2
PICTURE = (WINDOW[0] * SCALE, WINDOW[1] * SCALE)

Boxes = dict[str, list[ss2vid.Box | None]]  # picture name -> a focus area for each step; empty: only the picture

SIGN_IN = "If the app asks to sign in, run film.py --sign-in, and film after that."
STILL = 0.5  # seconds without a change before a page counts as finished

# Whether the page is still busy, and a description that changes when anything moves.
LOOK = """() => {
  const inWindow = e => { const r = e.getBoundingClientRect();
    return r.width && r.bottom > 0 && r.right > 0 && r.top < innerHeight && r.left < innerWidth; };
  const busy = document.readyState !== "complete" || document.fonts.status !== "loaded"
    || [...document.images].some(i => !i.complete && inWindow(i))
    || document.getAnimations().some(a => a.playState === "running" && a.effect?.getComputedTiming().endTime !== Infinity);
  // Offset sizes ignore transforms, so an endless spinner doesn't count as a change.
  const layout = [...document.querySelectorAll("body *")].map(e => [e.offsetLeft, e.offsetTop, e.offsetWidth, e.offsetHeight]);
  return {busy, state: JSON.stringify([location.href, scrollX, scrollY, layout])};
}"""


class FilmError(Exception):
    """Something the person filming has to know. Nothing in the project has changed."""


# ---------------------------------------------------------------- focus areas and the project

def picture_box(*rects: dict, pad: float = 0) -> ss2vid.Box:
    """The area around these page rectangles in picture pixels, with some space around it, cut to the window."""
    left = max(0, min(r["x"] for r in rects) - pad)
    top = max(0, min(r["y"] for r in rects) - pad)
    right = min(WINDOW[0], max(r["x"] + r["width"] for r in rects) + pad)
    bottom = min(WINDOW[1], max(r["y"] + r["height"] for r in rects) + pad)
    x, y = round(left * SCALE), round(top * SCALE)
    return ss2vid.Box(x, y, round(right * SCALE) - x, round(bottom * SCALE) - y)


def update_project(project: Path, taken: Path, boxes: Boxes) -> Boxes:
    """Put the pictures in ``taken`` into the project, and their focus areas into its demo.yaml.

    Returns the pictures that demo.yaml doesn't use, or all of them without a demo.yaml. Everything is prepared in a
    copy first, so FilmError means that nothing has changed.
    """
    project = project.resolve()
    for name in boxes:
        if not (taken / name).is_file():
            raise FilmError(f"{name} wasn't saved.")
        with Image.open(taken / name) as picture:
            if picture.size != PICTURE:
                raise FilmError(f"{name} is {picture.width} x {picture.height}. It must be {PICTURE[0]} x {PICTURE[1]}. "
                                "Don't change the window's size while filming.")

    # In the project's own folder, so that the finished files only have to be renamed.
    with tempfile.TemporaryDirectory(prefix=".new-", dir=project) as folder:
        new = Path(folder).resolve()
        for name in boxes:
            shutil.copyfile(taken / name, new / name)
        names, unused = list(boxes), dict(boxes)
        if (project / "demo.yaml").exists():
            shutil.copy2(project / "demo.yaml", new)
            names.append("demo.yaml")
            try:
                unused = _set_focus(ss2vid.load(new / "demo.yaml"), new, boxes)
            except (ss2vid.Ss2vidError, ValueError) as e:
                raise FilmError(f"demo.yaml can't be updated: {e}") from e
        _replace_all(new, project, names)
    return unused


def _set_focus(project: ss2vid.Project, folder: Path, boxes: Boxes) -> Boxes:
    unused = dict(boxes)
    for name, areas in boxes.items():
        scenes = [(number, scene) for number, scene in enumerate(project.scenes, start=1) if scene.image == folder / name]
        if scenes:
            del unused[name]
        if not scenes or not areas:
            continue
        if len(scenes) > 1:
            raise FilmError(f"Scenes {' and '.join(str(number) for number, _ in scenes)} of demo.yaml both use {name}. "
                            "Save the picture under a second name for one of them.")
        number, scene = scenes[0]
        if len(scene.steps) != len(areas):
            raise FilmError(f"Scene {number} of demo.yaml has {len(scene.steps)} step(s), but film.py has {len(areas)} "
                            f"focus area(s) for {name}. Change focus in film.py, or the steps in demo.yaml.")
        for n, (step, box) in enumerate(zip(scene.steps, areas), start=1):
            if box:
                project.set_effects(number, n, step.effects, box)
    project.save()
    return unused


def _replace_all(new: Path, project: Path, names: list[str]) -> None:
    """Move the new files into the project. If one can't be replaced, or on Ctrl+C, put the old ones back."""
    old = new / "old"
    old.mkdir()
    for name in names:
        if (project / name).exists():
            shutil.copy2(project / name, old / name)
    tried = []
    try:
        for name in names:
            tried.append(name)
            os.replace(new / name, project / name)
    except BaseException as e:
        for name in tried:
            with suppress(OSError):  # the file that couldn't be replaced is still the old one
                if (old / name).exists():
                    os.replace(old / name, project / name)
                else:
                    (project / name).unlink(missing_ok=True)
        if isinstance(e, OSError):
            raise FilmError(f"{project / tried[-1]} can't be replaced. It may be open in another program. "
                            "Close it and try again.") from e
        raise


# ---------------------------------------------------------------- the browser

@contextmanager
def open_browser(*, dark: bool = False, profile: Path | None = None, visible: bool = False) -> Iterator:
    """A page in the installed Edge or Chrome, with an empty profile or the one in the folder ``profile``."""
    try:
        from playwright.sync_api import Error, sync_playwright
    except ImportError:
        raise FilmError("Filming needs Playwright. Run: pip install playwright") from None
    look = {"color_scheme": "dark" if dark else "light"}
    if visible:
        look["no_viewport"] = True
    else:
        look.update(viewport={"width": WINDOW[0], "height": WINDOW[1]}, device_scale_factor=SCALE)
        for name in ("History", "History-journal", "Visited Links") if profile else ():
            with suppress(OSError):  # else links opened earlier have another colour in the pictures
                (profile / "Default" / name).unlink()
    with sync_playwright() as playwright:
        for channel in ("msedge", "chrome"):
            options = {"channel": channel, "headless": not visible}
            try:
                if profile:
                    context = playwright.chromium.launch_persistent_context(profile, **options, **look)
                else:
                    context = playwright.chromium.launch(**options).new_context(**look)
                break
            except Error as e:
                if profile and "is not found at" not in str(e):
                    raise FilmError("The browser with your sign-in can't be opened. If the sign-in window is still open, "
                                    f"close it and try again. ({_first_line(e)})") from e
        else:
            raise FilmError("Filming needs Microsoft Edge or Google Chrome.")
        try:
            yield context.pages[0] if context.pages else context.new_page()
        finally:
            with suppress(Error):  # the person may have closed it already
                context.close()


# ---------------------------------------------------------------- signing in

def profile_folder(project: Path, address: str) -> Path:
    """Where the sign-in for this project and app is kept, outside the project."""
    site = urlsplit(address)
    key = f"{project.resolve()}|{site.scheme}://{site.netloc}"
    return cache_dir() / "browser" / hashlib.sha256(key.encode()).hexdigest()[:16]


def make_profile(profile: Path) -> None:
    """Make the folder for a sign-in, which only this user may read."""
    profile.mkdir(parents=True, exist_ok=True)
    for folder in (profile.parent, profile):
        folder.chmod(0o700)


def save_cookies(context, profile: Path) -> None:
    """Keep the cookies that the browser would forget when it closes."""
    cookies = [cookie for cookie in context.cookies() if cookie["expires"] == -1]
    saved = profile / "session.json"
    saved.touch()
    saved.chmod(0o600)
    saved.write_text(json.dumps(cookies), encoding="utf-8")


def keep_cookies(context, profile: Path) -> None:
    """Save the cookies until the window is closed, because they can't be read after that."""
    while True:
        save_cookies(context, profile)
        pages = context.pages
        if not pages:
            return
        pages[0].wait_for_timeout(250)


def restore_cookies(context, profile: Path) -> None:
    saved = profile / "session.json"
    if saved.is_file():
        context.add_cookies(json.loads(saved.read_text(encoding="utf-8")))


def _sign_in(address: str, profile: Path) -> None:
    """Let the person sign in themselves, in a window they can see, until they close it."""
    make_profile(profile)
    with open_browser(profile=profile, visible=True) as page:
        from playwright.sync_api import Error
        context = page.context
        try:
            page.goto(address)
        except Error as e:
            raise FilmError(f"{address} can't be opened. Is the app running? ({_first_line(e)})") from e
        print("Sign in, then close the window.", flush=True)
        with suppress(Error):  # closing the window ends the loop
            keep_cookies(context, profile)
    print(f"The sign-in is kept in {profile}. Delete it with: python film.py --sign-out")


# ---------------------------------------------------------------- taking pictures

class Camera:
    """Takes the pictures. ``page`` is the ordinary Playwright page: use it to click, type and scroll."""

    def __init__(self, page, address: str, folder: Path):
        self.page, self.address, self.folder = page, address, folder
        self.boxes: Boxes = {}

    def open(self, path: str = "/") -> None:
        """Open a page of the app, or a full address, and wait until it's still."""
        from playwright.sync_api import Error
        url = path if "://" in path else f"{self.address.rstrip('/')}/{path.lstrip('/')}"
        try:
            response = self.page.goto(url)
        except Error as e:
            raise FilmError(f"{url} can't be opened. Is the app running? ({_first_line(e)})") from e
        if response and response.status >= 400:
            sign_in = f" {SIGN_IN}" if response.status in (401, 403) else ""
            raise FilmError(f"{url} answered with error {response.status}.{sign_in}")
        self.settle()

    def has_password_field(self) -> bool:
        return self.page.locator("input[type=password]:visible").count() > 0

    def settle(self, seconds: float = 15) -> None:
        """Wait until the page is still: loaded, drawn, and nothing moving except endless animations."""
        from playwright.sync_api import Error
        end, last, since = time.monotonic() + seconds, None, 0.0
        while time.monotonic() < end:
            try:
                look = self.page.evaluate(LOOK)
            except Error as e:
                if "context was destroyed" not in str(e) and "navigat" not in str(e):
                    raise
                look = {"busy": True, "state": None}  # another page is opening
            if look["busy"] or look["state"] != last:
                last, since = look["state"], time.monotonic()
            elif time.monotonic() - since >= STILL:
                return
            self.page.wait_for_timeout(100)
        raise FilmError(f"The page is still changing after {seconds:g} seconds. If that's intended, such as for a progress "
                        "bar, use shoot(..., wait=False).")

    def shoot(self, name: str, focus=None, *, wait: bool = True, pad: float = 8, password_fields: bool = False) -> None:
        """Take a picture of the window.

        ``focus`` has an entry for each step of the scene: a selector or locator, a list of them for the area around all
        of them, or None for a step to leave alone. Without ``focus``, only the picture is updated.
        ``pad`` is the space around each area. ``wait=False`` takes the picture at once. A page with a password field is
        refused, because it's usually the sign-in page, unless ``password_fields=True``.
        """
        if Path(name).name != name or not name.endswith(".png"):
            raise FilmError(f"{name} can't be used. Give the picture a plain name that ends in .png.")
        if name in self.boxes:
            raise FilmError(f"{name} is taken twice. Give each picture its own name.")
        if wait:
            self.settle()
        if not password_fields and self.has_password_field():
            raise FilmError(f"{name}: the page has a password field. {SIGN_IN} If the field belongs in the picture, use "
                            "shoot(..., password_fields=True).")
        entries = [] if focus is None else focus if isinstance(focus, (list, tuple)) else [focus]
        boxes = [None if entry is None else self._box(name, entry, pad) for entry in entries]
        self.page.screenshot(path=self.folder / name)
        self.boxes[name] = boxes
        print(f"  {name}", flush=True)

    def _box(self, name: str, entry, pad: float) -> ss2vid.Box:
        targets = entry if isinstance(entry, (list, tuple)) else [entry]
        if not targets:
            raise FilmError(f"{name}: a focus area is empty. Use None for a step without one.")
        box = picture_box(*(self._rect(name, target) for target in targets), pad=pad)
        if box.w <= 0 or box.h <= 0:
            raise FilmError(f"{name}: pad={pad:g} leaves nothing of {entry}. Use a larger pad.")
        return box

    def _rect(self, name: str, target) -> dict:
        locator = self.page.locator(target) if isinstance(target, str) else target
        found = locator.count()
        if not found:
            raise FilmError(f"{name}: {target} isn't on the page.")
        if found > 1:
            raise FilmError(f"{name}: {target} matches {found} things. Choose one, for example by adding >> nth=0.")
        rect = locator.bounding_box() if locator.is_visible() else None
        if not rect:
            raise FilmError(f"{name}: {target} is hidden.")
        if (rect["x"] >= WINDOW[0] or rect["y"] >= WINDOW[1] or rect["x"] + rect["width"] <= 0
                or rect["y"] + rect["height"] <= 0):
            raise FilmError(f"{name}: {target} is outside the window. Scroll to it first.")
        return rect


def _first_line(error: Exception) -> str:
    return (str(error).strip().splitlines() or [type(error).__name__])[0]


# ---------------------------------------------------------------- the command

def film(shots: Callable[[Camera], None], address: str, *, dark: bool = False,
         project: str | Path | None = None) -> None:
    """Take the pictures and update the project: by default, the folder above the one that holds film.py.

    ``film.py --sign-in`` opens a window to sign in to the app first, and ``--sign-out`` deletes that sign-in.
    ``--keep FOLDER`` saves the pictures there and leaves the project alone.
    """
    parser = argparse.ArgumentParser(description="Take the pictures of this video again.")
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--sign-in", action="store_true", help="open a window to sign in to the app, before filming")
    options.add_argument("--sign-out", action="store_true", help="delete the saved sign-in")
    options.add_argument("--keep", type=Path, metavar="FOLDER", help="save the pictures there, and leave the project alone")
    args = parser.parse_args()
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")  # older Windows consoles can't show every character
    project = Path(project or Path(shots.__code__.co_filename).resolve().parents[1]).resolve()
    profile = profile_folder(project, address)
    if args.sign_out:
        shutil.rmtree(profile, ignore_errors=True)
        if profile.exists():
            sys.exit(f"Error: {profile} can't be deleted. Close the sign-in window and try again.")
        print("The saved sign-in is deleted.")
        return
    try:
        if args.sign_in:
            _sign_in(address, profile)
            return
        unused = _film(shots, address, project, dark, profile if profile.is_dir() else None, args.keep)
    except FilmError as e:
        print(f"Error: {e}\nNothing has changed in {project}.", file=sys.stderr)
        sys.exit(1)
    for name, boxes in unused.items():
        for number, box in enumerate(boxes, start=1):
            if box:
                print(f"{name}, step {number}: focus: [{box.x}, {box.y}, {box.w}, {box.h}]")
    if args.keep:
        print(f"Done. The pictures are in {args.keep}. The project hasn't changed.")
    else:
        print(f"Done. The pictures are in {project}. Next, run ss2vid validate and ss2vid preview on its demo.yaml.")


def _film(shots: Callable[[Camera], None], address: str, project: Path, dark: bool,
          profile: Path | None, keep: Path | None) -> Boxes:
    if keep and (keep / "demo.yaml").exists():
        raise FilmError(f"{keep} is a video project, because it has a demo.yaml. Choose another folder for --keep.")
    if not keep and not project.is_dir():
        raise FilmError(f"The folder {project} doesn't exist. Create it, or use --keep FOLDER to only look around.")
    with tempfile.TemporaryDirectory(prefix="ss2vid-film-", ignore_cleanup_errors=True) as folder:
        with open_browser(dark=dark, profile=profile) as page:
            from playwright.sync_api import Error
            camera = Camera(page, address, Path(folder))
            if profile:
                restore_cookies(page.context, profile)
            print("Filming.", flush=True)
            try:
                shots(camera)
            except Error as e:
                last = list(camera.boxes)[-1] if camera.boxes else "the start"
                sign_in = ""
                with suppress(Error):  # the page may be gone
                    sign_in = f" {SIGN_IN}" if camera.has_password_field() else ""
                raise FilmError(f"Filming stopped after {last}: {_first_line(e)}{sign_in}") from e
        if keep:
            shutil.copytree(folder, keep, dirs_exist_ok=True)
            return camera.boxes
        return update_project(project, Path(folder), camera.boxes)
