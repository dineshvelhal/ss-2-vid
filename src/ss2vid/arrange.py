"""Add, move and remove scenes and steps in the text of a config file, keeping comments and layout.

A list is split into its items and the gaps between them. An item takes along the comments directly above it, and those
at its end that are indented further than its dash.
Gaps hold blank lines, commas and other comments, and never move.
"""
from __future__ import annotations

import re

from ruamel.yaml import YAML
from ruamel.yaml.nodes import MappingNode, SequenceNode

from .edit import _child, _end, _find, _gap, _line_end, _pair_end, _quoted


def move_item(text: str, scene: int, step: int | None, to: int) -> str:
    """``text`` with a scene, or one of its steps, moved to position ``to``."""
    node = _list(text, scene, step)
    spans = _spans(text, node)
    _refuse_loose_comments(text, node, spans)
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


def add_scene_text(text: str, after: int, key: str, value: str) -> str:
    """``text`` with a new scene behind scene ``after`` (0: first). ``key`` is title or image."""
    return _add(text, _child(YAML().compose(text), "scenes"), after, [f"{key}: {_quoted(value)}", 'say: ""'], True)


def add_step_text(text: str, scene: int) -> str:
    """``text`` with an empty step at the end of a scene. Settings directly on the scene become its first step."""
    if _child(_find(text, scene, None), "steps") is None:
        text = _with_steps(text, scene)
    steps = _list(text, scene, 1)
    return _add(text, steps, len(steps.value), ['say: ""'], False)


def _add(text: str, node: SequenceNode, after: int, settings: list[str], spaced: bool) -> str:
    """``spaced`` says whether to leave a blank line when the list has only one item to go by."""
    spans = _spans(text, node)
    if node.flow_style:
        _refuse_loose_comments(text, node, spans)
        item, between = f"{{ {', '.join(settings)} }}", ", "
    else:
        newline = _newline(text)
        margin = " " * node.start_mark.column
        item = "- " + f"{newline}{margin}  ".join(settings)
        if len(spans) > 1:
            spaced = any(re.search(r"\n[ \t\r]*\n", text[end:start]) for (_, end), (start, _) in zip(spans, spans[1:]))
        item, between = margin + item, newline * (1 + spaced)
    if after:
        at = spans[after - 1][1]
        return text[:at] + between + item + text[at:]
    at = spans[0][0]
    return text[:at] + item + between + text[at:]


def _with_steps(text: str, scene: int) -> str:
    """``text`` with the settings of a short-form scene moved into a list of steps."""
    node = _find(text, scene, None)
    names = [name.value for name, _ in node.value]
    at = names.index("image")
    if node.flow_style:
        return _braces_with_steps(text, node, at)
    scenes = _list(text, scene, None)
    dash = scenes.start_mark.column
    start = _dash_line(text, node.start_mark.index, dash)
    end = _spans(text, scenes)[scene - 1][1]
    newline = _newline(text)
    lines = (text[start:start + dash] + " " + text[start + dash + 1:end]).split("\n")
    lines = [line.removesuffix("\r") for line in lines]  # a file can have both kinds of line ending
    name, value = node.value[at]
    first = text.count("\n", 0, start)
    if value.end_mark.line != name.start_mark.line:
        raise ValueError("The image is written over several lines.")
    at = name.start_mark.line - first
    image = lines.pop(at)
    above = []  # comments directly above the image stay above it
    while at and lines[at - 1].lstrip().startswith("#"):
        at -= 1
        above.insert(0, " " * dash + lines.pop(at).lstrip())
    if lines and not lines[0].strip():  # the dash had a line of its own
        lines.pop(0)
    margin = node.value[0][0].start_mark.column
    if len(names) == 1:
        lines.append(" " * margin + 'say: ""')
    lines = [" " * 4 + line if line.strip() else line for line in lines]
    setting = next((n for n, line in enumerate(lines) if line.strip() and not line.lstrip().startswith("#")), None)
    if setting is None:
        raise ValueError("The scene's settings were not found.")
    lines[setting] = " " * (margin + 2) + "- " + lines[setting][margin + 4:]
    lines = [*above, image[:dash] + "-" + image[dash + 1:], " " * margin + "steps:", *lines]
    return text[:start] + newline.join(lines) + text[end:]


def _braces_with_steps(text: str, node: MappingNode, image: int) -> str:
    spans = [(name.start_mark.index, _pair_end(text, name, value)) for name, value in node.value]
    edges = [node.start_mark.index, *(at for span in spans for at in span), node.end_mark.index]
    if any("#" in text[start:end] for start, end in zip(edges[::2], edges[1::2])):
        raise ValueError("Changing this would remove a comment.")
    pairs = [text[start:end] + _gap(text, end) for start, end in spans]
    picture = pairs.pop(image)
    scene = f"{{ {picture}, steps: [{{ {', '.join(pairs) or 'say: ' + _quoted('')} }}] }}"
    return text[:text.index("{", node.start_mark.index)] + scene + text[node.end_mark.index:]


def _newline(text: str) -> str:
    return "\r\n" if "\r\n" in text else "\n"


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
            end = _with_trailing_comments(text, _line_end(text, _end(text, item)), node.start_mark.column)
            spans.append((start, end - text[:end].endswith("\r")))
    # An item that repeats another through a YAML alias has that other item's place.
    if any(end < start for start, end in spans) or any(start < end for (_, end), (start, _) in zip(spans, spans[1:])):
        raise ValueError("These items share their text.")
    return spans


def _refuse_loose_comments(text: str, node: SequenceNode, spans: list[tuple[int, int]]) -> None:
    """Between items in brackets, nothing says which item a comment is about."""
    starts = [start for start, _ in spans[1:]] + [node.end_mark.index]
    if node.flow_style and any("#" in text[end:start] for (_, end), start in zip(spans, starts)):
        raise ValueError("A comment could end up beside the wrong item.")


def _with_trailing_comments(text: str, end: int, column: int) -> int:
    """The end of the last comment line after ``end`` that is indented further than ``column``, blank lines aside."""
    at = end
    while at < len(text):
        stop = _line_end(text, at + 1)
        line = text[at + 1:stop]
        if line.strip():
            if not line.lstrip().startswith("#") or len(line) - len(line.lstrip()) <= column:
                break
            end = stop
        at = stop
    return end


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
