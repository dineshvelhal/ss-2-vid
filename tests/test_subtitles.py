import pytest

from ss2vid.models import Box, Project, Scene, Step, Style, Subtitle
from ss2vid.subtitles import Cue, build_cues, choose_position, load_font, panel_box, split_text, step_parts, write_srt
from ss2vid.timeline import build_timeline

HD = (1920, 1080)
FULL = Box(0, 0, 1920, 1080)
LONG = " ".join(f"word{n}" for n in range(60))


@pytest.fixture
def font():
    return load_font(Style(), 40)


def cues_for(*steps, length=6.0):
    project = Project([Scene(image="a.png", steps=list(steps))])
    lengths = {(1, n): length for n, s in enumerate(steps, start=1) if s.say}
    timeline = build_timeline(project, lengths, {1: [FULL] * len(steps)}, {1: FULL})
    return build_cues(project, timeline), timeline


def test_parts_fit_two_lines_and_width(font):
    parts = split_text(LONG, font, 1536)
    assert len(parts) > 1
    for part in parts:
        lines = part.split("\n")
        assert len(lines) <= 2 and all(font.getlength(line) <= 1536 for line in lines)
    assert " ".join(parts).split() == LONG.split()


def test_long_unbroken_word_is_split(font):
    url = "https://example.com/" + "abcdefghij" * 28
    parts = split_text(url, font, 1536)
    lines = "\n".join(parts).split("\n")
    assert all(font.getlength(line) <= 1536 for line in lines) and "".join(lines) == url


def test_parts_share_time_by_characters():
    cues, timeline = cues_for(Step(LONG))
    span = timeline.spans[0]
    assert len(cues) > 1
    assert cues[0].start == span.speech_start and cues[-1].end == pytest.approx(span.speech_end)
    assert all(a.end == b.start for a, b in zip(cues, cues[1:]))
    rates = [(c.end - c.start) / len(c.text) for c in cues]
    assert max(rates) == pytest.approx(min(rates))


def test_hidden_subtitle_has_no_cue():
    assert cues_for(Step("Hello", subtitle=Subtitle(visible=False)))[0] == []


def test_subtitle_text_overrides_say():
    assert cues_for(Step("Spoken", subtitle=Subtitle("Shown")))[0][0].text == "Shown"


def test_step_without_text_has_no_cue():
    assert cues_for(Step())[0] == []


def test_silent_step_can_show_text():
    (cue,), timeline = cues_for(Step(subtitle=Subtitle("Shown")))
    assert (cue.start, cue.end) == (0, timeline.duration)


def test_auto_moves_to_top_when_bottom_covers_focus(font):
    assert choose_position(Subtitle(), ["Hello"], Box(600, 950, 700, 100), font, HD) == ("top", False)


def test_auto_stays_at_bottom_when_nothing_is_covered(font):
    assert choose_position(Subtitle(), ["Hello"], Box(0, 0, 200, 100), font, HD) == ("bottom", False)
    assert choose_position(Subtitle(), ["Hello"], None, font, HD) == ("bottom", False)


def test_auto_stays_at_bottom_when_both_cover(font):
    assert choose_position(Subtitle(), ["Hello"], FULL, font, HD) == ("bottom", True)


def test_explicit_position_is_respected(font):
    assert choose_position(Subtitle(position="bottom"), ["Hello"], Box(600, 950, 700, 100), font, HD) == ("bottom", True)


def test_any_part_covering_the_focus_counts(font):
    wide = "a much longer second part that reaches the edges of the frame"
    assert choose_position(Subtitle(), ["Hi", wide], Box(500, 980, 40, 20), font, HD) == ("top", False)


def test_panel_stays_inside_the_frame(font):
    for part in split_text(LONG, font, 1536):
        for position in ("top", "bottom"):
            box = panel_box(part, font, HD, position)
            assert box.x >= 0 and box.y >= 0 and box.x + box.w <= 1920 and box.y + box.h <= 1080


def test_srt_format_and_unicode(tmp_path):
    path = tmp_path / "a.srt"
    write_srt([Cue(0, 1.5, "Café 🎬", 1, 1), Cue(3661.0005, 3662.25, "x", 1, 2)], path)
    assert path.read_bytes().decode("utf-8") == ("1\n00:00:00,000 --> 00:00:01,500\nCafé 🎬\n\n"
                                                 "2\n01:01:01,000 --> 01:01:02,250\nx\n\n")


def test_panel_leaves_room_for_the_widest_logo(font):
    step = Step("m" * 400)
    widest = max(panel_box(p, font, HD, "bottom").w for p in step_parts(step, font, HD))
    assert (1920 - widest) / 2 >= 1920 * 0.08 + 32


def test_two_lines_are_balanced(font):
    (part,) = split_text("Everything runs on your own computer, so your screenshots and words stay private.", font, 1488)
    first, second = part.split("\n")
    assert min(font.getlength(first), font.getlength(second)) > 0.7 * max(font.getlength(first), font.getlength(second))
