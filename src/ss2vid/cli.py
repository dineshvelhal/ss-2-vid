"""The ``ss2vid`` command."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import mark
from .config import load
from .models import ConfigError, Issue, Ss2vidError
from .render import preview, render
from .voice import get_engine

STAGES = {"voice": "Voice", "pictures": "Pictures", "finishing": "Finishing"}


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")  # older Windows consoles can't show every character
    args = _parser().parse_args(argv)
    try:
        return args.run(args)
    except ConfigError as e:
        _show(e.issues)
    except Ss2vidError as e:
        print(f"Error: {e}", file=sys.stderr)
    except KeyboardInterrupt:
        print("\nCancelled.", file=sys.stderr)
        return 130
    return 1


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="ss2vid", description="Turn screenshots into a narrated demo video.")
    commands = parser.add_subparsers(required=True, metavar="command")

    def add(name, run, text):
        command = commands.add_parser(name, help=text, description=text)
        command.set_defaults(run=run)
        return command

    command = add("render", _render, "Make the video and its SRT subtitles.")
    command.add_argument("config", type=Path)
    command.add_argument("-o", "--output", type=Path, help="video file to write instead of the one in the config")
    add("preview", _preview, "Save a still of every step in a 'preview' folder beside the config, with focus areas "
                             "outlined.").add_argument("config", type=Path)
    add("validate", _validate, "Report every problem without rendering.").add_argument("config", type=Path)
    add("mark", _mark, "Drag a box on a screenshot to get its focus line.").add_argument("image", type=Path)
    command = add("voices", _voices, "List the voices, or download the voice model.")
    command.add_argument("--engine", default="kokoro")
    command.add_argument("--download", action="store_true", help="download the voice model (about 350 MB, once)")
    return parser


def _show(issues: list[Issue]) -> None:
    for issue in issues:
        print(f"{issue.level.title()}: {issue.message}", file=sys.stderr)


def _progress(labels: dict[str, str]):
    """Show one updating percentage per stage; without a console, one line per stage."""
    live, last = sys.stdout.isatty(), None

    def report(stage: str, fraction: float) -> None:
        nonlocal last
        now = (stage, int(fraction * 100))
        if now == last:
            return
        label = labels.get(stage, stage)
        if live:
            if last and last[0] != stage:
                print()
            print(f"\r{label}: {now[1]}%", end="", flush=True)
        elif not last or last[0] != stage:
            print(f"{label}...", flush=True)
        last = now
    return report


def _render(args) -> int:
    result = render(load(args.config), args.output, _progress(STAGES))
    if sys.stdout.isatty():
        print()
    _show(result.warnings)
    print(f"Video:     {result.video} ({result.duration:.1f} s)\nSubtitles: {result.srt}")
    return 0


def _preview(args) -> int:
    project = load(args.config)
    folder = args.config.resolve().parent / "preview"
    folder.mkdir(exist_ok=True)
    for i, scene in enumerate(project.scenes, start=1):
        for j in range(1, len(scene.steps) + 1):
            preview(project, i, j, outline=True).save(folder / f"scene-{i:02}-step-{j}.png")
    print(f"Stills saved in {folder}")
    return 0


def _validate(args) -> int:
    issues = load(args.config).validate()
    _show(issues)
    if not issues:
        print("No problems found.")
    return int(any(issue.level == "error" for issue in issues))


def _mark(args) -> int:
    mark.run(args.image)
    return 0


def _voices(args) -> int:
    engine = get_engine(args.engine)
    if args.download:
        engine.download(_progress({}))
        if sys.stdout.isatty():
            print()
        print("The voice model is ready.")
        return 0
    engine.check()
    print("\n".join(engine.voices()) or "This engine has no named voices.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
