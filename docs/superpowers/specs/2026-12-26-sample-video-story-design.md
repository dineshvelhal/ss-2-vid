# Sample video: one story, start to finish

## Why
The sample video predates most of the app. It never shows creating a project, the config view, opening a scene, editing
effects, or a video being made. It should show someone who hasn't seen ss2vid what they would do with it, not list its controls.

## Goals
- One story: screenshots of a product become a narrated video. Features appear when the story needs them.
- About 90 seconds, and no more than 100.
- Things hidden behind a click are shown as a "before" and an "after".

## Not included
- Switching projects, error messages, and the Config file tab on the Project page (the Generate page shows the same view).
- Changes to the app or the library. A mouse pointer or real screen recording: ss2vid uses still images.

## Approaches considered
1. **One story (chosen).** Easy to follow and shows why each feature exists. Leaves a few features out.
2. A page-by-page tour. Complete, but reads like a manual and takes about two minutes.
3. A teaser and a full tour. Suits both audiences, but doubles the work after every app change.

## The project inside the video
A made-up product, "Acme Orders", with three made-up screenshots: dashboard, orders and report. This avoids the app showing its own video
inside itself. The project is created through the app while filming, in a temporary folder, and isn't added to `examples/`.
All names and numbers in it are invented.

## Script

| # | Picture | Narration | Effect |
|---|---|---|---|
| 1 | Title card: ss2vid, "Screenshots in, demo video out" | Meet ss2vid. It turns screenshots into narrated demo videos, just like this one. | |
| 2 | `01-home` | Say you have a few screenshots of your product. Three steps turn them into a video. | highlight the three steps |
| | | Everything runs on your own computer, so your work stays private. | highlight the banner |
| 3 | `02-new-project`: dialog, filled in | Start a new project. Give it a name, and add your screenshots. | zoom, highlight the dialog |
| 4 | `03-project`: all scenes closed | Each screenshot becomes a scene, after an opening title. | highlight the scene list |
| | | The sidebar always shows which project you're working on. | zoom, highlight the sidebar box |
| 5 | `04-scene`: one scene open | Open a scene to see exactly how it will look. | zoom, highlight the picture |
| 6 | `05-words`: narration typed | Next, type what the voice should say. | blur, highlight the narration |
| | | The preview adds it as a subtitle. | zoom, highlight the preview |
| 7 | `06-effects`: effects and focus area filled in | Then guide the viewer's eye. Pick the effects, and the area that matters. | zoom, highlight the two fields |
| | | The preview shows the result at once. | zoom, highlight the preview |
| 8 | `07-generate`: config section closed | Before you generate, you can check the config file. | highlight the closed section |
| 9 | `08-config`: config section open | Your whole video is described here, in plain text. | zoom, highlight the file |
| 10 | `09-progress`: video being made | Now click once. The voice, effects and subtitles come together for you. | zoom, highlight the progress bar |
| 11 | `10-ready`: finished video | Your video is ready to watch. | highlight the player |
| | | Download it, along with a separate subtitle file. | zoom, highlight the downloads |
| 12 | Title card: Your turn, "Take a few screenshots and run ss2vid" | Take a few screenshots, and make your own. | |

The voice is given "S S 2 vid" to say; the subtitle shows "ss2vid". Ten screenshots, seventeen narrated steps including both cards.

## Result
- The current four screenshots, `demo.yaml` and the video in `examples/demo-video` are replaced. The logo and the voice (Heart) stay.
- Screenshots are 3840 x 2160, taken by script from the app as it is on disk, including layout changes not committed yet.

## Done when
- `ss2vid validate` reports no problems, and every still has been looked at.
- No real names, email addresses or folder paths are visible.
- The video is 80 to 100 seconds long. `tests/test_example.py` and all other tests pass.
- Section 14 of the main design describes the new story.
- The user has watched the video.
