# ss2vid

Turn screenshots into a narrated product demo video: smooth zooms, highlights, subtitles, title cards and a logo.
Make and edit your videos in the ss2vid app, a Streamlit app that opens in your browser. Everything runs on your own
computer. ss2vid never sends your screenshots or narration anywhere. No need for a paid LLM service, because the voice is
generated locally.

This one-minute video was made with ss2vid itself:

https://github.com/user-attachments/assets/a28cfb16-a004-419e-9214-62f5d995e919

Each video is described in a plain text config file, which the app writes for you. You can also edit that file yourself
and use the [command line](#without-the-app) or [Python](#use-it-from-python). Or
[let your coding assistant make the video](#let-your-coding-assistant-make-it).

> 💡 Developed and tested on Windows 11 with Python 3.12. It needs Python 3.11 or later. Other systems are untested.

## Install

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
ss2vid voices --download
```

This installs the app, the library and the voice. For the library and voice without the app, use
`pip install -e ".[kokoro]"` instead.

`ss2vid voices --download` downloads the voice model (about 350 MB, once) to `.cache/ss2vid` in your user folder. FFmpeg is
included with the Python packages.

## Make a video in the app

Start the app from the `demo-app` folder. It opens in your browser:

```powershell
cd demo-app
streamlit run app.py
```

If you open a new terminal later, run `.\.venv\Scripts\Activate.ps1` in the main folder first.

Then work through the pages in the sidebar:

1. **Project:** choose **New project**, give it a name and add your screenshots. You get a title card, and a scene for each
   screenshot.
2. **Arrange Scenes:** add, remove and re-order scenes. To make several points on one screenshot, split its scene into steps.
3. **Edit Scenes:** type the narration, which becomes the subtitle too. Add `zoom`, `highlight` or `blur` to guide the
   viewer's eye. The preview updates as you go. Choose **Save** when you're happy with it.
4. **Generate:** choose **Generate video**, then watch it, or download it with its subtitles.

![The Edit Scenes page, with the narration and effects of a scene beside its preview](examples/demo-video/08-effects.png)

**To choose where an effect goes,** run this in a second terminal in the main folder, with your own project and file name:

```powershell
ss2vid mark "examples/My product/dashboard.png"
```

Drag a box on the screenshot, then paste the copied line into **Focus area** on the Edit Scenes page.

**Some settings are only in the config file:** the voice and its speed, the logo, the colours and font, hiding or moving a
subtitle, and how long a step lasts. Save your changes in the app first, then edit `demo.yaml` in the project's folder,
using the [config settings](#config). The app uses the new file the next time you open a page.

Your projects and videos are kept in `examples/`, one folder each. Git ignores them all except the sample. The app has no
login, so it only accepts connections from your own computer.

For more about the app, including how to keep projects in another folder, see [demo-app/README.md](demo-app/README.md).

## Let your coding assistant make it

With the ss2vid skill, a coding assistant such as Claude Code or GitHub Copilot makes the video of your web app for you. It reads the
app's code and documentation, looks at it running, and proposes a story: the scenes, the narration and the effects. **You correct the
story first.** Then it takes the screenshots, writes `demo.yaml`, checks the result and makes the video. When your app changes, one
command takes the screenshots again.

Get the skill, and copy it to your assistant's folder. To update it later, delete `ss-2-vid` and do the same again.

```powershell
git clone --depth 1 https://github.com/dineshvelhal/ss-2-vid
```

For Claude Code:

```powershell
New-Item -ItemType Directory -Force "$HOME\.claude\skills"
Copy-Item -Recurse -Force ss-2-vid\skills\ss2vid "$HOME\.claude\skills\"
```

For GitHub Copilot:

```powershell
New-Item -ItemType Directory -Force "$HOME\.copilot\skills"
Copy-Item -Recurse -Force ss-2-vid\skills\ss2vid "$HOME\.copilot\skills\"
```

Then open your own app's folder in the assistant and ask, for example: "Make a demo video of this app for new customers." The assistant
installs what it needs, after asking you. You need Python 3.11 or later, and Microsoft Edge or Google Chrome.

- **Privacy:** ss2vid runs on your computer, but your assistant may not. If it runs in the cloud, it receives the code, screenshots and
  narration it works with.
- **Sign-in:** if your app needs one, you sign in yourself in a window that opens. The assistant never needs your password.
- **Web apps only.** For other apps, take the screenshots yourself, and ask the assistant for the rest.
- Tried with Claude. Not tested with GitHub Copilot yet.

## Sharp screenshots

Zooming needs spare pixels. Take screenshots of a 1920x1080 browser window at 2x scaling, which gives 3840x2160 images. In
Chrome or Edge: open the developer tools, turn on the device toolbar, set 1920 x 1080 with a pixel ratio of 2, then
choose "Capture screenshot" from its menu. `ss2vid validate` warns when a screenshot is too small or has a different shape.

## Without the app

You can write the config file yourself and use the command line. Put a screenshot and this `demo.yaml` in a folder:

```yaml
scenes:
  - title: "My product"
  - image: dashboard.png
    say: "Your open alerts appear first."
```

Then run `ss2vid render demo.yaml`. You get `demo.mp4` and `demo.srt` beside it.

If that folder is inside `examples/`, the project appears in the app too.

### Commands

| Command | What it does |
|---|---|
| `ss2vid render demo.yaml` | Makes the MP4 and SRT. `-o other.mp4` writes somewhere else. |
| `ss2vid preview demo.yaml` | Saves a still of every step in `preview/`, with focus areas outlined |
| `ss2vid validate demo.yaml` | Reports every problem without rendering |
| `ss2vid mark dashboard.png` | Drag a box on a screenshot to get its `focus` line, copied and ready to paste |
| `ss2vid voices` | Lists the voices. `--download` fetches the voice model. |

### Config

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

## The sample video

`examples/demo-video` is a complete sample: a walkthrough of the app, made with ss2vid itself. To make its video, choose
`demo-video` on the Project page and generate it, or run this in the main folder:

```powershell
ss2vid render examples/demo-video/demo.yaml
```

If you change the app, one command takes the sample's screenshots again. See
[Filming the sample video](examples/demo-video/film/README.md).

## Tests

```powershell
pip install -r demo-app/requirements-dev.txt
pytest
cd demo-app; python -m pytest
```

Tests that open a browser are skipped without Playwright (`pip install playwright`) and Edge or Chrome.

## Licences

ss2vid is available under the [MIT licence](LICENSE). The Kokoro voice add-on requires two GPL-3.0 packages, which matters if you distribute
an application with the voice built in. See [docs/licences.md](docs/licences.md).
