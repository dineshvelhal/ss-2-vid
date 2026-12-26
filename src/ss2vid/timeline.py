"""One timeline that pictures, audio and subtitles all read from, so they can't drift apart."""
from __future__ import annotations

from bisect import bisect_right
from collections.abc import Mapping
from dataclasses import dataclass

from .models import Box, ConfigError, Issue, Project, StepKey

MOVE = 0.8  # seconds the view takes to reach a new focus area
PAUSE = 0.5  # after narration
HOLD = 3.0  # on screen when there is no narration
CROSSFADE = 0.5  # between scenes, with no narration


@dataclass(frozen=True)
class Span:
    """One step on screen: movement, then narration, then a pause."""

    scene: int
    step: int
    start: float
    move_end: float
    speech_start: float
    speech_end: float  # the same as ``end`` when there is no narration
    end: float


@dataclass(frozen=True)
class Crossfade:
    from_scene: int
    to_scene: int
    start: float
    end: float


@dataclass(frozen=True)
class Timeline:
    spans: list[Span]
    crossfades: list[Crossfade]
    duration: float
    fps: int

    @property
    def frame_count(self) -> int:
        return round(self.duration * self.fps)

    def at(self, t: float) -> Span | Crossfade:
        # The tiny allowance keeps rounding from placing a picture just before the part it starts.
        parts = sorted([*self.spans, *self.crossfades], key=lambda part: part.start)
        return parts[max(0, bisect_right(parts, t + 1e-6, key=lambda part: part.start) - 1)]


def build_timeline(project: Project, lengths: Mapping[StepKey, float], views: Mapping[int, list[Box]],
                   full: Mapping[int, Box]) -> Timeline:
    """Lay out every step. ``lengths`` holds narration lengths; ``views`` and ``full`` are per screenshot scene."""
    spans, crossfades, issues = [], [], []
    now = 0.0
    for scene_number, scene in enumerate(project.scenes, start=1):
        if scene_number > 1:
            crossfades.append(Crossfade(scene_number - 1, scene_number, now, now + CROSSFADE))
            now += CROSSFADE
        view = full.get(scene_number)
        for step_number, step in enumerate(scene.steps, start=1):
            settled = views[scene_number][step_number - 1] if scene_number in views else view
            move = MOVE if settled != view else 0.0
            view = settled
            speech = lengths.get((scene_number, step_number))
            needed = move + (speech or 0)
            length = needed + (HOLD if speech is None else PAUSE)
            if step.duration is not None:
                if step.duration < needed - 1e-6:
                    issues.append(Issue(
                        "error", f"Scene {scene_number}, step {step_number}: duration is {step.duration:g} s, but its "
                        f"movement and narration need {needed:.1f} s.", scene_number, step_number, "duration"))
                length = step.duration
            end = now + length
            spans.append(Span(scene_number, step_number, now, now + move, now + move,
                              end if speech is None else now + needed, end))
            now = end
    if issues:
        raise ConfigError(issues)
    return Timeline(spans, crossfades, now, project.fps)
