"""Move and remove scenes and steps in the text of a config file, keeping comments and layout.

A list is split into its items and the gaps between them. An item takes the comments directly above it along.
Gaps hold blank lines, commas and other comments, and never move.
"""
from __future__ import annotations

import re

from ruamel.yaml import YAML
from ruamel.yaml.nodes import SequenceNode

from .edit import _child, _end, _line_end


def move_item(text: str, scene: int, step: int | None, to: int) -> str:
    """``text`` with a scene, or one of its steps, moved to position ``to``."""
    spans = _spans(text, _list(text, scene, step))
    items = [text[start:end] for start, end in spans]
    items.insert(to - 1, items.pop((step or scene) - 1))
    for (start, end), item in reversed(list(zip(spans, items))):
        text = text[:start] + item + text[end:]
    return text


def remove_item(text: str, scene: int, step: int | None) -> str:
    """``text`` without a scene, or without one of its steps."""
    node = _list(text, scene, step)
    spans = _spans(text, node)
    at = (step or scene) - 1
    start, end = spans[at]
    last = at == len(spans) - 1
    if node.flow_style:
        start, end = (spans[at - 1][1], end) if last else (start, spans[at + 1][0])
        if "#" in text[spans[at][1]:end] + text[start:spans[at][0]]:
            raise ValueError("Removing this would remove another comment.")
        return text[:start] + text[end:]
    before, after = text[:start], re.sub(r"\A[ \t]*\r?\n", "", text[end:])
    if last:
        before = re.sub(r"(\r?\n)([ \t]*\r?\n)+\Z", r"\1", before)
    else:
        after = re.sub(r"\A([ \t]*\r?\n)+", "", after)
    return before + after


def _list(text: str, scene: int, step: int | None) -> SequenceNode:
    """The list that holds the scene, or the step."""
    scenes = _child(YAML().compose(text), "scenes")
    return scenes if step is None else _child(scenes.value[scene - 1], "steps")


def _spans(text: str, node: SequenceNode) -> list[tuple[int, int]]:
    """Where the text of each item starts and ends."""
    if node.flow_style:
        spans = [(item.start_mark.index, _end(text, item)) for item in node.value]
    else:
        spans = []
        for item in node.value:
            floor = spans[-1][1] + 1 if spans else 0
            start = _with_comments(text, _dash_line(text, item.start_mark.index, node.start_mark.column), floor)
            end = _line_end(text, _end(text, item))
            spans.append((start, end - text[:end].endswith("\r")))
    # An item that repeats another through a YAML alias has that other item's place.
    if any(start < end for (_, end), (start, _) in zip(spans, spans[1:])):
        raise ValueError("These items share their text.")
    return spans


def _dash_line(text: str, at: int, column: int) -> int:
    """Where the line with the item's dash starts. The item itself can start on a later line."""
    line = text.rfind("\n", 0, at) + 1
    while text[line:line + column].strip() or text[line + column] != "-":
        if line == 0:
            raise ValueError("The item has no dash.")
        line = text.rfind("\n", 0, line - 1) + 1
    return line


def _with_comments(text: str, line: int, floor: int) -> int:
    while line > floor:
        above = text.rfind("\n", 0, line - 1) + 1
        if above < floor or not text[above:line].lstrip(" \t").startswith("#"):
            break
        line = above
    return line
