# ss2vid

Turn screenshots and a config file into a narrated product demo video: smooth zooms, highlights, subtitles, title cards
and a logo. It is a Python library with a command line. Everything runs on your own computer, and rendering never uses
the network.

`examples/demo-video` is a complete sample. It is a walkthrough of `demo-app`, a small Streamlit app that runs the library.

Developed and tested on Windows 11 with Python 3.12. It needs Python 3.11 or later. Other systems are untested.

## Install

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
ss2vid voices --download
```

This installs the library, the voice and the demo app. For the library alone, use `pip install -e ".[kokoro]"` instead.

`ss2vid voices --download` downloads the voice model (about 350 MB, once) to `.cache/ss2vid` in your user folder. FFmpeg is
included with the Python packages.

Make the sample video:

```powershell
ss2vid render examples/demo-video/demo.yaml
```

If you change `demo-app`, one command takes the sample's screenshots again. See
[Filming the sample video](examples/demo-video/film/README.md).

## Your first video

Put a screenshot and this `demo.yaml` in a folder:

```yaml
scenes:
  - title: "My product"
  - image: dashboard.png
    say: "Your open alerts appear first."
```

Then run `ss2vid render demo.yaml`. You get `demo.mp4` and `demo.srt` beside it.

## Commands

| Command | What it does |
|---|---|
| `ss2vid render demo.yaml` | Makes the MP4 and SRT. `-o other.mp4` writes somewhere else. |
| `ss2vid preview demo.yaml` | Saves a still of every step in `preview/`, with focus areas outlined |
| `ss2vid validate demo.yaml` | Reports every problem without rendering |
| `ss2vid mark dashboard.png` | Drag a box on a screenshot to get its `focus` line, copied and ready to paste |
| `ss2vid voices` | Lists the voices. `--download` fetches the voice model. |

## Config

Paths are relative to the config file. Only `scenes` is required.

| Setting | Default | Notes |
|---|---|---|
| `output` | `demo.mp4` | |
| `size` | `[1920, 1080]` | Landscape 16:9 only |
| `fps` | `30` | 1 to 60 |
| `voice` | `{ engine: kokoro, name: af_heart, speed: 1.0 }` | Speed 0.5 to 2. `engine: silent` makes quick drafts without a voice. |
| `logo` | none | `{ image: logo.png, corner: top-right }`. Hidden on title cards. |
| `style` | | `accent`, `background` and `text` as `"#RRGGBB"`, and `font` as a path to a font file |

A scene is a **title card** or a **screenshot**.

```yaml
  - title: "My product"
    tagline: "A second, smaller line"     # optional
    say: "Welcome."                       # optional

  - image: dashboard.png
    steps:                                # several points on one screenshot
      - say: "Your open alerts appear first."
        focus: [100, 200, 600, 300]       # x, y, width, height in screenshot pixels
        effect: highlight
      - say: "Filter them here."
        focus: [900, 120, 200, 50]
        effect: [zoom, highlight]
```

With only one step, put its settings directly on the scene. Each step, and each title card where it makes sense, can have:

| Setting | Notes |
|---|---|
| `say` | The narration. Without it, the step stays for 3 seconds. |
| `focus` | The area that effects apply to |
| `effect` | `zoom`, `highlight`, `blur`, or a list of them |
| `subtitle` | `false` hides it. `{ text: ..., position: top }` changes it. By default it shows the narration at the bottom, or at the top when the bottom would cover the focus area. |
| `duration` | Total seconds, if you want more than the narration needs |

**If the voice mispronounces a name,** spell it by sound in `say` and correctly in `subtitle`:

```yaml
say: "Meet S S 2 vid."
subtitle: { text: "Meet ss2vid." }
```

## Sharp screenshots

Zooming needs spare pixels. Take screenshots of a 1920x1080 browser window at 2x scaling, which gives 3840x2160 images. In
Chrome or Edge: open the developer tools, turn on the device toolbar, set 1920 x 1080 with a pixel ratio of 2, then
choose "Capture screenshot" from its menu. `ss2vid validate` warns when a screenshot is too small or has a different shape.

## Use it from Python

```python
import ss2vid

project = ss2vid.load("demo.yaml")
for issue in project.validate():
    print(issue.level, issue.message)

ss2vid.preview(project, scene=2, step=1).save("still.png")    # needs no voice

project.set_text(2, 1, "say", "New narration.")
project.set_effects(2, 1, ["zoom", "highlight"], ss2vid.Box(100, 200, 600, 300))
project.add_scene(image="new.png", after=2)                   # or title="..."; add_step(3) adds an empty step
project.move_scene(3, 1)                                      # to first place; also move_step
project.remove_step(2, 1)                                     # also remove_scene
project.save()                                                # keeps your comments

result = ss2vid.render(project, on_progress=lambda stage, done: print(stage, done))
print(result.video, result.srt, result.duration)
```

- Scenes and steps count from 1.
- `render` can run in a background thread. Pass `should_cancel`, a function that returns `True` to stop it. An existing
  video is replaced only when the new one is complete.
- `save()` writes the changes made with the methods above: `set_...`, `add_...`, `move_...` and `remove_...`. After
  changing anything else, use `save("new.yaml")`.
- A project can also be built from `ss2vid.Project`, `Scene`, `Step` and `Box`.
- Errors raised on purpose are all `ss2vid.Ss2vidError`.

## The demo app

See [demo-app/README.md](demo-app/README.md).

## Tests

```powershell
pip install -r demo-app/requirements-dev.txt
pytest
cd demo-app; python -m pytest
```

## Licences

This repository has no licence yet. The Kokoro voice add-on requires two GPL-3.0 packages, which matters if you distribute
an application with the voice built in. See [docs/licences.md](docs/licences.md).
