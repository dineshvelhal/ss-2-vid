import pytest

from ss2vid.framing import FramePlan, blend_views, focus_view, full_view, plan_frame, step_views
from ss2vid.models import Box, Scene, Step

HD = (1920, 1080)


def test_exact_shape_is_untouched():
    assert plan_frame((3840, 2160), HD, []) == FramePlan((3840, 2160), (0, 0), False)


def test_small_mismatch_is_trimmed_evenly():
    assert plan_frame((1920, 1100), HD, []) == FramePlan((1920, 1080), (0, -10), False)


def test_slightly_wide_image_is_trimmed_at_the_sides():
    assert plan_frame((1960, 1080), HD, []) == FramePlan((1920, 1080), (-20, 0), False)


def test_trim_shifts_to_keep_focus():
    assert plan_frame((1920, 1100), HD, [Box(0, 0, 100, 50)]).offset == (0, 0)
    assert plan_frame((1920, 1100), HD, [Box(0, 1050, 100, 50)]).offset == (0, -20)


def test_large_mismatch_is_padded():
    plan = plan_frame((1920, 937), HD, [])
    assert plan.padded and plan.stage_size == (1920, 1080) and plan.offset == (0, 71)


def test_padded_when_trim_cannot_keep_every_focus():
    assert plan_frame((1920, 1100), HD, [Box(0, 0, 100, 50), Box(0, 1050, 100, 50)]).padded


def test_focus_fills_sixty_percent():
    plan = plan_frame((3840, 2160), HD, [])
    assert focus_view(plan, Box(1000, 1000, 1200, 100), HD) == (Box(600, 487.5, 2000, 1125), False)


def test_zoom_limit_and_edges():
    plan = plan_frame((3840, 2160), HD, [])
    assert focus_view(plan, Box(0, 0, 50, 50), HD) == (Box(0, 0, 1280, 720), True)


def test_view_accounts_for_padding():
    plan = plan_frame((1920, 937), HD, [])
    view, _ = focus_view(plan, Box(900, 400, 120, 100), HD)
    assert view.y + view.h / 2 == pytest.approx(400 + 50 + 71)


def test_view_never_exceeds_a_small_stage():
    plan = plan_frame((960, 540), HD, [])
    assert focus_view(plan, Box(10, 10, 20, 20), HD) == (Box(0, 0, 960, 540), True)


def test_blend_ends_are_exact_and_middle_is_halfway():
    a, b = Box(0, 0, 3840, 2160), Box(600, 487.5, 2000, 1125)
    assert blend_views(a, b, 0) == a and blend_views(a, b, 1) == b
    assert blend_views(a, b, 0.5).x == pytest.approx(300)
    assert blend_views(a, b, 0.1).x < 60  # starts gently


def test_only_zoom_steps_leave_the_full_view():
    plan = plan_frame((3840, 2160), HD, [])
    focus = Box(1000, 1000, 1200, 100)
    scene = Scene(steps=[Step(focus=focus, effects=("highlight",)), Step(focus=focus, effects=("zoom",)), Step()])
    assert step_views(scene, plan, HD) == [full_view(plan), focus_view(plan, focus, HD)[0], full_view(plan)]
