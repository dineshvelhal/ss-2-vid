# New home page and sample video: design

**Status:** built; the user still has to watch the video. Items marked **(my call)** were not discussed.

## Why

The home page looks basic, and the sample video shows an app that no longer exists: every screenshot has the old menu. Newcomers
should see a polished first page, and a video of the app they will actually get.

## Goals

- A modern, polished home page that leads people into the app.
- A sample video that shows the app as it is now, including Arrange Scenes, in 65 seconds or less.
- One command that retakes every screenshot after the next app change.

## Not included

- Restyling the other pages, or changing the theme's colours and fonts.
- A new voice, logo or overall story for the video.
- Moving pictures in the video. It is made of still images, so the hover effect is shown as one lifted card.

## Approaches

| Choice | Trade-off |
|---|---|
| **Home page A, "Studio" (chosen)** | A bold banner with a picture of the idea, and a colour for each step. A bigger change from today. |
| Home page B, "Airy" | Light, centred, one accent colour. Closer to today, less memorable. |
| **Keep the filming script in the project (chosen)** | Later retakes are quick. One more thing to maintain, and filming needs Playwright. |
| Throw the script away | A smaller project, but every app change means rebuilding it, as now. |

## Part 1: the home page

```
Welcome to ss2vid
┌ navy → blue → violet ───────────────────────────────────┐
│ Screenshots in, demo video out        [shots] → [ ▶ ]   │
│ Turn a folder of screenshots into…                      │
│ [Start with a project]                                  │
└─────────────────────────────────────────────────────────┘
[1 Project]  [2 Arrange Scenes]  [3 Edit Scenes]  [4 Generate]
Natural voice · Smooth zooms · Subtitles included · Runs locally
```

- **Banner:** the title, one sentence, a "Start with a project" button that opens the Project page, and a drawing of stacked screenshots
  becoming a video. The drawing is hidden when there isn't room for it.
- **Step cards:** an icon on a coloured tile, a number, a title, one line of text and a soft shadow. The colours come from the logo and
  chart colours: blue, violet, pink and teal, in shades dark enough to read.
- **Pointing at a card,** or reaching it with the keyboard, lifts it, deepens the shadow, tilts the icon slightly and shows "Open →".
- **Clicking anywhere on a card** opens its page. Unsaved changes are kept, so it must not reload the app.
- **Bottom line:** four icons with "Natural voice", "Smooth zooms", "Subtitles included" and "Runs locally".
- It works in light and dark mode, on narrow windows, and without movement for people who turn animations off.

## Part 2: the video

New or changed parts are in bold. Everything else keeps its current words and effects.

| # | Picture | Narration | Effect |
|---|---|---|---|
| 1 | Title card | Meet ss2vid. It turns screenshots into narrated demo videos, just like this one. | |
| 2 | Home page, **new look, one card lifted** | **Four** steps take you from screenshots to video, all on your own computer. | highlight the four cards |
| 3 | New project dialog | Name your project, and add your screenshots. | zoom, highlight |
| 4 | Project page | Each screenshot becomes a scene. | highlight |
| | | The sidebar always shows your current project. | blur, highlight |
| 5 | One scene open | Open a scene to see exactly how it will look. | zoom, highlight |
| **6** | **Arrange Scenes** | **Put your scenes in the order you want.** | highlight scenes 2 and 3 |
| | | **Move them, remove them, or split one into steps.** | blur, highlight one scene with two steps |
| **7** | **Add scene dialog** | **And add new ones anytime.** | zoom, highlight the dialog |
| 8 | Edit Scenes, words | Type what the voice should say, and it becomes the subtitle too. | blur, highlight |
| 9 | Edit Scenes, effects | Add effects to guide the viewer's eye. | zoom, highlight |
| | | The preview updates at once. | zoom, highlight |
| 10 | Generate, config closed | Before you generate, open the config file. | highlight |
| 11 | Generate, config open | Your whole video is described there, in plain text. | zoom, highlight |
| 12 | Video being made | Then click once, and it all comes together. | highlight |
| 13 | Finished video | Watch your video, or download it with its subtitles. | highlight |
| 14 | Title card | Now make your own. | |

- If it runs over 65 seconds, row 7 goes. Rows 6 and 7 were shortened to fit, with the user's approval: the finished video is 64.5 seconds.
- The Acme Orders project is really built while filming. It gets the second step seen in row 6 and the closing title card added in row 7,
  so the config file and finished video in rows 11 to 13 match **(my call)**.

## Filming

- The script, the Acme Orders pages and a short README live in `examples/demo-video/film/` **(my call)**. Acme Orders is drawn again to look
  like the old pictures. All its names and numbers are invented.
- One command starts the app on a temporary projects folder, builds the Acme project by clicking through the app, takes the pictures, and
  updates the picture and focus areas in `demo.yaml`. It never changes the narration, and it never touches the user's own projects.
- Nothing in the sample is replaced unless every picture was taken.
- Screenshots are 3840 x 2160: a 1920 x 1080 window at 2x scaling, in light mode.
- Playwright is installed only for filming, with its own requirements file. It uses a browser already on the computer, so none is
  downloaded.

## Done when

- The home page works as described in light and dark mode, and its links keep unsaved changes. Tests cover the links and the text.
- The filming command works twice in a row from a clean start.
- `ss2vid validate` reports no problems, and every still has been looked at. No real names, email addresses or folder paths are visible.
- The video is 50 to 65 seconds long, and all tests pass.
- The main design, the earlier story design and the READMEs describe the new page, story and command.
- The user has watched the video.
