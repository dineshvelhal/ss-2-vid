import numpy as np
import pytest
from PIL import Image

from ss2vid.draw import Renderer, load_image, plan_scenes
from ss2vid.framing import full_view, step_views
from ss2vid.models import Box, Logo, Project, Scene, Step, Style, Subtitle
from ss2vid.subtitles import build_cues
from ss2vid.timeline import build_timeline

SIZE = (640, 360)
ACCENT, BACKGROUND = (255, 0, 0), (0, 0, 80)
STYLE = Style(accent="#FF0000", background="#000050")
FOCUS = Box(400, 200, 240, 120)  # in a 1280x720 screenshot


def picture(tmp_path, colour="white", name="a.png", size=(1280, 720)):
    path = tmp_path / name
    Image.new("RGB", size, colour).save(path)
    return path


def checkerboard(tmp_path):
    cells = np.indices((720, 1280)).sum(axis=0) // 4 % 2 * 255
    path = tmp_path / "check.png"
    Image.fromarray(cells.astype("uint8")).convert("RGB").save(path)
    return path


def renderer(scenes, speech=2.0, **options):
    project = Project(scenes, size=SIZE, fps=10, style=STYLE, **options)
    plans = plan_scenes(project)
    views = {n: step_views(project.scenes[n - 1], plan, SIZE) for n, plan in plans.items()}
    lengths = {(i, j): speech for i, scene in enumerate(scenes, 1) for j, step in enumerate(scene.steps, 1) if step.say}
    timeline = build_timeline(project, lengths, views, {n: full_view(plan) for n, plan in plans.items()})
    return Renderer(project, timeline, build_cues(project, timeline))


def hidden(say="hi", focus=None, effects=(), **kw):
    return Step(say, focus, effects, Subtitle(visible=False), **kw)


def count(image, colour, tolerance=30):
    return int((np.abs(np.asarray(image).astype(int) - colour).max(axis=2) <= tolerance).sum())


# ---------------------------------------------------------------- loading

def test_transparent_png_uses_background(tmp_path):
    Image.new("RGBA", (40, 20), (255, 255, 255, 0)).save(tmp_path / "t.png")
    assert load_image(tmp_path / "t.png", "#000050").getpixel((5, 5)) == BACKGROUND


def test_palette_png_with_transparency(tmp_path):
    image = Image.new("P", (40, 20), 0)
    image.putpalette([255, 255, 255, 0, 200, 0])
    image.paste(1, (20, 0, 40, 20))
    image.save(tmp_path / "p.png", transparency=0)
    loaded = load_image(tmp_path / "p.png", "#000050")
    assert loaded.getpixel((5, 5)) == BACKGROUND and loaded.getpixel((30, 5)) == (0, 200, 0)


def test_rotated_jpeg_is_upright(tmp_path):
    exif = Image.Exif()
    exif[274] = 6
    Image.new("RGB", (100, 50)).save(tmp_path / "r.jpg", exif=exif)
    assert load_image(tmp_path / "r.jpg", "#000050").size == (50, 100)
    plans = plan_scenes(Project([Scene(image=tmp_path / "r.jpg")], size=SIZE))
    assert plans[1].stage_size == (178, 100)


# ---------------------------------------------------------------- scenes

def test_title_card_has_background_text_and_no_logo(tmp_path):
    logo = picture(tmp_path, (0, 255, 0), "logo.png", (100, 100))
    image = renderer([Scene(title="Hello", tagline="World", steps=[hidden()])], logo=Logo(logo)).frame(0)
    assert image.size == SIZE and image.getpixel((2, 2)) == BACKGROUND
    assert count(image, (0, 255, 0)) == 0 and count(image, (255, 255, 255)) > 100


def test_long_title_stays_inside_the_frame():
    image = np.asarray(renderer([Scene(title="Very long title " * 12, steps=[hidden()])]).frame(0)).astype(int)
    edge = np.concatenate([image[:8].reshape(-1, 3), image[-8:].reshape(-1, 3), image[:, :8].reshape(-1, 3)])
    assert np.abs(edge - BACKGROUND).max() == 0


def test_logo_stays_put_during_zoom(tmp_path):
    logo = picture(tmp_path, (0, 255, 0), "logo.png", (100, 100))
    r = renderer([Scene(image=picture(tmp_path), steps=[hidden(focus=FOCUS, effects=("zoom",))])], logo=Logo(logo))
    masks = [np.abs(np.asarray(r.frame(t)).astype(int) - (0, 255, 0)).max(axis=2) < 30 for t in (0, 0.4, 0.8)]
    assert masks[0].any() and (masks[0] == masks[1]).all() and (masks[1] == masks[2]).all()
    ys, xs = np.nonzero(masks[0])
    assert xs.min() > 320 and ys.max() < 180  # top right


def test_logo_is_at_most_8_percent(tmp_path):
    logo = picture(tmp_path, (0, 255, 0), "logo.png", (3000, 1000))
    image = renderer([Scene(image=picture(tmp_path), steps=[hidden()])], logo=Logo(logo)).frame(0)
    ys, xs = np.nonzero(np.abs(np.asarray(image).astype(int) - (0, 255, 0)).max(axis=2) < 30)
    assert 0 < np.ptp(xs) + 1 <= 640 * 0.08 and np.ptp(ys) + 1 <= 360 * 0.08


# ---------------------------------------------------------------- effects

def test_highlight_surrounds_focus(tmp_path):
    r = renderer([Scene(image=picture(tmp_path), steps=[hidden(focus=FOCUS, effects=("highlight",))])])
    image = r.frame(1.0)
    ys, xs = np.nonzero(np.abs(np.asarray(image).astype(int) - ACCENT).max(axis=2) < 60)
    # The focus is x 200-320 and y 100-160 on screen; the line sits just outside it.
    assert 193 <= xs.min() < 200 and 320 <= xs.max() < 327 and 93 <= ys.min() < 100 and 160 <= ys.max() < 167
    assert image.getpixel((260, 130)) == (255, 255, 255)


def test_blur_leaves_focus_sharp(tmp_path):
    path = checkerboard(tmp_path)
    plain = renderer([Scene(image=path, steps=[hidden()])]).frame(1.0)
    blurred = renderer([Scene(image=path, steps=[hidden(focus=FOCUS, effects=("blur",))])]).frame(1.0)
    inside, outside = (206, 106, 314, 154), (20, 20, 120, 80)
    assert (np.asarray(plain.crop(inside)) == np.asarray(blurred.crop(inside))).all()
    assert np.asarray(blurred.crop(outside)).std() < np.asarray(plain.crop(outside)).std() / 3


def test_effect_fades_in_after_movement(tmp_path):
    r = renderer([Scene(image=picture(tmp_path), steps=[hidden(focus=FOCUS, effects=("zoom", "highlight"))])])
    assert count(r.frame(0.8), ACCENT, 60) == 0
    assert count(r.frame(0.95), ACCENT, 60) == 0  # still faint
    assert count(r.frame(1.1), ACCENT, 60) > 100


def test_repeated_effect_does_not_flicker(tmp_path):
    step = hidden(focus=FOCUS, effects=("highlight",))
    r = renderer([Scene(image=picture(tmp_path), steps=[step, step])])
    second = r.timeline.spans[1].start
    assert r.state_key(second - 0.1) == r.state_key(second) == r.state_key(second + 0.1)


def test_previous_effect_fades_out(tmp_path):
    r = renderer([Scene(image=picture(tmp_path), steps=[hidden(focus=FOCUS, effects=("highlight",)), hidden()])])
    second = r.timeline.spans[1].start
    assert count(r.frame(second), ACCENT, 60) > 100 and count(r.frame(second + 0.3), ACCENT, 60) == 0


# ---------------------------------------------------------------- crossfade, subtitles, reuse

def test_crossfade_midpoint_is_an_even_mix(tmp_path):
    r = renderer([Scene(image=picture(tmp_path, "black", "b.png"), steps=[Step("hi")]),
                  Scene(image=picture(tmp_path), steps=[Step("hi")])])
    fade = r.timeline.crossfades[0]
    middle = np.asarray(r.frame((fade.start + fade.end) / 2))
    assert middle.min() >= 126 and middle.max() <= 129  # no subtitle in it either


def test_subtitle_is_shown_only_while_spoken(tmp_path):
    r = renderer([Scene(image=picture(tmp_path), steps=[Step("Hello there")])])
    bottom = (200, 290, 440, 350)
    assert np.asarray(r.frame(1.0).crop(bottom)).min() < 100
    assert np.asarray(r.frame(2.3).crop(bottom)).min() == 255


def test_state_key_reuses_still_pictures(tmp_path):
    r = renderer([Scene(image=picture(tmp_path), steps=[Step("Hello", FOCUS, ("zoom",))])])
    assert r.state_key(1.5) == r.state_key(2.0)
    assert r.state_key(0.3) != r.state_key(0.4)
    assert (np.asarray(r.frame(1.5)) == np.asarray(r.frame(2.0))).all()


def test_still_is_settled_with_subtitle(tmp_path):
    r = renderer([Scene(image=picture(tmp_path), steps=[Step("Hello", FOCUS, ("zoom", "highlight"))])])
    assert (np.asarray(r.still(1, 1)) == np.asarray(r.frame(1.5))).all()


def test_still_outline_marks_focus_without_effect(tmp_path):
    r = renderer([Scene(image=picture(tmp_path), steps=[hidden(focus=FOCUS)])])
    assert count(r.still(1, 1), ACCENT, 60) == 0
    assert count(r.still(1, 1, outline=True), ACCENT, 60) > 100


@pytest.mark.parametrize("focus, effects", [
    (Box(0, 0, 1280, 80), ("highlight",)),            # a top bar
    (Box(0, 0, 200, 720), ("zoom", "highlight")),     # a side panel
    (Box(1000, 600, 280, 120), ("highlight",)),       # a corner
])
def test_highlight_at_the_screen_edge_has_all_four_sides(tmp_path, focus, effects):
    r = renderer([Scene(image=picture(tmp_path), steps=[hidden(focus=focus, effects=effects)])])
    red = np.abs(np.asarray(r.frame(1.9)).astype(int) - ACCENT).max(axis=2) < 60
    ys, xs = np.nonzero(red)
    height, width = np.ptp(ys) + 1, np.ptp(xs) + 1
    assert height > focus.h / 2 - 12 and width > focus.w / 2 - 12  # half size on screen, at least
    for side in (red[:, xs.min():xs.min() + 3], red[:, xs.max() - 2:xs.max() + 1]):
        assert side.any(axis=1).sum() > height * 0.7
    for side in (red[ys.min():ys.min() + 3], red[ys.max() - 2:ys.max() + 1]):
        assert side.any(axis=0).sum() > width * 0.7
