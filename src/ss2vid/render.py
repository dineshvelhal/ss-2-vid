"""Turn a project into a video, or into a single still."""
from __future__ import annotations

import dataclasses
import os
import tempfile
import time
import uuid
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from .audio import build_track
from .checks import check_project
from .draw import Renderer, plan_scenes
from .encode import encode
from .framing import full_view, step_views
from .models import ConfigError, Issue, Project, RenderCancelled, Ss2vidError, StepKey
from .subtitles import build_cues, write_srt
from .timeline import Timeline, build_timeline
from .voice import estimate_length, narrate

Progress = Callable[[str, float], None]


@dataclass(frozen=True)
class RenderResult:
    video: Path
    srt: Path
    duration: float  # seconds
    warnings: list[Issue]


def _timeline(project: Project, lengths: Mapping[StepKey, float]) -> Timeline:
    plans = plan_scenes(project)
    return build_timeline(project, lengths,
                          {n: step_views(project.scenes[n - 1], plan, project.size) for n, plan in plans.items()},
                          {n: full_view(plan) for n, plan in plans.items()})


def _lines(project: Project) -> dict[StepKey, str]:
    return {(i, j): step.say for i, scene in enumerate(project.scenes, start=1)
            for j, step in enumerate(scene.steps, start=1) if step.say and step.say.strip()}


def render(project: Project, output: str | Path | None = None, on_progress: Progress | None = None,
           should_cancel: Callable[[], bool] | None = None) -> RenderResult:
    """Make the MP4 and SRT. An existing video is replaced only once the new one is complete.

    ``on_progress`` receives a stage ("voice", "pictures" or "finishing") and the fraction of it that is done.
    Raises RenderCancelled soon after ``should_cancel`` returns True.
    """
    if output is not None:
        project = dataclasses.replace(project, output=Path(output))
    report = on_progress or (lambda stage, fraction: None)
    issues = check_project(project)
    if errors := [issue for issue in issues if issue.level == "error"]:
        raise ConfigError(errors)

    video = Path(project.output)
    srt = video.with_suffix(".srt")
    video.parent.mkdir(parents=True, exist_ok=True)
    for path in (video, srt):
        if path.exists():
            _replace(path, path)  # changes nothing, but fails now if the file is locked

    started = time.time_ns()
    report("voice", 0.0)
    clips = narrate(_lines(project), project.voice, lambda done: report("voice", done), should_cancel)
    report("voice", 1.0)
    timeline = _timeline(project, {key: clip.length for key, clip in clips.items()})
    cues = build_cues(project, timeline)

    def frames() -> Iterator[bytes]:
        renderer = Renderer(project, timeline, cues)
        key = data = None
        for n in range(timeline.frame_count):
            if should_cancel and should_cancel():
                raise RenderCancelled("Cancelled.")
            t = n / project.fps
            if data is None or renderer.state_key(t) != key:
                key, data = renderer.state_key(t), renderer.frame(t).tobytes()
            yield data
            report("pictures", (n + 1) / timeline.frame_count)

    unique = uuid.uuid4().hex[:8]
    new_video = video.with_name(f"{video.stem}.{unique}.part.mp4")
    new_srt = video.with_name(f"{video.stem}.{unique}.part.srt")
    try:
        with tempfile.TemporaryDirectory() as folder:
            track = Path(folder) / "narration.wav"
            build_track(timeline, clips, track)
            encode(frames(), project.size, project.fps, track, new_video)
        report("finishing", 0.0)
        write_srt(cues, new_srt)
        # Dated from the start, so that anything saved while rendering counts as newer than the video.
        os.utime(new_video, ns=(started, started))
        _replace(new_video, video)
        _replace(new_srt, srt)
    finally:
        new_video.unlink(missing_ok=True)
        new_srt.unlink(missing_ok=True)
    report("finishing", 1.0)
    return RenderResult(video, srt, timeline.duration, issues)


def _replace(source: Path, target: Path) -> None:
    try:
        os.replace(source, target)
    except PermissionError as e:
        raise Ss2vidError(f"{target} can't be replaced. It may be open in another program, such as a video player. "
                          "Close it and try again.") from e


def preview(project: Project, scene: int, step: int = 1, outline: bool = False) -> Image.Image:
    """One step as it will look once settled. Needs no voice. ``outline`` always marks the focus area."""
    if not 1 <= scene <= len(project.scenes):
        raise ValueError(f"There is no scene {scene}. Use 1 to {len(project.scenes)}.")
    item = project.scenes[scene - 1]
    if not 1 <= step <= len(item.steps):
        raise ValueError(f"There is no step {step} in scene {scene}. Use 1 to {len(item.steps)}.")
    if errors := [issue for issue in check_project(project, only={scene}) if issue.level == "error"]:
        raise ConfigError(errors)
    # Only this scene matters, and set durations could clash with estimated narration lengths.
    steps = [dataclasses.replace(s, duration=None) for s in item.steps]
    single = dataclasses.replace(project, scenes=[dataclasses.replace(item, steps=steps)])
    lengths = {key: estimate_length(text, project.voice.speed) for key, text in _lines(single).items()}
    timeline = _timeline(single, lengths)
    return Renderer(single, timeline, build_cues(single, timeline)).still(1, step, outline)
