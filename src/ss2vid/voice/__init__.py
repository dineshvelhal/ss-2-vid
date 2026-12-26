"""Turn narration text into sound files, through interchangeable engines and a cache."""
from __future__ import annotations

import hashlib
import json
import os
import uuid
import wave
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from ..models import RenderCancelled, StepKey, Voice, VoiceError

WORDS_PER_SECOND = 2.5


class VoiceEngine(Protocol):
    version: str

    def check(self) -> None:
        """Raise VoiceError, saying how to fix it, if the engine can't be used yet."""

    def synthesize(self, text: str, name: str | None, speed: float, out: Path) -> None:
        """Write ``text`` as a mono 16-bit WAV at 24000 Hz."""

    def voices(self) -> list[str]:
        """Names accepted by ``synthesize``."""

    def download(self, on_progress: Callable[[str, float], None] | None = None) -> None:
        """Fetch whatever the engine needs. The only method that may use the network."""


def _silent() -> VoiceEngine:
    from .silent import SilentEngine
    return SilentEngine()


def _kokoro() -> VoiceEngine:
    from .kokoro import KokoroEngine
    return KokoroEngine()


ENGINES: dict[str, Callable[[], VoiceEngine]] = {"kokoro": _kokoro, "silent": _silent}


@dataclass(frozen=True)
class Clip:
    path: Path
    length: float  # seconds


def get_engine(name: str) -> VoiceEngine:
    if name not in ENGINES:
        raise VoiceError(f"Unknown voice engine '{name}'. Available: {', '.join(sorted(ENGINES))}.")
    return ENGINES[name]()


def cache_dir() -> Path:
    if folder := os.environ.get("SS2VID_CACHE"):
        return Path(folder)
    return Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "ss2vid"


def estimate_length(text: str, speed: float) -> float:
    """A rough spoken length, used where real narration isn't available."""
    return max(1.0, len(text.split()) / WORDS_PER_SECOND) / speed


def narrate(lines: Mapping[StepKey, str], voice: Voice, on_progress: Callable[[float], None] | None = None,
            should_cancel: Callable[[], bool] | None = None) -> dict[StepKey, Clip]:
    """A sound clip for every line, generating only those not already in the cache."""
    engine = get_engine(voice.engine)
    folder = cache_dir() / "narration"
    folder.mkdir(parents=True, exist_ok=True)
    paths = {}
    for key, text in lines.items():
        identity = json.dumps([voice.engine, engine.version, voice.name, voice.speed, text])
        paths[key] = folder / f"{hashlib.sha256(identity.encode()).hexdigest()}.wav"
    if any(not path.exists() for path in paths.values()):
        engine.check()

    clips = {}
    for done, (key, text) in enumerate(lines.items(), start=1):
        if should_cancel and should_cancel():
            raise RenderCancelled("Cancelled.")
        path = paths[key]
        if not path.exists():
            partial = folder / f"{uuid.uuid4().hex}.part"
            try:
                engine.synthesize(text, voice.name, voice.speed, partial)
                _keep_first(partial, path)
            finally:
                partial.unlink(missing_ok=True)
        with wave.open(str(path), "rb") as w:
            clips[key] = Clip(path, w.getnframes() / w.getframerate())
        if on_progress:
            on_progress(done / len(lines))
    return clips


def _keep_first(partial: Path, path: Path) -> None:
    """Move a finished clip into place unless another render already made the same one.

    Replacing it, even with an identical clip, would briefly stop that render from reading it on Windows.
    """
    try:
        os.link(partial, path)  # unlike a rename, never replaces a file on any system
    except FileExistsError:
        pass
    except OSError:  # a disk without hard links
        if not path.exists():
            partial.replace(path)
