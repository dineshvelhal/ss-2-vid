"""Test helpers for making and inspecting media files."""
import re
import subprocess
import wave

from ss2vid.encode import ffmpeg_exe


def silent_wav(folder, seconds, rate=24000):
    path = folder / "silence.wav"
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(bytes(2 * int(seconds * rate)))
    return path


def probe(path) -> dict:
    text = subprocess.run([ffmpeg_exe(), "-hide_banner", "-i", str(path)], capture_output=True,
                          text=True, encoding="utf-8", errors="replace").stderr
    h, m, s = re.search(r"Duration: (\d+):(\d+):([\d.]+)", text).groups()
    video = re.search(r"Video: (\w+).*?, (\d+)x(\d+)", text)
    audio = re.search(r"Audio: (\w+)", text)
    return {
        "duration": int(h) * 3600 + int(m) * 60 + float(s),
        "video": video.group(1),
        "size": (int(video.group(2)), int(video.group(3))),
        "audio": audio.group(1) if audio else None,
    }
