import subprocess

import pytest
from media import probe, silent_wav

from ss2vid.encode import encode, ffmpeg_exe
from ss2vid.models import EncodeError


def test_encodes_h264_with_aac(tmp_path):
    frames = (bytes([n * 4, 0, 0]) * (320 * 180) for n in range(60))
    encode(frames, (320, 180), 30, silent_wav(tmp_path, seconds=2), tmp_path / "a.mp4")
    info = probe(tmp_path / "a.mp4")
    assert info["video"] == "h264" and info["audio"] == "aac"
    assert info["size"] == (320, 180)
    assert abs(info["duration"] - 2.0) < 0.1


def test_failure_reports_ffmpeg_message(tmp_path):
    with pytest.raises(EncodeError, match="missing.wav"):
        encode([bytes(320 * 180 * 3)], (320, 180), 30, tmp_path / "missing.wav", tmp_path / "a.mp4")


@pytest.mark.parametrize("error", [KeyError, OSError])
def test_error_while_drawing_stops_ffmpeg_and_is_reraised(tmp_path, error):
    def frames():
        yield bytes(320 * 180 * 3)
        raise error("drawing failed")

    with pytest.raises(error, match="drawing failed"):
        encode(frames(), (320, 180), 30, None, tmp_path / "a.mp4")
    (tmp_path / "a.mp4").unlink(missing_ok=True)  # Windows refuses this if FFmpeg still runs


def test_colours_are_right_in_an_hd_player(tmp_path):
    colour = (239, 68, 68)
    encode([bytes(colour) * (320 * 180)] * 5, (320, 180), 5, None, tmp_path / "a.mp4")
    command = [ffmpeg_exe(), "-hide_banner", "-i", str(tmp_path / "a.mp4")]
    assert "(tv, bt709, " in subprocess.run(command, capture_output=True, text=True).stderr
    pixels = subprocess.run([*command, "-vf", "scale=in_color_matrix=bt709:in_range=tv", "-frames:v", "1",
                             "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    assert max(abs(a - b) for a, b in zip(pixels[:3], colour)) <= 4
