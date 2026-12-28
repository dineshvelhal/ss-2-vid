"""The sample's filming script, without filming. One test needs Playwright and a browser, and is skipped without them."""
import os
import sys
from pathlib import Path

import pytest
from PIL import Image
from ss2vid import Box

sys.path.insert(0, str(Path(__file__).parents[1] / "examples" / "demo-video" / "film"))
import film  # noqa: E402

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
    """A small sample with blank pictures, and new red pictures to put into it."""
    sample, taken = tmp_path / "sample", tmp_path / "taken"
    for folder, colour in ((sample, "white"), (taken, "red")):
        folder.mkdir()
        for name in BOXES:
            Image.new("RGB", FULL, colour).save(folder / name)
    (sample / "demo.yaml").write_text(CONFIG, encoding="utf-8")
    return sample, taken


def contents(folder):
    return {file.name: file.read_bytes() for file in folder.iterdir()}


def rect(x, y, width, height):
    return {"x": x, "y": y, "width": width, "height": height}


def test_picture_box_joins_pads_and_cuts():
    assert film.picture_box(rect(100, 50, 200, 100), rect(250, 100, 100, 100), pad=10) == Box(180, 80, 540, 340)
    assert film.picture_box(rect(1900, 1000, 100, 200)) == Box(3800, 2000, 40, 160)
    assert film.picture_box(rect(-5, -5, 20, 20)) == Box(0, 0, 30, 30)


def test_picture_box_uses_whole_numbers():
    assert film.picture_box(rect(10.3, 20.2, 30.2, 40.4)) == Box(21, 40, 60, 81)


def test_update_changes_only_pictures_and_focus(folders):
    sample, taken = folders
    film.update_sample(sample, taken, BOXES)
    expected = CONFIG
    for old, new in (("[1, 2, 30, 40]", "[100, 200, 300, 400]"), ("[5, 6, 70, 80]", "[10, 20, 500, 600]"),
                     ("[7, 8, 90, 100]", "[30, 40, 700, 800]")):
        expected = expected.replace(old, new)
    after = contents(sample)
    assert after.pop("demo.yaml").decode().replace("\r\n", "\n") == expected
    assert after == contents(taken)


def test_update_adds_a_picture_that_is_new(folders):
    sample, taken = folders
    (sample / "b.png").unlink()
    film.update_sample(sample, taken, BOXES)
    assert (sample / "b.png").read_bytes() == (taken / "b.png").read_bytes()


def test_update_leaves_a_picture_made_by_hand_alone(folders, monkeypatch):
    sample, taken = folders
    monkeypatch.setattr(film, "BY_HAND", {"b.png"})
    before = contents(sample)
    film.update_sample(sample, taken, {"a.png": BOXES["a.png"]})
    after = contents(sample)
    assert after["a.png"] == (taken / "a.png").read_bytes() and after["b.png"] == before["b.png"]
    assert after["demo.yaml"] == before["demo.yaml"].replace(b"[1, 2, 30, 40]", b"[100, 200, 300, 400]")


def test_every_picture_of_the_sample_is_filmed_or_made_by_hand():
    script = Path(film.__file__).read_text(encoding="utf-8")
    pictures = {scene.image.name for scene in film.ss2vid.load(film.SAMPLE / "demo.yaml").scenes if scene.image}
    assert {name for name in pictures if f'camera.shoot("{name}"' not in script} == film.BY_HAND


def small_picture(taken, boxes):
    Image.new("RGB", (1920, 1080)).save(taken / "b.png")


@pytest.mark.parametrize("spoil", [
    lambda taken, boxes: boxes.pop("b.png"),                               # in the config, but not filmed
    lambda taken, boxes: boxes["b.png"].pop(),                             # two steps, one area
    lambda taken, boxes: (boxes.update({"a.png": []}), boxes.update({"b.png": [*boxes["b.png"], Box(1, 1, 9, 9)]})),
    lambda taken, boxes: (taken / "b.png").unlink(),                       # the picture is missing
    small_picture,
])
def test_update_refuses_and_changes_nothing(folders, spoil):
    sample, taken = folders
    boxes = {name: list(areas) for name, areas in BOXES.items()}
    spoil(taken, boxes)
    before = contents(sample)
    with pytest.raises(film.FilmError, match=r"[ab]\.png"):
        film.update_sample(sample, taken, boxes)
    assert contents(sample) == before


def test_update_refuses_a_picture_the_config_does_not_use(folders):
    sample, taken = folders
    Image.new("RGB", FULL).save(taken / "c.png")
    before = contents(sample)
    with pytest.raises(film.FilmError, match=r"c\.png"):
        film.update_sample(sample, taken, {**BOXES, "c.png": [Box(1, 1, 9, 9)]})
    assert contents(sample) == before


@pytest.mark.parametrize("problem", [PermissionError("in use"), KeyboardInterrupt()])
def test_update_puts_everything_back_if_a_file_cannot_be_replaced(folders, monkeypatch, problem):
    sample, taken = folders
    (sample / "a.png").unlink()  # a picture that is new has to go again
    before, replace = contents(sample), os.replace

    def fail_on_config(source, target):
        if Path(target) == sample / "demo.yaml":
            raise problem
        replace(source, target)
    monkeypatch.setattr(os, "replace", fail_on_config)
    expected = film.FilmError if isinstance(problem, OSError) else KeyboardInterrupt
    with pytest.raises(expected, match=r"demo\.yaml" if expected is film.FilmError else None):
        film.update_sample(sample, taken, BOXES)
    assert contents(sample) == before


@pytest.mark.skipif(sys.platform != "win32", reason="only Windows locks open files")
def test_update_names_a_file_that_is_open_elsewhere(folders):
    sample, taken = folders
    before = contents(sample)
    with open(sample / "b.png", "rb"), pytest.raises(film.FilmError, match=r"b\.png.*open in another program"):
        film.update_sample(sample, taken, BOXES)
    assert contents(sample) == before


def test_waiting_stops_as_soon_as_the_app_shows_an_error(tmp_path):
    pytest.importorskip("playwright")
    try:
        with film.open_browser() as page:
            page.set_default_timeout(5000)
            camera = film.Camera(page, "", tmp_path)
            page.set_content("<p>Drawing the pictures...</p>")
            camera.wait_for_text("Drawing the pictures", 5)
            page.set_content('<div data-testid="stAlertContentError">The voice is not downloaded.</div>')
            for wait in (lambda: camera.wait_for_text("The video is ready", 5), lambda: camera.wait_for_progress(40, 5)):
                with pytest.raises(film.FilmError, match="The voice is not downloaded"):
                    wait()
    except film.FilmError as e:
        if "browser" not in str(e).lower() and "Edge" not in str(e):
            raise
        pytest.skip(str(e))


@pytest.mark.parametrize("shown, message", [
    ('<div data-testid="stAlertContentError"><span data-testid="stAlertDynamicIcon">dangerous</span>'
     '<div data-testid="stMarkdownContainer"><p>The voice is not downloaded.</p></div></div>', "The voice is not downloaded."),
    ('<div data-testid="stException"><div data-testid="stAlertContentError"><div data-testid="stExceptionMessage">'
     'ValueError: Broken</div><button>Copy</button></div></div>', "ValueError: Broken"),
    ('<div data-testid="stAlertContentError">Something else</div>', "Something else"),
])
def test_an_app_error_is_quoted_without_its_icon_or_buttons(tmp_path, shown, message):
    pytest.importorskip("playwright")
    try:
        with film.open_browser() as page:
            page.set_content(shown)
            with pytest.raises(film.FilmError) as error:
                film.Camera(page, "", tmp_path).check()
            assert str(error.value) == f"The app shows an error: {message}"
    except film.FilmError as e:
        if "browser" not in str(e).lower() and "Edge" not in str(e):
            raise
        pytest.skip(str(e))
