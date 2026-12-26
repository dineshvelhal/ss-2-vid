"""Fit screenshots into the video frame and work out which part is on screen.

The *stage* is the screenshot after trimming or padding to the video's shape, still at its own resolution.
A *view* is the part of the stage that fills the frame, in stage pixels. Views stay fractional: rounding them
is what makes a zoom shake.
"""
from __future__ import annotations

from dataclasses import dataclass

from .models import Box, Scene

MAX_TRIM = 0.05
FOCUS_FILL = 0.6
MAX_ENLARGE = 1.5


@dataclass(frozen=True)
class FramePlan:
    stage_size: tuple[int, int]
    offset: tuple[int, int]  # add to screenshot coordinates to get stage coordinates
    padded: bool


def plan_frame(image_size: tuple[int, int], out_size: tuple[int, int], focuses: list[Box]) -> FramePlan:
    """Trim a small mismatch in shape; otherwise keep the whole screenshot and pad it."""
    width, height = image_size
    aspect = out_size[0] / out_size[1]
    if width / height > aspect:
        trimmed = (min(width, round(height * aspect)), height)
        padded = (width, max(height, round(width / aspect)))
    else:
        trimmed = (width, min(height, round(width / aspect)))
        padded = (max(width, round(height * aspect)), height)

    if trimmed[0] * trimmed[1] >= (1 - MAX_TRIM) * width * height:
        left = _trim_start(width, trimmed[0], [(f.x, f.x + f.w) for f in focuses])
        top = _trim_start(height, trimmed[1], [(f.y, f.y + f.h) for f in focuses])
        if left is not None and top is not None:
            return FramePlan(trimmed, (-left, -top), False)
    return FramePlan(padded, ((padded[0] - width) // 2, (padded[1] - height) // 2), True)


def _trim_start(length: int, kept: int, spans: list[tuple[float, float]]) -> int | None:
    """Where the kept part starts: centred if possible, moved to include every span, None if impossible."""
    lowest, highest = 0, length - kept
    for start, end in spans:
        lowest = max(lowest, -int(-(end - kept) // 1))
        highest = min(highest, int(start // 1))
    if lowest > highest:
        return None
    return min(max((length - kept) // 2, lowest), highest)


def full_view(plan: FramePlan) -> Box:
    return Box(0, 0, *plan.stage_size)


def to_stage(plan: FramePlan, box: Box) -> Box:
    return Box(box.x + plan.offset[0], box.y + plan.offset[1], box.w, box.h)


def focus_view(plan: FramePlan, focus: Box, out_size: tuple[int, int]) -> tuple[Box, bool]:
    """The view zoomed to ``focus``, and whether the sharpness limit reduced the zoom."""
    stage_w, stage_h = plan.stage_size
    wanted = max(focus.w / FOCUS_FILL, focus.h / FOCUS_FILL * stage_w / stage_h)
    sharpest = out_size[0] / MAX_ENLARGE
    w = min(max(wanted, sharpest), stage_w)
    h = w * stage_h / stage_w
    target = to_stage(plan, focus)
    x = min(max(target.x + target.w / 2 - w / 2, 0), stage_w - w)
    y = min(max(target.y + target.h / 2 - h / 2, 0), stage_h - h)
    return Box(x, y, w, h), wanted < sharpest


def step_views(scene: Scene, plan: FramePlan, out_size: tuple[int, int]) -> list[Box]:
    """The settled view of each step."""
    return [focus_view(plan, step.focus, out_size)[0] if "zoom" in step.effects and step.focus else full_view(plan)
            for step in scene.steps]


def blend_views(a: Box, b: Box, t: float) -> Box:
    """The view on the way from ``a`` to ``b``; ``t`` runs from 0 to 1 and is eased at both ends."""
    if t <= 0:
        return a
    if t >= 1:
        return b
    s = t * t * t * (t * (6 * t - 15) + 10)
    return Box(*(p + (q - p) * s for p, q in zip((a.x, a.y, a.w, a.h), (b.x, b.y, b.w, b.h))))
