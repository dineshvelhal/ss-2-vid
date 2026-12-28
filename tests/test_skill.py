"""The skill for coding assistants: its config reference must match what ss2vid accepts."""
import re
import textwrap
from pathlib import Path

import pytest

import ss2vid
from ss2vid.config import (CARD_KEYS, CORNERS, EFFECTS, LOGO_KEYS, POSITIONS, PROJECT_KEYS, SCENE_KEYS, STYLE_KEYS,
                           SUBTITLE_KEYS, VOICE_KEYS)

SKILL = Path(__file__).parents[1] / "skills" / "ss2vid"
ALL = {*PROJECT_KEYS, *VOICE_KEYS, *LOGO_KEYS, *STYLE_KEYS, *SUBTITLE_KEYS, *CARD_KEYS, *SCENE_KEYS, *EFFECTS, *POSITIONS,
       *CORNERS}


def code_blocks(language):
    """Every example in this language, as (file name, text)."""
    pattern = re.compile(rf"^( *)```{language}\n(.*?)^\1```", re.MULTILINE | re.DOTALL)
    return [(file.name, textwrap.dedent(text)) for file in sorted(SKILL.rglob("*.md"))
            for _, text in pattern.findall(file.read_text(encoding="utf-8"))]


@pytest.mark.parametrize("word", sorted(ALL))
def test_every_setting_is_described(word):
    assert f"`{word}`" in (SKILL / "references" / "config.md").read_text(encoding="utf-8")


def test_every_yaml_example_loads(tmp_path):
    examples = code_blocks("yaml")
    assert len(examples) >= 5
    for name, text in examples:
        if text.startswith("- "):
            text = "scenes:\n" + textwrap.indent(text, "  ")
        elif "scenes:" not in text:
            text += '\nscenes:\n  - title: "Hello"\n'
        config = tmp_path / "demo.yaml"
        config.write_text(text, encoding="utf-8")
        try:
            ss2vid.load(config)
        except ss2vid.ConfigError as e:
            pytest.fail(f"{name}: {e}\n{text}")


def test_frontmatter():
    _, front, _ = (SKILL / "SKILL.md").read_text(encoding="utf-8").split("---\n", 2)
    fields = dict(line.split(": ", 1) for line in front.splitlines())
    assert set(fields) == {"name", "description"}
    assert fields["name"] == "ss2vid" == SKILL.name  # Copilot in VS Code ignores a skill whose folder has another name
    assert 1 <= len(fields["description"]) <= 1024
    assert ": " not in fields["description"]  # it would no longer be plain YAML text


def test_skill_is_short():
    assert len((SKILL / "SKILL.md").read_text(encoding="utf-8").splitlines()) < 200


def test_links_exist():
    links = [(file, link) for file in SKILL.rglob("*.md")
             for link in re.findall(r"\]\(([^)#]+)", file.read_text(encoding="utf-8")) if "://" not in link]
    assert links
    for file, link in links:
        target = (file.parent / link).resolve()
        assert target.is_file() and target.is_relative_to(SKILL), f"{file.name} links to {link}"


def test_python_examples_compile():
    examples = code_blocks("python")
    assert examples
    for name, text in examples:
        compile(text, name, "exec")
