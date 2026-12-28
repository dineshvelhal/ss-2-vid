"""The assistant skill's filming helper. The browser tests are skipped without Playwright and Edge or Chrome."""
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from PIL import Image
from ss2vid import Box

SCRIPTS = Path(__file__).parents[1] / "skills" / "ss2vid" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import camera  # noqa: E402

FULL = (3840, 2160)
CONFIG = """\
# my notes
voice: { engine: silent }
scenes:
  - title: "Hello"
    say: "Welcome."
  - image: a.png          # the first page
    say: "One."
    focus: [1, 2, 30, 40]
    effect: highlight
  - image: mine.png
    say: "Taken by hand."
  - image: b.png
    steps:
      - say: "Two."
        focus: [5, 6, 70, 80]
        effect: [zoom, highlight]
      - say: "Three."
        focus: [7, 8, 90, 100]
        effect: [blur, highlight]
"""
BOXES = {"a.png": [Box(100, 200, 300, 400)], "b.png": [Box(10, 20, 500, 600), Box(30, 40, 700, 800)]}


@pytest.fixture
def folders(tmp_path):
    """A video project with blank pictures, and new red pictures to put into it."""
    project, taken = tmp_path / "project", tmp_path / "taken"
    for folder, colour, names in ((project, "white", [*BOXES, "mine.png"]), (taken, "red", BOXES)):
        folder.mkdir()
        for name in names:
            Image.new("RGB", FULL, colour).save(folder / name)
    (project / "demo.yaml").write_text(CONFIG, encoding="utf-8")
    return project, taken


def contents(folder):
    return {file.name: file.read_bytes() for file in folder.iterdir()}


def config(project):
    return (project / "demo.yaml").read_text(encoding="utf-8")


def rect(x, y, width, height):
    return {"x": x, "y": y, "width": width, "height": height}


# ---------------------------------------------------------------- focus areas and the project

def test_picture_box_joins_pads_and_cuts():
    assert camera.picture_box(rect(100, 50, 200, 100), rect(250, 100, 100, 100), pad=10) == Box(180, 80, 540, 340)
    assert camera.picture_box(rect(1900, 1000, 100, 200)) == Box(3800, 2000, 40, 160)
    assert camera.picture_box(rect(-5, -5, 20, 20)) == Box(0, 0, 30, 30)


def test_update_changes_only_pictures_and_focus(folders):
    project, taken = folders
    mine = (project / "mine.png").read_bytes()
    assert camera.update_project(project, taken, BOXES) == {}
    expected = CONFIG
    for old, new in (("[1, 2, 30, 40]", "[100, 200, 300, 400]"), ("[5, 6, 70, 80]", "[10, 20, 500, 600]"),
                     ("[7, 8, 90, 100]", "[30, 40, 700, 800]")):
        expected = expected.replace(old, new)
    assert config(project) == expected
    after = contents(project)
    assert after.pop("mine.png") == mine
    del after["demo.yaml"]
    assert after == contents(taken)


def test_without_a_config_pictures_are_saved(folders):
    project, taken = folders
    for file in project.iterdir():
        file.unlink()
    assert camera.update_project(project, taken, BOXES) == BOXES
    assert contents(project) == contents(taken)


def test_a_new_picture_is_saved_and_returned(folders):
    project, taken = folders
    Image.new("RGB", FULL).save(taken / "c.png")
    assert camera.update_project(project, taken, {**BOXES, "c.png": [Box(1, 1, 9, 9)]}) == {"c.png": [Box(1, 1, 9, 9)]}
    assert (project / "c.png").read_bytes() == (taken / "c.png").read_bytes()


def test_none_leaves_a_step_alone(folders):
    project, taken = folders
    camera.update_project(project, taken, {"b.png": [None, Box(30, 40, 700, 800)]})
    assert config(project) == CONFIG.replace("[7, 8, 90, 100]", "[30, 40, 700, 800]")


def test_no_focus_updates_only_the_picture(folders):
    project, taken = folders
    assert camera.update_project(project, taken, {"b.png": []}) == {}
    assert config(project) == CONFIG
    assert (project / "b.png").read_bytes() == (taken / "b.png").read_bytes()


def test_a_step_without_an_effect_gets_no_effect(folders):
    project, taken = folders
    text = 'scenes:\n  - image: a.png\n    say: "One."\n'
    (project / "demo.yaml").write_text(text, encoding="utf-8")
    camera.update_project(project, taken, {"a.png": BOXES["a.png"]})
    assert "focus: [100, 200, 300, 400]" in config(project)
    assert "effect" not in config(project)


def _one_area_for_two_steps(project, taken, boxes):
    boxes["b.png"].pop()


def _wrong_size(project, taken, boxes):
    Image.new("RGB", (1920, 1080)).save(taken / "b.png")


def _missing_picture(project, taken, boxes):
    (taken / "b.png").unlink()


def _used_twice(project, taken, boxes):
    (project / "demo.yaml").write_text(CONFIG + "  - image: a.png\n", encoding="utf-8")


def _unknown_setting(project, taken, boxes):
    (project / "demo.yaml").write_text(CONFIG + "colour: red\n", encoding="utf-8")


@pytest.mark.parametrize("spoil, named", [
    (_one_area_for_two_steps, r"b\.png.*Change focus in film\.py, or the steps in demo\.yaml\."), (_wrong_size, r"b\.png"),
    (_missing_picture, r"b\.png"), (_used_twice, r"a\.png.*second name"), (_unknown_setting, r"demo\.yaml.*colour")])
def test_refuses_and_changes_nothing(folders, spoil, named):
    project, taken = folders
    boxes = {name: list(areas) for name, areas in BOXES.items()}
    spoil(project, taken, boxes)
    before = contents(project)
    with pytest.raises(camera.FilmError, match=named):
        camera.update_project(project, taken, boxes)
    assert contents(project) == before


@pytest.mark.parametrize("problem", [PermissionError("in use"), KeyboardInterrupt()])
def test_puts_everything_back_if_a_file_cannot_be_replaced(folders, monkeypatch, problem):
    project, taken = folders
    (project / "a.png").unlink()  # a picture that is new has to go again
    before, replace = contents(project), os.replace

    def fail_on_config(source, target):
        if Path(target) == project / "demo.yaml":
            raise problem
        replace(source, target)
    monkeypatch.setattr(os, "replace", fail_on_config)
    expected = camera.FilmError if isinstance(problem, OSError) else KeyboardInterrupt
    with pytest.raises(expected, match=r"demo\.yaml" if expected is camera.FilmError else None):
        camera.update_project(project, taken, BOXES)
    assert contents(project) == before


# ---------------------------------------------------------------- filming

HOME = """<!doctype html><title>Shop</title><style>body { margin: 0; height: 4000px } div { position: absolute }</style>
<div id="sales" style="left: 100px; top: 200px; width: 300px; height: 100px">Sales</div>
<div id="hidden" style="display: none">Hidden</div>
<div id="below" style="top: 3000px">Below</div>
<div class="row" style="left: 500px; top: 400px; width: 100px; height: 50px">1</div>
<div class="row" style="left: 500px; top: 500px; width: 100px; height: 50px">2</div>
<div class="row" style="left: 500px; top: 600px; width: 100px; height: 50px">3</div>
"""
PAGES = {
    "/": HOME,
    "/slow": HOME + """<script>setTimeout(() => {
        document.body.insertAdjacentHTML("beforeend", '<div id="late">Late</div>');
        document.getElementById("sales").style.top = "300px"; }, 700)</script>""",
    "/spinner": HOME + """<style>@keyframes turn { to { transform: rotate(1turn) } }
        #sales { animation: turn 1s linear infinite }</style>""",
    "/restless": HOME + """<script>let n = 0; setInterval(() => {
        document.getElementById("sales").style.width = `${300 + n++ % 50}px` }, 50)</script>""",
}

PAGES["/links"] = """<style>body { margin: 0 } a { display: block; height: 100px; background-color: blue }
    a:visited { background-color: red }</style><a href="/">Shop</a>"""
PAGES["/enter"] = "<p>You are signed in</p>"
WELCOME, SIGN_IN = "<p>Welcome</p>", '<form><input type="password" aria-label="Password"></form>'


class Shop(BaseHTTPRequestHandler):
    def do_GET(self):
        signed_in = "sid=1" in self.headers.get("Cookie", "")
        body = (WELCOME if signed_in else SIGN_IN) if self.path == "/private" else PAGES.get(self.path)
        self.send_response(200 if body else 401 if self.path == "/refused" else 404)
        if self.path == "/enter":
            self.send_header("Set-Cookie", "sid=1; Path=/")  # lasts until the browser closes
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write((body or "Nothing here").encode())

    def log_message(self, *args):
        pass


@contextmanager
def serve():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Shop)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()


@pytest.fixture(scope="module")
def shop():
    with serve() as address:
        yield address


@contextmanager
def browser(**options):
    """A page, or skip the test when there is no Playwright or browser."""
    pytest.importorskip("playwright")
    try:
        with camera.open_browser(**options) as page:
            page.set_default_timeout(5000)
            yield page
    except camera.FilmError as e:
        if "Filming needs" not in str(e):
            raise
        pytest.skip(str(e))


@pytest.fixture
def cam(shop, tmp_path):
    with browser() as page:
        yield camera.Camera(page, shop, tmp_path)


SALES = Box(200, 400, 600, 200)


def test_picture_and_focus(cam, tmp_path):
    cam.open()
    cam.shoot("a.png", focus=["#sales"], pad=0)
    with Image.open(tmp_path / "a.png") as picture:
        assert picture.size == FULL
    assert cam.boxes == {"a.png": [SALES]}


def test_focus_forms(cam):
    cam.open("/")
    forms = {"text.png": "#sales", "none.png": ["#sales", None], "both.png": [["#sales", ".row >> nth=0"]],
             "locator.png": [cam.page.locator("#sales")], "one-locator.png": cam.page.locator("#sales"), "no.png": None}
    for name, focus in forms.items():
        cam.shoot(name, focus=focus, pad=0)
    assert cam.boxes == {"text.png": [SALES], "none.png": [SALES, None], "both.png": [Box(200, 400, 1000, 500)],
                         "locator.png": [SALES], "one-locator.png": [SALES], "no.png": []}


def test_waits_for_the_page_to_settle(cam):
    cam.open("/slow")
    cam.shoot("a.png", focus=["#sales"], pad=0)
    assert cam.boxes["a.png"] == [Box(200, 600, 600, 200)]


def test_waits_through_a_click_that_opens_a_page(cam):
    cam.open("/")
    cam.page.evaluate("setTimeout(() => location.href = '/slow', 200)")
    cam.settle()
    cam.shoot("a.png", focus=["#late"])


def test_an_endless_animation_does_not_block(cam):
    start = time.monotonic()
    cam.open("/spinner")
    cam.shoot("a.png")
    assert time.monotonic() - start < 5


def test_a_restless_page_stops_with_advice(cam):
    cam.page.goto(cam.address + "/restless")
    with pytest.raises(camera.FilmError, match="wait=False"):
        cam.settle(seconds=2)
    cam.shoot("a.png", wait=False)
    assert "a.png" in cam.boxes


@pytest.mark.parametrize("focus, problem", [("#nothing", "isn't on the page"), ("#hidden", "is hidden"),
                                            ("#below", "outside the window.*[Ss]croll"), (".row", "matches 3 things"),
                                            ([[]], "empty")])
def test_focus_problems_are_named(cam, focus, problem):
    cam.open()
    with pytest.raises(camera.FilmError, match=f"a\\.png.*{problem}"):
        cam.shoot("a.png", focus=focus)


def test_a_negative_pad_can_not_swallow_the_area(cam):
    cam.open()
    cam.shoot("a.png", focus=".row >> nth=0", pad=-8)
    with pytest.raises(camera.FilmError, match=r"b\.png: .*pad"):
        cam.shoot("b.png", focus=[".row >> nth=0"], pad=-25)


def test_bad_names(cam):
    cam.open()
    cam.shoot("a.png")
    for name in ("a.jpg", "sub/a.png", "a.png"):
        with pytest.raises(camera.FilmError, match=name):
            cam.shoot(name)


def test_open_explains_a_dead_app_and_an_error_page(cam):
    with pytest.raises(camera.FilmError, match="404"):
        cam.open("/missing")
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    with pytest.raises(camera.FilmError, match=r"Is the app running\?"):
        cam.open(f"http://127.0.0.1:{port}/")


FILM = """\
from camera import film

def shots(camera):
    camera.open("/")
    camera.shoot("01-home.png", focus=["#sales"], pad=0)
    {extra}

film(shots, address="{address}")
"""


@pytest.fixture
def video(tmp_path):
    """An empty project with a film folder, in a path with a space."""
    pytest.importorskip("playwright")
    project = tmp_path / "my videos" / "one"
    (project / "film").mkdir(parents=True)
    shutil.copy(SCRIPTS / "camera.py", project / "film")
    return project


def run_film(project, address, extra="pass", *options):
    script = project / "film" / "film.py"
    script.write_text(FILM.format(address=address, extra=extra), encoding="utf-8")
    result = subprocess.run([sys.executable, str(script), *options], cwd=project.anchor, capture_output=True, text=True,
                            timeout=120)
    if "Filming needs" in result.stderr:
        pytest.skip(result.stderr)
    return result


def test_film_saves_updates_and_reports(video, shop):
    result = run_film(video, shop)
    assert result.returncode == 0, result.stderr
    assert "focus: [200, 400, 600, 200]" in result.stdout
    assert (video / "01-home.png").is_file()
    text = 'scenes:\n  - image: 01-home.png\n    say: "Mine."\n    focus: [1, 2, 3, 4]\n    effect: zoom\n'
    (video / "demo.yaml").write_text(text, encoding="utf-8")
    result = run_film(video, shop)
    assert result.returncode == 0, result.stderr
    assert config(video) == text.replace("[1, 2, 3, 4]", "[200, 400, 600, 200]")
    assert {path.name for path in video.iterdir()} == {"film", "01-home.png", "demo.yaml"}


def test_film_changes_nothing_when_a_shot_fails(video, shop):
    (video / "01-home.png").write_bytes(b"old")
    result = run_film(video, shop, "camera.page.set_default_timeout(1000); camera.page.click('#missing')")
    assert result.returncode == 1
    assert "Traceback" not in result.stderr
    assert "stopped after 01-home.png" in result.stderr and "Nothing has changed" in result.stderr
    assert (video / "01-home.png").read_bytes() == b"old"
    assert {path.name for path in video.iterdir()} == {"film", "01-home.png"}


# ---------------------------------------------------------------- signing in

def test_profile_is_outside_the_project_and_separate(temp_cache, tmp_path):
    one = camera.profile_folder(tmp_path / "one", "http://localhost:3000")
    assert one.parent == temp_cache / "browser"
    assert one == camera.profile_folder(tmp_path / "one", "http://localhost:3000/shop")
    assert one != camera.profile_folder(tmp_path / "one", "http://localhost:4000")
    assert one != camera.profile_folder(tmp_path / "two", "http://localhost:3000")


def test_a_session_sign_in_survives_closing_the_browser(temp_cache, shop, tmp_path):
    profile = camera.profile_folder(tmp_path, shop)
    with browser(profile=profile) as page:
        page.goto(f"{shop}/enter")
        camera.save_cookies(page.context, profile)
    with browser(profile=profile) as page:
        camera.restore_cookies(page.context, profile)
        page.goto(f"{shop}/private")
        assert page.get_by_text("Welcome").is_visible()
        assert page.evaluate("[innerWidth, innerHeight, devicePixelRatio]") == [1920, 1080, 2]


def test_a_sign_in_page_is_not_filmed_by_accident(cam, tmp_path):
    """However it was reached: by address, or by a click after the sign-in expired."""
    cam.open("/private")
    with pytest.raises(camera.FilmError, match=r"a\.png.*--sign-in.*password_fields=True"):
        cam.shoot("a.png")
    cam.open("/")
    cam.page.evaluate("location.href = '/private'")
    with pytest.raises(camera.FilmError, match="--sign-in"):
        cam.shoot("a.png")
    assert not (tmp_path / "a.png").exists()


def test_a_page_with_a_password_field_can_be_filmed_on_purpose(cam):
    cam.open("/private")
    cam.shoot("a.png", focus="input", password_fields=True)


def test_a_refused_page_mentions_the_sign_in(cam):
    with pytest.raises(camera.FilmError, match="401.*--sign-in"):
        cam.open("/refused")


def test_waiting_for_a_private_page_mentions_the_sign_in(video, shop):
    result = run_film(video, shop, "camera.open('/private'); camera.page.get_by_text('Welcome').wait_for(timeout=1000)")
    assert result.returncode == 1 and "--sign-in" in result.stderr


def test_the_sign_in_is_private(tmp_path, monkeypatch):
    """Other people on the same computer must not be able to read it. Windows does this for the user's folder."""
    modes, chmod = {}, Path.chmod
    monkeypatch.setattr(Path, "chmod", lambda self, mode, **k: (modes.__setitem__(self.name, mode), chmod(self, mode, **k))[1])

    class Context:
        def cookies(self):
            return [{"name": "sid", "expires": -1}]
    profile = tmp_path / "browser" / "abc"
    camera.make_profile(profile)
    camera.save_cookies(Context(), profile)
    assert modes == {"browser": 0o700, "abc": 0o700, "session.json": 0o600}
    if sys.platform != "win32":
        assert (profile / "session.json").stat().st_mode & 0o777 == 0o600


def test_closing_the_window_while_cookies_are_saved(tmp_path):
    class Context:
        pages = ["the last page"]

        def cookies(self):
            self.pages = []
            return []
    camera.keep_cookies(Context(), tmp_path)


def test_film_uses_the_saved_sign_in(temp_cache, shop, video):
    profile = camera.profile_folder(video, shop)
    with browser(profile=profile) as page:
        page.goto(f"{shop}/enter")
        camera.save_cookies(page.context, profile)
    result = run_film(video, shop, "camera.open('/private'); camera.shoot('02.png', focus=['text=Welcome'])")
    assert result.returncode == 0, result.stderr
    assert "sid" not in result.stdout + result.stderr


def test_sign_out_deletes_the_profile(temp_cache, shop, video):
    profile = camera.profile_folder(video, shop)
    profile.mkdir(parents=True)
    (profile / "session.json").write_text("[]")
    for _ in range(2):  # the second time there is nothing to delete
        result = run_film(video, shop, "pass", "--sign-out")
        assert result.returncode == 0, result.stderr
        assert not profile.exists()
    assert {path.name for path in video.iterdir()} == {"film"}


# ---------------------------------------------------------------- looking around first

def test_keep_leaves_the_project_alone(video, shop, tmp_path):
    before, keep = sorted(video.rglob("*")), tmp_path / "look"
    for _ in range(2):  # looking again replaces the pictures
        result = run_film(video, shop, "pass", "--keep", str(keep))
        assert result.returncode == 0, result.stderr
        assert "focus: [200, 400, 600, 200]" in result.stdout
    assert {path.name for path in keep.iterdir()} == {"01-home.png"}
    assert [path for path in sorted(video.rglob("*")) if "__pycache__" not in path.parts] == before + [video / "film" / "film.py"]


def test_keep_refuses_a_video_project(video, shop):
    (video / "demo.yaml").write_text(CONFIG, encoding="utf-8")
    result = run_film(video, shop, "pass", "--keep", str(video))
    assert result.returncode == 1 and "demo.yaml" in result.stderr
    assert not (video / "01-home.png").exists()


def test_a_script_elsewhere_can_name_the_project(temp_cache, video, shop, tmp_path):
    """So that looking around uses the same sign-in as filming, even before the project exists."""
    project = tmp_path / "not made yet"
    profile = camera.profile_folder(project, shop)
    with browser(profile=profile) as page:
        page.goto(f"{shop}/enter")
        camera.save_cookies(page.context, profile)
    script = video / "film" / "look.py"
    script.write_text(f"""from camera import film
def look(camera):
    camera.open("/private")
    camera.shoot("a.png", focus="text=Welcome")
film(look, {shop!r}, project={str(project)!r})
""", encoding="utf-8")
    result = subprocess.run([sys.executable, str(script), "--keep", str(tmp_path / "look")], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "look" / "a.png").is_file() and not project.exists()


def test_links_visited_earlier_look_new(shop, tmp_path):
    """Looking around or signing in first must not colour the links in the pictures."""
    profile, colours = tmp_path / "profile", []
    for _ in range(2):
        with browser(profile=profile) as page:
            page.goto(f"{shop}/links")
            page.screenshot(path=tmp_path / "links.png")
            with Image.open(tmp_path / "links.png") as picture:
                colours.append(picture.convert("RGB").getpixel((20, 20)))
            page.click("a")
            page.get_by_text("Sales").wait_for()
            page.wait_for_timeout(1500)  # the browser writes its history a little later
    assert colours[0] == colours[1]


def test_a_missing_project_is_explained_before_filming(video, shop, tmp_path):
    script = video / "film" / "look.py"
    script.write_text(f"from camera import film\nfilm(lambda c: 1 / 0, {shop!r}, project={str(tmp_path / 'none')!r})\n",
                      encoding="utf-8")
    result = subprocess.run([sys.executable, str(script)], capture_output=True, text=True)
    assert result.returncode == 1 and "Traceback" not in result.stderr
    assert "doesn't exist" in result.stderr and "--keep" in result.stderr
