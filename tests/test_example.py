import dataclasses
from pathlib import Path

import pytest

import ss2vid

EXAMPLE = Path(__file__).parents[1] / "examples" / "demo-video" / "demo.yaml"


@pytest.fixture(scope="module")
def project():
    return ss2vid.load(EXAMPLE)


def test_sample_has_no_problems(project):
    assert [i.message for i in project.validate() if i.level == "error" or "covers" in i.message] == []


def test_sample_shows_what_the_library_can_do(project):
    steps = [step for scene in project.scenes for step in scene.steps]
    assert {effect for step in steps for effect in step.effects} == {"zoom", "highlight", "blur"}
    assert project.scenes[0].title and project.scenes[-1].title and project.logo
    assert any(len(scene.steps) > 1 for scene in project.scenes)


def test_sample_renders(project, tmp_path):
    small = dataclasses.replace(project, size=(640, 360), fps=5, voice=ss2vid.Voice("silent"))
    result = ss2vid.render(small, tmp_path / "demo.mp4")
    assert result.video.stat().st_size > 10_000 and result.duration > 20
