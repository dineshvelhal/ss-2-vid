import pytest

from ss2vid.models import RenderCancelled, Voice, VoiceError
from ss2vid.voice import cache_dir, get_engine, narrate


def test_silent_length_matches_estimate():
    clip = narrate({(1, 1): "one two three four five"}, Voice("silent"))[(1, 1)]
    assert clip.length == pytest.approx(2.0, abs=0.01)


def test_only_the_changed_line_is_regenerated(counting):
    narrate({(1, 1): "first", (1, 2): "second"}, Voice("counting"))
    narrate({(1, 1): "first", (1, 2): "changed"}, Voice("counting"))
    assert counting.texts == ["first", "second", "changed"]


def test_speed_and_voice_are_part_of_the_cache(counting):
    for v in (Voice("counting", "a"), Voice("counting", "b"), Voice("counting", "a", 1.2)):
        narrate({(1, 1): "same"}, v)
    assert len(counting.texts) == 3


def test_interrupted_line_leaves_nothing_in_the_cache(counting, monkeypatch):
    def fail(text, name, speed, out):
        out.write_bytes(b"half a file")
        raise VoiceError("stopped")

    with monkeypatch.context() as m:
        m.setattr(counting, "synthesize", fail)
        with pytest.raises(VoiceError):
            narrate({(1, 1): "line"}, Voice("counting"))
    assert narrate({(1, 1): "line"}, Voice("counting"))[(1, 1)].length == pytest.approx(1.0, abs=0.01)


def test_progress_and_cancel():
    seen = []
    lines = {(1, 1): "one", (1, 2): "two"}
    narrate(lines, Voice("silent"), on_progress=seen.append)
    assert seen == [0.5, 1.0]
    with pytest.raises(RenderCancelled):
        narrate(lines, Voice("silent"), should_cancel=lambda: True)


def test_missing_model_names_the_fix():
    with pytest.raises(VoiceError, match="ss2vid voices --download"):
        narrate({(1, 1): "hi"}, Voice("kokoro"))


def test_missing_package_names_the_fix(monkeypatch):
    monkeypatch.setitem(__import__("sys").modules, "kokoro_onnx", None)
    with pytest.raises(VoiceError, match=r'pip install "ss2vid\[kokoro\]"'):
        get_engine("kokoro").check()


def test_unknown_engine():
    with pytest.raises(VoiceError, match="kokoro, silent"):
        get_engine("nope")


def test_default_cache_is_in_the_home_folder(monkeypatch, tmp_path):
    monkeypatch.delenv("SS2VID_CACHE")
    monkeypatch.delenv("XDG_CACHE_HOME", raising=False)
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    assert cache_dir() == tmp_path / ".cache" / "ss2vid"


def test_line_finished_by_another_render_is_kept(counting, monkeypatch):
    """Two renders can make the same clip at once. The first one stays, untouched, while it is being read."""
    original, held = counting.synthesize, []

    def synthesize(text, name, speed, out):
        monkeypatch.setattr(counting, "synthesize", original)
        other = narrate({(1, 1): text}, Voice("counting"))[(1, 1)]
        held.append((other.path, other.path.stat().st_ino, open(other.path, "rb")))
        original(text, name, speed, out)

    monkeypatch.setattr(counting, "synthesize", synthesize)
    clip = narrate({(1, 1): "one two three four five"}, Voice("counting"))[(1, 1)]
    path, identity, reader = held[0]
    reader.close()
    assert clip.path == path and path.stat().st_ino == identity
    assert [p.suffix for p in path.parent.iterdir()] == [".wav"]
