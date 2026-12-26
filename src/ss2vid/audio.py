"""Place narration clips on one track that matches the timeline."""
from __future__ import annotations

import wave
from collections.abc import Mapping
from pathlib import Path

import numpy as np

from .models import StepKey
from .timeline import Timeline
from .voice import Clip

DEFAULT_RATE = 24000


def build_track(timeline: Timeline, clips: Mapping[StepKey, Clip], out: Path) -> None:
    """Write a mono 16-bit WAV as long as the video, with each clip at its step's ``speech_start``."""
    rate, track = DEFAULT_RATE, None
    for span in timeline.spans:
        clip = clips.get((span.scene, span.step))
        if clip is None:
            continue
        with wave.open(str(clip.path), "rb") as w:
            samples = np.frombuffer(w.readframes(w.getnframes()), "<i2")
            if track is None:  # every clip comes from one engine, so one rate fits all
                rate = w.getframerate()
                track = np.zeros(round(timeline.duration * rate), "<i2")
        start = round(span.speech_start * rate)
        samples = samples[:len(track) - start]
        track[start:start + len(samples)] = samples
    if track is None:
        track = np.zeros(round(timeline.duration * rate), "<i2")
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(track.tobytes())
