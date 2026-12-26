import pytest
from PIL import Image

from ss2vid.config import load
from ss2vid.models import Box, ConfigError, Logo, Project, Scene, Step, Style, Subtitle, Voice


@pytest.fixture
def shot(tmp_path):
    def make(size=(3840, 2160), name="02-project.png"):
        path = tmp_path / name
        Image.new("RGB", size, "white").save(path)
        return path
    return make


def one(image, *steps, **options):
    return Project([Scene(title="Hi"), Scene(image=image, steps=list(steps) or [Step("hi")])], **options)


def only_issue(project):
    issues = project.validate()
    assert len(issues) == 1, issues
    return issues[0]


def test_focus_outside_image_message(shot):
    issue = only_issue(one(shot(), Step("a", Box(3800, 0, 80, 50))))
    assert issue.message == "Scene 2, step 1: focus extends 40 px past the right edge of 02-project.png (3840x2160)"
    assert (issue.level, issue.scene, issue.step, issue.field) == ("error", 2, 1, "focus")


@pytest.mark.parametrize("box, edge", [(Box(-5, 0, 50, 50), "5 px past the left"), (Box(0, -7, 50, 50), "7 px past the top"),
                                       (Box(0, 2150, 50, 50), "40 px past the bottom")])
def test_other_edges(shot, box, edge):
    assert edge in only_issue(one(shot(), Step("a", box))).message


def test_file_problems(shot, tmp_path):
    text = tmp_path / "text.png"
    text.write_text("not a picture")
    cut = shot(name="cut.png")
    cut.write_bytes(cut.read_bytes()[:200])
    good = shot()
    cases = [
        (one(tmp_path / "gone.png"), "gone.png was not found"),
        (one(text), "not a readable image"),
        (one(cut), "not a readable image"),
        (one(good, logo=Logo(tmp_path / "logo.png")), "logo"),
        (one(good, logo=Logo(text)), "logo"),
        (one(good, style=Style(font=tmp_path / "none.ttf")), "font"),
        (one(good, voice=Voice("nope")), "voice engine"),
        (one(good, output=tmp_path / "demo.avi"), ".mp4"),
    ]
    for project, words in cases:
        issue = only_issue(project)
        assert issue.level == "error" and words in issue.message


def test_projects_built_in_python_are_checked_too(shot):
    assert "at least one scene" in only_issue(Project([])).message
    assert "title or image" in only_issue(Project([Scene()])).message
    assert "zoom, highlight, blur" in only_issue(one(shot(), Step("a", Box(0, 0, 9, 9), ("spin",)))).message
    assert "needs a focus" in only_issue(one(shot(), Step("a", effects=("blur",)))).message


def test_warnings(shot, tmp_path):
    big, wide = shot(), shot((1920, 937), "wide.png")
    logo = Logo(shot((400, 200), "logo.png"))
    cases = [
        (one(wide), "background"),
        (one(big, Step("a", Box(100, 100, 50, 50), ("zoom",))), "higher-resolution"),
        (one(shot((800, 450), "small.png")), "higher-resolution"),
        (one(big, Step("Hello", Box(1400, 1900, 1000, 200), subtitle=Subtitle(position="bottom"))), "subtitle covers"),
        (one(big, Step("a", Box(3500, 60, 300, 100)), logo=logo), "logo covers"),
        (one(big, Step("Party 🎉")), "🎉"),
    ]
    for project, words in cases:
        issue = only_issue(project)
        assert issue.level == "warning" and words in issue.message


def test_clean_project_has_no_issues(shot):
    logo = Logo(shot((400, 200), "logo.png"))
    step = Step("Café – “quoted” text", Box(1000, 1000, 1200, 100), ("zoom", "highlight"))
    assert one(shot(), step, logo=logo).validate() == []


def test_structural_and_file_problems_are_reported_together(tmp_path, shot):
    shot(name="b.png")
    path = tmp_path / "demo.yaml"
    path.write_text("scenes:\n  - {image: a.png, efect: zoom}\n  - {image: gone.png}\n"
                    "  - {image: b.png, focus: [4000, 0, 10, 10]}", encoding="utf-8")
    with pytest.raises(ConfigError) as e:
        load(path)
    assert [i.scene for i in e.value.issues] == [1, 2, 3]
