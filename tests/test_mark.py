from ss2vid.mark import focus_line, to_source_box
from ss2vid.models import Box


def test_mark_any_drag_direction():
    assert to_source_box((300, 200), (100, 100), 0.5, (3840, 2160)) == Box(200, 200, 400, 200)
    assert to_source_box((100, 100), (300, 200), 0.5, (3840, 2160)) == Box(200, 200, 400, 200)


def test_mark_stays_inside_image():
    assert to_source_box((-10, -10), (5000, 5000), 1.0, (800, 450)) == Box(0, 0, 800, 450)


def test_mark_gives_whole_numbers_ready_to_paste():
    box = to_source_box((10, 10), (100, 50), 0.37, (3840, 2160))
    assert focus_line(box) == "focus: [27, 27, 243, 108]"


def test_a_click_is_not_a_box():
    assert to_source_box((50, 50), (51, 50), 1.0, (800, 450)) is None
