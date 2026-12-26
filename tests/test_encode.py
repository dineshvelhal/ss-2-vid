import pytest
from media import probe, silent_wav

from ss2vid.encode import encode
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
