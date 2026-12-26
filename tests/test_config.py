import pytest

from ss2vid.config import load
from ss2vid.models import Box, ConfigChangedError, ConfigError, Project, Scene, Step, Subtitle

DESIGN_EXAMPLE = """\
output: demo.mp4
size: [1920, 1080]
fps: 30
voice: { engine: kokoro, name: af_heart, speed: 1.0 }
logo: { image: logo.png, corner: top-right }        # optional
style: { accent: "#3B82F6", background: "#0F172A", text: "#FFFFFF", font: null }

scenes:
  - title: "ss2vid"
    tagline: "Screenshots in, demo video out"
    say: "Here's how to turn screenshots into a demo."

  - image: 02-project.png
    steps:
      - say: "Every scene is listed in order."
        focus: [100, 200, 600, 300]
        effect: highlight
      - say: "Focus areas are marked for you."
        focus: [900, 120, 200, 50]
        effect: [zoom, highlight]
        subtitle: { text: "Focus areas are marked", position: top }

  - image: 03-generate.png          # short form: one step
    say: "One click makes the video."
    focus: [820, 410, 240, 60]
    effect: zoom
"""


@pytest.fixture
def write(tmp_path):
    def _write(text):
        path = tmp_path / "demo.yaml"
        path.write_text(text, encoding="utf-8")
        return path
    return _write


def test_loads_the_design_example(write, tmp_path):
    project = load(write(DESIGN_EXAMPLE))
    title, listed, generate = project.scenes
    assert title.title == "ss2vid" and title.tagline == "Screenshots in, demo video out" and len(title.steps) == 1
    assert title.steps[0].say == "Here's how to turn screenshots into a demo."
    assert listed.image == tmp_path / "02-project.png"
    assert listed.steps[0].effects == ("highlight",)
    assert listed.steps[1].effects == ("zoom", "highlight")
    assert listed.steps[1].subtitle == Subtitle("Focus areas are marked", "top")
    assert generate.steps == [Step("One click makes the video.", Box(820, 410, 240, 60), ("zoom",))]
    assert project.output == tmp_path / "demo.mp4" and project.logo.image == tmp_path / "logo.png"
    assert project.voice.name == "af_heart" and project.size == (1920, 1080)


@pytest.mark.parametrize("yaml, message", [
    ("scenes: []", "at least one scene"),
    ("fps: 30", "at least one scene"),
    ("- a", "settings"),
    ("scenes: [{title: A, image: a.png}]", "either title or image"),
    ("scenes: [{say: hello}]", "either title or image"),
    ("scenes: [{image: a.png, say: x, steps: [{say: y}]}]", "either steps or"),
    ("scenes: [{image: a.png, steps: []}]", "at least one step"),
    ("scenes: [{title: A, focus: [1, 1, 1, 1]}]", "title card"),
    ("scenes: [{image: a.png, efect: zoom}]", "did you mean 'effect'"),
    ("scens: []\nscenes: [{title: A}]", "did you mean 'scenes'"),
    ("scenes: [{image: a.png, effect: spin, focus: [1,1,1,1]}]", "zoom, highlight, blur"),
    ("scenes: [{image: a.png, effect: zoom}]", "needs a focus"),
    ("scenes: [{image: a.png, focus: [1, 2, 3]}]", "x, y, width, height"),
    ("scenes: [{image: a.png, focus: [1, 2, 0, 5]}]", "x, y, width, height"),
    ("scenes: [{title: A, subtitle: Hello}]", "tagline"),
    ("scenes: [{image: a.png, subtitle: {position: left}}]", "auto, top, bottom"),
    ("scenes: [{image: a.png, duration: -1}]", "duration"),
    ("scenes: [{image: a.png, say: [a]}]", "must be text"),
    ("size: [1080, 1920]\nscenes: [{title: A}]", "landscape 16:9"),
    ("size: [321, 181]\nscenes: [{title: A}]", "even"),
    ("fps: 0\nscenes: [{title: A}]", "fps"),
    ("style: {accent: bluish}\nscenes: [{title: A}]", "#RRGGBB"),
    ("voice: {speed: 9}\nscenes: [{title: A}]", "0.5 and 2"),
    ("logo: {corner: top-left}\nscenes: [{title: A}]", "image"),
    ("scenes: [{title: A}", "line"),
])
def test_structural_errors(write, yaml, message):
    with pytest.raises(ConfigError) as e:
        load(write(yaml))
    assert any(message in issue.message for issue in e.value.issues), str(e.value)


def test_missing_config(tmp_path):
    with pytest.raises(ConfigError, match="not found"):
        load(tmp_path / "nope.yaml")


def test_reports_all_problems_at_once(write):
    with pytest.raises(ConfigError) as e:
        load(write("scenes:\n  - {image: a.png, effect: spin}\n  - {image: b.png, steps: [{say: ok}, {effect: zoom}]}"))
    assert {(i.scene, i.step) for i in e.value.issues} >= {(1, 1), (2, 2)}
    assert any(i.message.startswith("Scene 2, step 2: ") for i in e.value.issues)


def test_blank_say_means_no_narration(write):
    assert load(write('scenes: [{title: A, say: "  "}]')).scenes[0].steps[0].say is None


def test_edit_keeps_comments_order_and_unicode(write):
    path = write('# keep me\nscenes:\n  - title: "Café “demo” 🎬"   # and me\n    say: old\n')
    project = load(path)
    project.set_text(1, 1, "say", "naïve – new")
    project.save()
    text = path.read_text(encoding="utf-8")
    assert "# keep me" in text and "# and me" in text and "Café “demo” 🎬" in text
    assert load(path).scenes[0].steps[0].say == "naïve – new"


def test_edits_reach_steps_and_short_form(write):
    path = write(DESIGN_EXAMPLE)
    project = load(path)
    project.set_text(2, 2, "say", "Second")
    project.set_text(2, 1, "subtitle", "Shown instead")
    project.set_text(3, 1, "say", "")
    project.set_text(1, None, "tagline", None)
    project.save()
    again = load(path)
    assert again.scenes[1].steps[1].say == "Second"
    assert again.scenes[1].steps[0].subtitle.text == "Shown instead"
    assert again.scenes[2].steps[0].say is None and again.scenes[0].tagline is None
    assert again == project


def test_save_refuses_when_file_changed(write):
    path = write("scenes: [{title: A}]")
    project = load(path)
    path.write_text("scenes: [{title: Outside}]", encoding="utf-8")
    project.set_text(1, None, "title", "Mine")
    with pytest.raises(ConfigChangedError):
        project.save()
    assert "Outside" in path.read_text(encoding="utf-8")


def test_saving_twice_works(write):
    path = write("scenes: [{title: A}]")
    project = load(path)
    for title in ("B", "C"):
        project.set_text(1, None, "title", title)
        project.save()
    assert load(path).scenes[0].title == "C"


def test_clearing_subtitle_restores_default(write):
    path = write("scenes: [{image: a.png, say: hi, subtitle: {text: x, position: top}}]")
    project = load(path)
    project.set_text(1, 1, "subtitle", "")
    project.save()
    assert load(path).scenes[0].steps[0].subtitle == Subtitle(None, "top")


def test_subtitle_text_shows_a_hidden_subtitle(write):
    path = write("scenes: [{image: a.png, say: hi, subtitle: false}]")
    project = load(path)
    assert not project.scenes[0].steps[0].subtitle.visible
    project.set_text(1, 1, "subtitle", "")
    assert not project.scenes[0].steps[0].subtitle.visible
    project.set_text(1, 1, "subtitle", "Hello")
    project.save()
    assert load(path).scenes[0].steps[0].subtitle == Subtitle("Hello")


def test_invalid_edits_are_rejected(write):
    project = load(write(DESIGN_EXAMPLE))
    for args in [(1, None, "title", " "), (2, None, "title", "x"), (9, 1, "say", "x"), (2, 3, "say", "x"),
                 (1, 1, "nope", "x")]:
        with pytest.raises(ValueError):
            project.set_text(*args)


def test_project_built_in_python_can_be_saved(tmp_path):
    project = Project([Scene(title="Hi"), Scene(image=tmp_path / "a.png", steps=[
        Step("One", Box(1, 2, 3, 4), ("zoom", "blur"), Subtitle(position="top"), 4.0), Step(subtitle=Subtitle(visible=False))])],
        output=tmp_path / "demo.mp4")
    with pytest.raises(ValueError):
        project.save()
    project.set_text(1, None, "title", "Hello")
    project.save(tmp_path / "new.yaml")
    assert load(tmp_path / "new.yaml") == project
    assert "a.png" in (tmp_path / "new.yaml").read_text(encoding="utf-8")
    assert str(tmp_path) not in (tmp_path / "new.yaml").read_text(encoding="utf-8")


COMMENTED = """\
# top note
scenes:
  - title: A   # a title
    tagline: B  # a tagline

  # ---- Scene 2 ----
  - image: a.png
    steps:
      # step one
      - say: One
        subtitle:
          # on top
          text: Shown
          position: top   # not at the bottom
      # step two
      - say: Two  # said last
        # about the area
        focus: [1, 2, 3, 4]
      # step three
      - { say: Three }  # short
  # ---- Scene 3 ----
  - image: b.png
    say: |
      Several
      lines

  # ---- Scene 4 ----
  - image: c.png
    say: Last  # words
# the end
fps: 30
"""


@pytest.mark.parametrize("edits", [
    [(1, None, "tagline", None)],
    [(1, None, "tagline", None), (1, None, "tagline", "Back")],
    [(1, 1, "say", "Hello")],
    [(1, 1, "say", "Hello"), (1, 1, "subtitle", "Hi")],
    [(2, 1, "subtitle", "Other")],
    [(2, 1, "subtitle", None)],
    [(2, 1, "say", None)],
    [(2, 2, "say", None)],
    [(2, 2, "subtitle", "New")],
    [(2, 3, "subtitle", "New")],
    [(3, 1, "say", "One line")],
    [(3, 1, "say", None)],
    [(3, 1, "subtitle", "New")],
    [(4, 1, "say", None)],
    [(4, 1, "subtitle", "New")],
    [(4, 1, "subtitle", "New"), (4, 1, "subtitle", None)],
])
def test_edits_keep_every_comment_in_its_place(write, edits):
    path = write(COMMENTED)
    project = load(path)
    for edit in edits:
        project.set_text(*edit)
    project.save()
    text = path.read_text(encoding="utf-8")
    comments = [line[line.index("#"):] for line in COMMENTED.splitlines() if "#" in line]
    assert [line[line.index("#"):] for line in text.splitlines() if "#" in line] == comments
    assert load(path) == project
    # Heading comments still come right before the scene or step they describe.
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    for heading, start in [("# ---- Scene 2 ----", "- image: a.png"), ("# ---- Scene 3 ----", "- image: b.png"),
                           ("# ---- Scene 4 ----", "- image: c.png"), ("# step two", "- say:"), ("# the end", "fps:")]:
        assert lines[lines.index(heading) + 1].startswith(start)


@pytest.mark.parametrize("change", [lambda t: t, lambda t: t.replace("\n", "\r\n"), lambda t: "\ufeff" + t])
def test_save_changes_only_the_edited_line(write, change):
    path = write("")
    before = change(DESIGN_EXAMPLE + COMMENTED.split("scenes:\n")[1].split("# the end")[0]).encode("utf-8")
    path.write_bytes(before)
    project = load(path)
    project.save()
    assert path.read_bytes() == before
    project.set_text(1, None, "tagline", 'Say "hi" \\ 🎬')
    project.save()
    old, new = before.split(b"\n"), path.read_bytes().split(b"\n")
    assert len(old) == len(new) and [n for n in range(len(old)) if old[n] != new[n]] == [9]
    assert load(path) == project


@pytest.mark.parametrize("scene", [
    "{title: A}", "{title: A, tagline: }", "{title: A, duration: }", "{title: A, duration: , say: x}", "{title: A, say: , tagline: x}", "{image: a.png, subtitle: {}}",
    "{image: a.png, steps: [{focus: [1, 2, 3, 4]}, {say: x}]}", "\n    image: a.png\n    steps:\n    - duration: 4",
    "\n    image: a.png\n    say: >\n      folded\n      words", "\n    title: A\n    say:\n    tagline: x",
    "\n    image: a.png\n    subtitle:\n      text: 'it''s'", "\n    image: a.png\n    say: plain\n      goes on",
    "\n    title: A\n    subtitle: false",
])
def test_any_layout_can_be_edited_and_cleared(write, scene):
    path = write(f"scenes:\n  - {scene}\n  - title: Next")
    for value in ("New: #1, {x} 'y'", "Two\nlines", None, "Again"):
        for field in ("say", "subtitle", "tagline"):
            project = load(path)
            if field != "tagline" or project.scenes[0].title:
                project.set_text(1, 1, field, value)
                project.save()
                assert load(path) == project


def test_text_shared_between_steps_is_refused(write):
    path = write("scenes:\n  - title: &name A\n    say: *name\n")
    project = load(path)
    with pytest.raises(ValueError, match="in the file"):
        project.set_text(1, None, "title", "B")
    assert project.scenes[0].title == "A"
