"""Change one value in the text of a config file, leaving every other character alone.

A YAML writer would re-indent the file and drop some comments. Here YAML only says where each value is.
"""
from __future__ import annotations

import json
import re

from ruamel.yaml import YAML
from ruamel.yaml.nodes import MappingNode, Node, ScalarNode

# A new line goes after the first of these that the scene or step has.
AFTER = {"focus": ("say", "image"), "effect": ("focus", "say", "image"),
         "tagline": ("title",), "say": ("tagline", "title", "image"), "subtitle": ("say", "tagline", "title", "image")}


def edit_text(text: str, scene: int, step: int | None, field: str, value: str | None) -> str:
    """``text`` with one title, tagline, say or subtitle changed. None clears it."""
    node = _find(text, scene, step)
    if field != "subtitle":
        return _set(text, node, field, None if value is None else _quoted(value))

    subtitle = _child(node, "subtitle")
    if not isinstance(subtitle, MappingNode):
        return text if value is None else _set(text, node, field, f"{{ text: {_quoted(value)} }}")
    if value is not None:
        return _set(text, subtitle, "text", _quoted(value))
    name = next(name for name, _ in node.value if name.value == "subtitle")
    start, end = name.end_mark.index, _end(text, subtitle)
    if len(subtitle.value) == 1 and "#" not in text[start:end]:
        return _set(text, node, "subtitle", None)
    return _set(text, subtitle, "text", None)


def edit_step(text: str, scene: int, step: int, key: str, value: str | None) -> str:
    """``text`` with one step setting replaced by ``value``, written as YAML. None removes the setting."""
    return _set(text, _find(text, scene, step), key, value)


def _find(text: str, scene: int, step: int | None) -> MappingNode:
    node = _child(YAML().compose(text), "scenes").value[scene - 1]
    steps = _child(node, "steps")
    return node if step is None or steps is None else steps.value[step - 1]


def _child(node: MappingNode, key: str) -> Node | None:
    return next((value for name, value in node.value if name.value == key), None)


def _quoted(value: str) -> str:
    """A double-quoted YAML string on one line. Letters and emoji stay readable."""
    return re.sub("[\x7f-\x9f\u2028\u2029\ufeff]", lambda m: f"\\u{ord(m[0]):04x}", json.dumps(value, ensure_ascii=False))


def _set(text: str, node: MappingNode, key: str, new: str | None) -> str:
    names = [name.value for name, _ in node.value]
    if key not in names:
        return text if new is None else _insert(text, node, key, new)
    at = names.index(key)
    name, value = node.value[at]
    colon = text.index(":", name.end_mark.index) + 1
    start = colon if _is_empty(value) else value.start_mark.index
    end = _pair_end(text, name, value)
    if not isinstance(value, ScalarNode) and "#" in text[start if new is not None else colon:end]:
        raise ValueError("Changing this would remove a comment.")
    if new is not None:
        return text[:start] + (" " if start == colon else "") + new + text[end:]
    if node.flow_style:
        if at + 1 < len(names):
            return text[:name.start_mark.index] + text[node.value[at + 1][0].start_mark.index:]
        begin = _pair_end(text, *node.value[at - 1]) if at else name.start_mark.index
        return text[:begin] + _gap(text, begin) + text[end:]
    line = text.rfind("\n", 0, name.start_mark.index) + 1
    following = _line_end(text, end)
    if len(names) > 1 and not text[line:name.start_mark.index].strip() and not text[end:following].strip():
        return text[:line] + text[following + 1:]
    return text[:colon] + text[end:]  # keep the name, because of a comment or a list dash on its line


def _insert(text: str, node: MappingNode, key: str, new: str) -> str:
    pairs = {name.value: (name, value) for name, value in node.value}
    after = next((pairs[name] for name in AFTER.get(key, ()) if name in pairs), None)
    if node.flow_style:
        if after:
            at = _pair_end(text, *after)
            return f"{text[:at]}{_gap(text, at)}, {key}: {new}{text[at:]}"
        at = text.index("{", node.start_mark.index) + 1
        return f"{text[:at]} {key}: {new}{', ' if pairs else ' '}{text[at:].lstrip(' ')}"
    newline = "\r\n" if "\r\n" in text else "\n"
    first = node.value[0][0].start_mark
    if after:
        at = _line_end(text, _pair_end(text, *after))
        at -= text[:at].endswith("\r")
        return f"{text[:at]}{newline}{' ' * first.column}{key}: {new}{text[at:]}"
    return f"{text[:first.index]}{key}: {new}{newline}{' ' * first.column}{text[first.index:]}"


def _gap(text: str, at: int) -> str:
    """Inside braces, a name without a value needs a space after its colon."""
    return " " if text[at - 1] == ":" else ""


def _is_empty(value: Node) -> bool:
    return isinstance(value, ScalarNode) and value.value == "" and value.style is None


def _line_end(text: str, at: int) -> int:
    end = text.find("\n", at)
    return len(text) if end < 0 else end


def _pair_end(text: str, name: Node, value: Node) -> int:
    """Where a value's own text ends, before any space, comment or blank line that follows it."""
    if value.start_mark.index < name.end_mark.index:  # *name, whose value is written further up
        alias = re.compile(r"\s*:\s*\*[^\s,\[\]{}]+").match(text, name.end_mark.index)
        if not alias:
            raise ValueError("The end of this setting was not found.")
        return alias.end()
    if _is_empty(value):
        return text.index(":", name.end_mark.index) + 1
    if isinstance(value, ScalarNode) and value.style in ("|", ">"):
        end = _line_end(text, value.start_mark.index)
        at = end + 1
        while at < len(text):  # the block goes on while lines are blank or further in than its name
            stop = _line_end(text, at)
            line = text[at:stop]
            if line.strip():
                if len(line) - len(line.lstrip(" ")) <= name.start_mark.column:
                    break
                end = stop
            at = stop + 1
        return end - text[:end].endswith("\r")
    return _end(text, value)


def _end(text: str, node: Node) -> int:
    if isinstance(node, ScalarNode) or node.flow_style or not node.value:
        return node.end_mark.index
    last = node.value[-1]
    if isinstance(last, Node) and last.start_mark.index < node.value[max(len(node.value) - 2, 0)].start_mark.index:
        raise ValueError("The list ends in a value that is written further up.")
    return _pair_end(text, *last) if isinstance(node, MappingNode) else _end(text, last)
