import pytest

from ss2vid.models import Box, ConfigError, Project, Scene, Step
from ss2vid.timeline import Crossfade, build_timeline

FULL, NEAR = Box(0, 0, 3840, 2160), Box(600, 487.5, 2000, 1125)


def one_scene(steps, lengths, views):
    return build_timeline(Project([Scene(image="a.png", steps=steps)]), lengths, {1: views}, {1: FULL})


@pytest.fixture
def sample():
    project = Project([Scene(title="Hi", steps=[Step("a")]), Scene(image="a.png", steps=[Step("b"), Step("c")])])
    return build_timeline(project, {(1, 1): 2.0, (2, 1): 3.0, (2, 2): 1.0}, {2: [FULL, NEAR]}, {2: FULL})


def test_times(sample):
    got = [t for s in sample.spans for t in (s.start, s.speech_start, s.end)]
    assert got == pytest.approx([0, 0, 2.5, 3.0, 3.0, 6.5, 6.5, 7.3, 8.8])
    assert (sample.crossfades[0].start, sample.crossfades[0].end) == pytest.approx((2.5, 3.0))
    assert sample.duration == pytest.approx(8.8) and sample.frame_count == 264


def test_at_finds_the_right_part(sample):
    assert sample.at(0).scene == 1
    assert isinstance(sample.at(2.7), Crossfade)
    assert (sample.at(3.0).scene, sample.at(3.0).step) == (2, 1)
    assert sample.at(6.6).step == 2
    assert sample.at(99).step == 2


def test_silent_step_holds_three_seconds_after_moving():
    span = one_scene([Step()], {}, [NEAR]).spans[0]
    assert span.move_end == pytest.approx(0.8)
    assert span.end == span.speech_end == pytest.approx(3.8)


def test_no_movement_when_view_is_unchanged():
    second = one_scene([Step("a"), Step("b")], {(1, 1): 1, (1, 2): 1}, [NEAR, NEAR]).spans[1]
    assert second.move_end == second.start


def test_returning_to_the_full_view_is_a_movement():
    second = one_scene([Step("a"), Step("b")], {(1, 1): 1, (1, 2): 1}, [NEAR, FULL]).spans[1]
    assert second.move_end - second.start == pytest.approx(0.8)


def test_duration_sets_total_length():
    span = one_scene([Step("a", duration=6)], {(1, 1): 3}, [FULL]).spans[0]
    assert span.end - span.start == pytest.approx(6) and span.speech_end == pytest.approx(3)


def test_duration_may_use_up_the_pause():
    assert one_scene([Step("a", duration=3)], {(1, 1): 3}, [FULL]).duration == pytest.approx(3)


def test_duration_too_short_is_an_error():
    with pytest.raises(ConfigError, match="Scene 1, step 1") as e:
        one_scene([Step("a", duration=2)], {(1, 1): 3}, [FULL])
    assert e.value.issues[0].field == "duration"


def test_no_drift_over_200_steps():
    tl = one_scene([Step("a")] * 200, {(1, n): 1.234 for n in range(1, 201)}, [FULL] * 200)
    assert tl.duration == pytest.approx(200 * 1.734)
    assert tl.frame_count == round(tl.duration * 30)
