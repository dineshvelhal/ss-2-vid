import pytest
from PIL import Image

from ss2vid import cli

GOOD = """\
size: [640, 360]
fps: 10
voice: { engine: silent }
scenes:
  - title: Hello
  - image: a.png
    steps:
      - { say: One 🎉, focus: [1000, 600, 1200, 600], effect: highlight }
      - { say: Two }
"""


@pytest.fixture
def config(tmp_path):
    def write(text=GOOD):
        Image.new("RGB", (3840, 2160), "white").save(tmp_path / "a.png")
        path = tmp_path / "demo.yaml"
        path.write_text(text, encoding="utf-8")
        return path
    return write


def test_render_command(config, tmp_path, capsys):
    assert cli.main(["render", str(config()), "-o", str(tmp_path / "out.mp4")]) == 0
    assert (tmp_path / "out.mp4").exists() and (tmp_path / "out.srt").exists()
    text = capsys.readouterr()
    assert "out.mp4" in text.out and "out.srt" in text.out


def test_validate_reports_everything(config, capsys):
    path = config("scenes:\n  - {image: gone.png}\n  - {image: a.png, efect: zoom}")
    assert cli.main(["validate", str(path)]) == 1
    text = capsys.readouterr().err
    assert "gone.png" in text and "'effect'" in text and "Traceback" not in text


def test_warnings_do_not_fail(config, capsys):
    assert cli.main(["validate", str(config())]) == 0
    assert "Warning: Scene 2" in capsys.readouterr().err


def test_validate_says_when_all_is_well(config, capsys):
    assert cli.main(["validate", str(config(GOOD.replace("🎉", "")))]) == 0
    assert "No problems" in capsys.readouterr().out


def test_preview_writes_one_still_per_step(config, tmp_path):
    assert cli.main(["preview", str(config())]) == 0
    assert sorted(p.name for p in (tmp_path / "preview").iterdir()) == [
        "scene-01-step-1.png", "scene-02-step-1.png", "scene-02-step-2.png"]


def test_missing_config_is_a_clear_message(tmp_path, capsys):
    assert cli.main(["render", str(tmp_path / "none.yaml")]) == 1
    assert "not found" in capsys.readouterr().err


def test_missing_image_to_mark(tmp_path, capsys):
    assert cli.main(["mark", str(tmp_path / "none.png")]) == 1
    assert "none.png" in capsys.readouterr().err


def test_interrupt_stops_cleanly(config, monkeypatch, capsys):
    def stop(*args, **kwargs):
        raise KeyboardInterrupt
    monkeypatch.setattr(cli, "render", stop)
    assert cli.main(["render", str(config())]) == 130
    assert "Cancelled" in capsys.readouterr().err


def test_voices_without_the_model_names_the_fix(capsys):
    assert cli.main(["voices"]) == 1
    assert "--download" in capsys.readouterr().err
