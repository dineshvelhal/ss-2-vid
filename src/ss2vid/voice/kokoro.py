"""Kokoro: a local neural voice. Needs the ``kokoro`` extra and a one-time model download."""
from __future__ import annotations

import urllib.request
import wave
from pathlib import Path

import numpy as np

from ..models import VoiceError
from . import cache_dir

BASE_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/"
MODEL, VOICES = "kokoro-v1.0.onnx", "voices-v1.0.bin"
DEFAULT_VOICE = "af_heart"


class KokoroEngine:
    version = "model-files-v1.1"

    def __init__(self):
        self._kokoro = None

    @property
    def _folder(self) -> Path:
        return cache_dir() / "models" / self.version

    def check(self) -> None:
        try:
            import kokoro_onnx  # noqa: F401
        except ImportError as e:
            raise VoiceError('The Kokoro voice is not installed. Run: pip install "ss2vid[kokoro]"') from e
        if not all((self._folder / name).exists() for name in (MODEL, VOICES)):
            raise VoiceError("The Kokoro voice model is not downloaded. Run: ss2vid voices --download")

    def _load(self):
        if self._kokoro is None:
            self.check()
            from kokoro_onnx import Kokoro
            self._kokoro = Kokoro(str(self._folder / MODEL), str(self._folder / VOICES))
        return self._kokoro

    def voices(self) -> list[str]:
        """English voices only: American names start with a, British with b."""
        return [name for name in self._load().get_voices() if name[0] in "ab"]

    def synthesize(self, text: str, name: str | None, speed: float, out: Path) -> None:
        name = name or DEFAULT_VOICE
        if name not in self.voices():
            raise VoiceError(f"Unknown Kokoro voice '{name}'. Run: ss2vid voices")
        try:
            samples, rate = self._load().create(text, name, speed, "en-gb" if name[0] == "b" else "en-us")
        except ValueError as e:
            raise VoiceError(f"Kokoro could not speak {text!r}: {e}") from e
        with wave.open(str(out), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())

    def download(self, on_progress=None) -> None:
        self._folder.mkdir(parents=True, exist_ok=True)
        for name in (MODEL, VOICES):
            target = self._folder / name
            if target.exists():
                continue
            partial = target.with_suffix(".part")
            try:
                def report(blocks, block_size, total, name=name):
                    if on_progress and total > 0:
                        on_progress(name, min(1.0, blocks * block_size / total))
                urllib.request.urlretrieve(BASE_URL + name, partial, report)
                partial.replace(target)
            except OSError as e:
                raise VoiceError(f"Could not download {name}: {e}") from e
            finally:
                partial.unlink(missing_ok=True)
