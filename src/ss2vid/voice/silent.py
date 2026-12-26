"""An engine that produces silence of a realistic length, for tests and quick drafts."""
from __future__ import annotations

import wave
from pathlib import Path

from . import estimate_length

RATE = 24000


class SilentEngine:
    version = "1"

    def check(self) -> None:
        pass

    def synthesize(self, text: str, name: str | None, speed: float, out: Path) -> None:
        with wave.open(str(out), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes(bytes(2 * round(estimate_length(text, speed) * RATE)))

    def voices(self) -> list[str]:
        return []

    def download(self, on_progress=None) -> None:
        pass
