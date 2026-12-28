# ss2vid: design

Status: awaiting approval. Nothing is built yet.
Date: 2026-12-25
Builds on the original brief, `SPEC.md`. Where they differ, this document wins; see "Changes from the brief".

Items marked **(my call)** were filled in while writing and have not been discussed or explicitly agreed.

## 1. Intent

A reusable Python library, with a command line, that turns ordered screenshots and a config file into a narrated product demo video. It will be used to make demos for a variety of apps. The result should look like a polished walkthrough, not a slideshow.

The repo also contains a small Streamlit app. It demonstrates the library by running it, and it is the subject of the library's own sample video.

## 2. Goals, non-goals and anti-goals

**Goals**

- One command, one function call or one button turns a project into an MP4.
- Voice, visuals and subtitles stay in sync to the last scene.
- Movement is smooth, and text stays sharp.
- Changing one line and re-running updates the video correctly.
- Everything except the one-time voice download works offline.

**Non-goals for version 1**

- Vertical video, languages other than English, background music
- Moving cursor, click ripples, finding focus areas by OCR, drafting configs with a vision model
- Capturing screenshots or driving a live app in the library. [A skill for coding assistants](2026-12-27-assistant-skill-design.md) does this outside it.
- In the app: uploading, reordering or cropping screenshots, or drawing focus boxes
- Hosting the app or running it for many users

**Anti-goals: it has failed if**

- the app grows into a video editor
- video logic lives in the app instead of the library
- a render silently produces something wrong, such as a cut-off line or a hidden focus area
- narration text is sent to an online service

## 3. Constraints

- Free tools only. Python 3.11 or later **(my call)**.
- Developed and tested on Windows 11. Avoid Windows-only code, but do not claim other systems work until tested.
- Input is still images: PNG or JPEG.
- Output is 1920x1080 at 30 fps by default, H.264 video with AAC audio. Other landscape 16:9 sizes are allowed.

## 4. Approaches considered

| | A. FFmpeg filters | B. Python draws, FFmpeg encodes | C. Browser animation |
|---|---|---|---|
| Speed | Fastest | Slower | Slow |
| Smooth movement | Needs workarounds | Yes | Yes |
| Adding and testing effects | Hard | Easy | Easy |
| Installation | Light | Light | Heavy: browser, probably Node |

**Chosen: B.** It gives smooth movement, a fixed logo, small testable effects, accurate progress, and previews drawn by the same code as the video. The cost is render time, reduced by reusing the previous picture whenever nothing on screen has changed. That covers most of a demo, because the view is still while each line is spoken.

## 5. Repo layout

```
ss-2-vid/
  pyproject.toml
  src/ss2vid/
  tests/
  examples/
    demo-video/        screenshots, logo, demo.yaml (the sample project)
  demo-app/            Streamlit app; not part of the installed package
  docs/
```

The library never imports from `demo-app/`.

## 6. Config file

```yaml
output: demo.mp4
size: [1920, 1080]
fps: 30
voice: { engine: kokoro, name: <voice-name>, speed: 1.0 }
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
```

### Rules

- Paths are relative to the config file.
- A scene is either a title card (`title`) or a screenshot (`image`), never both.
- A screenshot scene has either `steps` or the short form, never both.
- `focus` is `[x, y, width, height]` in pixels of the original screenshot.
- `effect` is one of `zoom`, `highlight`, `blur`, or a list of them. Any effect requires `focus`. No effect means a still, full view.
- `subtitle` defaults to the `say` text. `subtitle: false` hides it. `text` and `position` can be set separately. `position` is `auto` (default), `top` or `bottom`.
- `duration` in seconds is optional on a step or title card. It sets the total length. It is an error if the narration doesn't fit.
- `font` is a path to a font file. Without it, a bundled open-licence font is used.
- Unknown keys are errors, with a suggestion for likely typos.

## 7. Timing

One timeline is calculated from the config and the real narration lengths. Pictures, audio and subtitles all read from it, so they cannot drift apart.

- **Step** = movement + narration + 0.5 s pause. Movement takes 0.8 s, or none if the view doesn't change. Narration starts when the movement ends.
- **No narration:** a step or title card holds for 3 s after any movement.
- **Between scenes:** a 0.5 s crossfade with its own slot on the timeline. It blends the last picture of one scene into the first picture of the next. No narration plays during it, so no overlap correction is needed.
- Each screenshot scene opens on the full view.
- Times are converted to picture numbers from the running total, not added up from rounded lengths.

The movement, pause, hold and crossfade lengths are defaults in one place in code, not config settings **(my call)**.

## 8. Picture rules

**Framing**

- If filling the frame trims 5% or less of the screenshot, trim it. Shift the trim if needed to keep every focus area whole.
- Otherwise, or if a focus area can't be kept whole, show the entire screenshot on the `background` colour and warn.

**Effects**

- `zoom`: the view glides, easing in and out, until the focus area fills about 60% of the frame's width or height, whichever is reached first. The view never leaves the framed picture.
- `highlight`: a rounded box in the accent colour fades in around the focus area.
- `blur`: everything outside the focus area fades to blurred.
- Consecutive zoom steps glide directly from one to the next. A step without zoom returns to the full view.
- Zoom is limited so the screenshot is never enlarged beyond 1.5 times its real pixels. If that reduces a zoom, warn and recommend a higher-resolution screenshot. **(1.5 is my call; confirm by eye.)**
- View positions are calculated in fractions of a pixel, to avoid shaking.

**Subtitles**

- Text on a semi-transparent panel, centred, at most two lines and 80% of the frame width.
- Longer text is split into consecutive parts, timed by their share of the characters. The SRT file uses the same parts and times.
- `auto` uses the bottom, or the top if the bottom would cover the focus area. If both would, use the bottom and warn. An explicit position is always respected, with a warning if it covers the focus area.

**Logo**

- Fixed size and corner, unaffected by zoom, and hidden on title cards. At most 8% of the frame width and height **(my call)**.
- Warn if it covers a focus area.

**Title cards**

- `title` with an optional `tagline`, centred on the `background` colour in the `text` colour. Narration is optional. Subtitles follow the same rules as steps.

## 9. Voice

Voice engines sit behind a small interface: given text and settings, produce a WAV file. Its length is read from the WAV itself, so `ffprobe` isn't needed.

- **Proposed default: Kokoro through `kokoro-onnx` (my call).** The package is listed as MIT and the voice model as Apache 2.0.
- **Piper is not the default** because its original MIT repository is archived, and the maintained version is GPL-3.0. That matters if this library is distributed under a different licence.
- **To check first:** Kokoro uses espeak-ng, itself GPL, to work out pronunciation. Confirm how it is included, that it installs on Windows, and that you like the voice.
- Voice engines are optional installs, for example `pip install ss2vid[kokoro]`.
- The voice model is downloaded only by an explicit command. Rendering never downloads anything.
- Audio is cached by engine, voice, speed and text, so changing one line regenerates only that line.
- A built-in `silent` engine produces silence of an estimated length. It is used by tests and for quick drafts.

## 10. Library interface

```python
import ss2vid

project = ss2vid.load("demo.yaml")
issues  = project.validate()                          # errors and warnings
image   = ss2vid.preview(project, scene=2, step=1)    # one finished still
result  = ss2vid.render(project, on_progress=fn, should_cancel=fn)
```

- Scenes and steps are numbered from 1 in the interface, commands and messages.
- `preview` needs no voice. It shows the step after its movement and fades finish, with the first subtitle part.
- `on_progress` receives the stage (voice, pictures, finishing) and the fraction done.
- `result` contains the paths of the MP4 and SRT, the length, and any warnings.
- `project` can also be built in Python without a file.
- `project.set_text(...)` and `project.set_effects(...)` change text, effects and focus areas. `add_scene`, `add_step`, `move_scene`, `move_step`, `remove_scene` and `remove_step` change the structure. `project.save()` writes all of these while keeping the YAML's comments and order. `save` refuses to overwrite a file that changed on disk since it was loaded.
- `render` does not depend on global state, so the app can run it in a background thread.

### Internal parts

| Part | Responsibility |
|---|---|
| `config` | Load, validate and save projects |
| `voice` | Engine interface, engines and cache |
| `timeline` | Turn a project and narration lengths into timed events |
| `framing` | Fit screenshots, calculate views, limit zoom |
| `draw` | Draw one picture for a given time: effects, subtitles, logo, title cards, crossfades |
| `subtitles` | Split text and write the SRT |
| `encode` | Send pictures and audio to FFmpeg |
| `cli`, `mark` | Commands and the focus-marking window |

FFmpeg comes from the `imageio-ffmpeg` package, which includes it for Windows, so there is no separate installation. An environment variable can point to another copy. Confirm early that the included build supports H.264, and note its licence in the README.

## 11. Commands

| Command | Result |
|---|---|
| `ss2vid render demo.yaml` | MP4 and SRT, with progress |
| `ss2vid preview demo.yaml` | One still per step and title card in a `preview` folder, with focus areas outlined |
| `ss2vid validate demo.yaml` | Every error and warning, without rendering |
| `ss2vid mark 02-project.png` | Opens a window. Drag a box to print the `focus` line and copy it to the clipboard |
| `ss2vid voices` | Lists and downloads voices |

`mark` uses Python's built-in window toolkit and does not change the config file. Commands return a non-zero exit code on errors, but not for warnings.

## 12. Errors

- Validation reports all problems at once, each with its scene, step, field and a plain explanation. For example: `Scene 2, step 1: focus extends 40 px past the right edge of 02-project.png (3840x2160)`.
- Errors stop a render before any work starts. Warnings don't stop it and are repeated at the end.
- A missing voice model or engine gives the exact command that fixes it.
- The MP4 is written to a temporary file and moved into place only on success. Failing or cancelling leaves any earlier video untouched and removes partial files.

## 13. Streamlit app

Created with the `new-project` generator in `streamlit-base`, using `--no-git`, into `demo-app/`. It follows that project's conventions: one script per page, registration in `menu.py`, `page_header`, `icons.py`, and a smoke test for every page and role.

| Page | Contents |
|---|---|
| **Project** | Switch project, and New project (a name and screenshots make a folder with a starter config). Scenes in order, each in a section that starts collapsed, with a still for each step showing its focus area and effects, plus voice, logo and style settings and any errors or warnings. Scenes are read-only here. A second tab shows the config file as saved, read-only, even when it has mistakes. |
| **Arrange Scenes** | Every scene in order, with a thumbnail and its steps. Add, remove and move scenes and steps, and open one in Edit Scenes. Both pages share the same unsaved changes, and Save on either writes to the config file. Details are in [its own design](2026-12-27-arrange-scenes-design.md). |
| **Edit Scenes** | Title, tagline, narration and subtitle text for each scene and step, plus the effects and focus area of screenshot steps (typed or pasted, no drawing). The still is redrawn after an edit. Save writes to the config file. |
| **Generate** | The config file as saved (closed, or open when it has errors), one button, a progress bar and Cancel. Then the finished video to play, and downloads for the MP4 and SRT. |

- Projects are the folders under `examples/`; the location is one setting. New projects are made on the Project page, or by placing a folder there. The sidebar shows the current project, which Arrange Scenes, Edit Scenes and Generate work on.
- No login or roles: it is a demo. The app therefore listens on this computer only.
- Rendering runs in the background, one render at a time. Leaving the page doesn't stop it, and returning shows its progress. Restarting the app does stop it.
- The app calls only the public library interface in section 10.

## 14. The sample video

The sample video tells one story in about a minute: a few screenshots of a product become a finished video in the app. It goes through the home page, a new project, Arrange Scenes, Edit Scenes and Generate. The script is in [the home page and video design](2026-12-27-home-page-and-video-design.md), and the reasons for the story are in [the story design](2026-12-26-sample-video-story-design.md).

- The product inside the app, "Acme Orders", is made up. No real name, email or folder path appears.
- Screenshots are of the real app at 1920x1080 with 2x scaling, giving 3840x2160 images.
- Things behind a click are shown closed, then open, because the video is made of still images.
- Screenshots, logo and config are saved in the repo. The sample can be rendered without running the app.
- `examples/demo-video/film/film.py` takes every screenshot again after the app changes, and updates the focus areas. It uses a temporary projects folder and never changes the narration.

## 15. Testing

- **Timeline and framing:** ordinary unit tests on numbers, including long videos, silent steps, trimming, padding and zoom limits.
- **Drawing:** check specific pictures for the logo position, highlight, subtitle placement and crossfade.
- **Config:** each error and warning, and saving without losing comments.
- **End to end:** render a short project with the `silent` engine, then check the video's length, size, audio and SRT. A real-voice render is run separately, because it needs the download.
- **App:** the base's smoke tests, plus switching and creating projects, saving text and a short render.
- **By eye and ear:** smoothness, sharpness, voice quality and sync in the sample video. Automated tests can't judge these.

## 16. Done when

- `ss2vid render` turns the sample project into a playable MP4 and SRT.
- Voice, pictures and subtitles match to within 0.1 s at the last scene.
- Zoom and glides look smooth, and subtitles don't cover any focus area in the sample.
- Changing one line regenerates only that line's audio and updates the video correctly.
- The app shows the sample, saves a text edit and generates the video with one click.
- The sample video shows the app itself.
- A one-minute 1080p video renders in under 5 minutes on the development machine. **(My target; measure it at step 1.)**

## 17. Build order

1. **Thin slice:** one screenshot, one zoom and one spoken line through to an MP4. This settles smoothness, speed, FFmpeg and the voice choice before anything else depends on them.
2. **Full library:** config, timeline, effects, subtitles, logo, title cards, crossfades and commands.
3. **App:** its pages.
4. **Sample video,** README and installation instructions.

## 18. Changes from the brief

- Python draws the pictures, instead of FFmpeg's `zoompan` and `xfade`. Neither `ffprobe` nor libass is needed.
- Added: steps, title cards, logo, style settings, Python interface, Streamlit app.
- `mark` prints focus coordinates for pasting, instead of saving them itself.
- Scene length now includes movement time, because narration waits for the view to settle.
- Subtitle position defaults to `auto`, instead of always `bottom`.
- Title cards use `tagline` for their second line, because `subtitle` already means spoken-text subtitles.
- Kokoro is the proposed default voice, instead of Piper.

## 19. Left to the builder

Easing curve, exact colours and spacing, image library details, cache location, and file names inside `src/ss2vid/`. A licence for this repo is needed before publishing it, but not before building.
