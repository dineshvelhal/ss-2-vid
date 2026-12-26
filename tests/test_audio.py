import wave

import numpy as np
import pytest

from ss2vid.audio import build_track
from ss2vid.models import Box, Project, Scene, Step
from ss2vid.timeline import build_timeline
from ss2vid.voice import Clip


def read(path):
    with wave.open(str(path)) as w:
        return np.frombuffer(w.readframes(w.getnframes()), "<i2"), w.getframerate()


def test_speech_lands_on_the_timeline(tmp_path):
    tone = tmp_path / "tone.wav"
    with wave.open(str(tone), "wb") as w:
        w.setparams((1, 2, 24000, 0, "NONE", ""))
        w.writeframes(np.full(12000, 9000, "<i2").tobytes())
    keys = [(1, n) for n in range(1, 201)]
    timeline = build_timeline(Project([Scene(image="a", steps=[Step("x")] * 200)]), {k: 0.5 for k in keys},
                              {1: [Box(0, 0, 9, 9)] * 200}, {1: Box(0, 0, 9, 9)})
    build_track(timeline, {k: Clip(tone, 0.5) for k in keys}, tmp_path / "track.wav")
    samples, rate = read(tmp_path / "track.wav")
    assert len(samples) / rate == pytest.approx(timeline.duration, abs=0.001)
    starts = np.nonzero((samples[1:] != 0) & (samples[:-1] == 0))[0] + 1
    assert starts[-1] / rate == pytest.approx(timeline.spans[-1].speech_start, abs=0.01)


def test_no_narration_gives_silence(tmp_path):
    timeline = build_timeline(Project([Scene(title="A")]), {}, {}, {})
    build_track(timeline, {}, tmp_path / "track.wav")
    samples, rate = read(tmp_path / "track.wav")
    assert len(samples) == 3 * rate and not samples.any()
