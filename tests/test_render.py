import os
import re
import sys
import threading
import traceback

import pytest
from media import probe
from PIL import Image

import ss2vid
from ss2vid.models import (Box, ConfigError, Project, RenderCancelled, Scene, Ss2vidError, Step, Voice)


@pytest.fixture
def sample(tmp_path):
    def make(folder="project", engine="silent", say="Second line"):
        base = tmp_path / folder
        base.mkdir(exist_ok=True)
        Image.new("RGB", (1280, 720), "white").save(base / "a.png")
        return Project([Scene(title="Hi", steps=[Step("Hello")]),
                        Scene(image=base / "a.png", steps=[
                            Step("First", Box(400, 200, 240, 120), ("highlight",)),
                            Step(say, Box(400, 200, 480, 270), ("zoom",))]),
                        Scene(title="Bye", steps=[Step()])],
                       output=base / "demo.mp4", size=(640, 360), fps=10, voice=Voice(engine))
    return make


def leftovers(project):
    return [p.name for p in project.output.parent.iterdir() if ".part" in p.name]


def test_render_makes_matching_video_and_srt(sample):
    project = sample()
    result = ss2vid.render(project)
    info = probe(result.video)
    assert info["size"] == (640, 360) and info["video"] == "h264" and info["audio"] == "aac"
    assert info["duration"] == pytest.approx(result.duration, abs=0.1)
    ends = re.findall(r"--> (\d+):(\d+):(\d+),(\d+)", result.srt.read_text(encoding="utf-8"))
    h, m, s, ms = map(int, ends[-1])
    # Last narration ends a 0.5 s pause, a 0.5 s crossfade and a 3 s closing card before the end.
    assert h * 3600 + m * 60 + s + ms / 1000 == pytest.approx(result.duration - 4.0, abs=0.0011)
    assert leftovers(project) == [] and result.warnings == [
        i for i in project.validate() if i.level == "warning"]


def test_video_is_dated_exactly_when_rendering_started(sample, monkeypatch):
    # A rounded time can fall just before a config saved in the same clock tick, so the new video looks out of date.
    now = 1_798_000_000_123_456_800
    monkeypatch.setattr("time.time_ns", lambda: now)
    monkeypatch.setattr("time.time", lambda: now / 1e9)
    assert ss2vid.render(sample()).video.stat().st_mtime_ns == now


def test_output_can_be_overridden_and_folders_are_created(sample, tmp_path):
    target = tmp_path / "new folder" / "my video.mp4"
    result = ss2vid.render(sample(), output=target)
    assert result.video == target and target.exists() and (tmp_path / "new folder" / "my video.srt").exists()


def test_progress_covers_all_stages_in_order(sample):
    seen = []
    ss2vid.render(sample(), on_progress=lambda stage, fraction: seen.append((stage, fraction)))
    assert list(dict.fromkeys(stage for stage, _ in seen)) == ["voice", "pictures", "finishing"]
    for name in ("voice", "pictures", "finishing"):
        fractions = [f for stage, f in seen if stage == name]
        assert fractions == sorted(fractions) and 0 <= fractions[0] and fractions[-1] == 1.0
    assert seen[-1] == ("finishing", 1.0)


def test_errors_stop_before_voice(sample, counting):
    project = sample(engine="counting")
    (project.output.parent / "a.png").unlink()
    with pytest.raises(ConfigError, match="a.png"):
        ss2vid.render(project)
    assert counting.texts == []


def test_cancel_keeps_old_video_and_cleans_up(sample):
    project = sample()
    project.output.write_bytes(b"old video")
    stages = []
    with pytest.raises(RenderCancelled):
        ss2vid.render(project, on_progress=lambda stage, f: stages.append(stage),
                      should_cancel=lambda: "pictures" in stages)
    assert project.output.read_bytes() == b"old video" and leftovers(project) == []


def test_output_locked_during_render_is_explained(sample, monkeypatch):
    project = sample()
    project.output.write_bytes(b"old video")
    real = os.replace

    def replace(source, target):
        if str(target).endswith("demo.mp4") and str(source) != str(target):
            raise PermissionError("in use")
        return real(source, target)

    monkeypatch.setattr(os, "replace", replace)
    with pytest.raises(Ss2vidError, match="open in another program"):
        ss2vid.render(project)
    assert project.output.read_bytes() == b"old video" and leftovers(project) == []


@pytest.mark.skipif(sys.platform != "win32", reason="only Windows locks open files")
def test_locked_output_is_found_before_any_work(sample, counting):
    project = sample(engine="counting")
    project.output.write_bytes(b"old video")
    with open(project.output, "rb"), pytest.raises(Ss2vidError, match="open in another program"):
        ss2vid.render(project)
    assert counting.texts == [] and project.output.read_bytes() == b"old video"


def test_changed_line_changes_the_video(sample, counting):
    first = ss2vid.render(sample(engine="counting"))
    count = len(counting.texts)
    second = ss2vid.render(sample(engine="counting", say="A much longer second line that takes more time to say"))
    assert second.duration > first.duration + 1
    assert len(counting.texts) == count + 1


def test_preview_needs_no_voice(sample):
    project = sample(engine="kokoro")
    assert ss2vid.preview(project, 2, 2).size == (640, 360)
    assert ss2vid.preview(project, 1).size == (640, 360)


def test_preview_ignores_problems_in_other_scenes(sample):
    project = sample()
    project.scenes.append(Scene(image=project.output.parent / "gone.png"))
    ss2vid.preview(project, 2)
    with pytest.raises(ConfigError, match="Scene 4"):
        ss2vid.preview(project, 4)


def test_preview_rejects_unknown_step(sample):
    with pytest.raises(ValueError, match="1 to 2"):
        ss2vid.preview(sample(), 2, 3)
    with pytest.raises(ValueError, match="1 to 3"):
        ss2vid.preview(sample(), 0)


def test_two_renders_in_threads(sample):
    projects, failures = [sample("one"), sample("two", say="Different words here")], []

    def run(project):
        try:
            ss2vid.render(project)
        except Exception as e:  # reported below; a thread would swallow it
            failures.append(e)

    threads = [threading.Thread(target=run, args=(p,)) for p in projects]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert failures == [] and all(p.output.exists() for p in projects)
