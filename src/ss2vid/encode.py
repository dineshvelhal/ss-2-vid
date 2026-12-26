"""Send finished pictures and audio to FFmpeg."""
from __future__ import annotations

import os
import subprocess
import tempfile
from collections.abc import Iterable
from pathlib import Path

import imageio_ffmpeg

from .models import EncodeError


def ffmpeg_exe() -> str:
    """The FFmpeg program to use: SS2VID_FFMPEG if set, otherwise the packaged one."""
    return os.environ.get("SS2VID_FFMPEG") or imageio_ffmpeg.get_ffmpeg_exe()


def encode(frames: Iterable[bytes], size: tuple[int, int], fps: int, audio: Path | None, out: Path) -> None:
    """Write raw RGB ``frames`` and an optional audio file to an H.264 MP4."""
    command = [ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error",
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{size[0]}x{size[1]}", "-r", str(fps), "-i", "-"]
    if audio is not None:
        command += ["-i", str(audio), "-c:a", "aac", "-b:a", "192k"]
    # HD players expect the BT.709 colour standard. Without this, FFmpeg uses an older one and colours shift.
    command += ["-vf", "scale=out_color_matrix=bt709:out_range=tv", "-colorspace", "bt709", "-color_primaries", "bt709",
                "-color_trc", "bt709", "-color_range", "tv"]
    command += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-movflags", "+faststart", str(out)]

    # Messages go to a file: a full pipe that nobody reads would stall FFmpeg.
    with tempfile.TemporaryFile() as log:
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=log, stderr=log)
        try:
            for frame in frames:
                if not _send(process, frame):
                    break
        except BaseException:
            process.kill()
            raise
        finally:
            _close(process)
        if process.returncode != 0:
            log.seek(0)
            lines = log.read().decode("utf-8", "replace").strip().splitlines()
            raise EncodeError("FFmpeg failed: " + " | ".join(lines[-5:]))


def _send(process: subprocess.Popen, frame: bytes) -> bool:
    """False when FFmpeg stopped early; its exit code and messages then say why."""
    try:
        process.stdin.write(frame)
        return True
    except OSError:
        return False


def _close(process: subprocess.Popen) -> None:
    try:
        process.stdin.close()
    except OSError:
        pass  # FFmpeg already stopped
    process.wait()
