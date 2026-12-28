# A skill that lets coding assistants make ss2vid videos: design

Status: approved and built on 2026-12-27. `film.py --keep` and `password_fields` were added while building.
Date: 2026-12-27

Items marked **(my call)** were filled in while writing and have not been discussed.

## Why

Taking good screenshots, finding focus areas and typing narration is the slow part of making a demo video. Coding assistants such as
Claude and Copilot can already read an app's code and documentation and drive it in a browser. They don't know ss2vid: how its config
file works, or what makes a good picture for it. A skill, downloaded from this repo, teaches them.

## What the user experiences

1. They install ss2vid and the skill once.
2. In their own app's folder, they ask: "Make a demo video of this app for new customers."
3. The assistant reads the code and documentation, looks around the running app, and proposes the story:

   | # | Picture | Narration | Effect |
   |---|---|---|---|
   | 1 | Title card: Acme Orders | Meet Acme Orders. | |
   | 2 | Dashboard | Today's sales appear first. | zoom, highlight the sales figure |
   | 3 | Orders, filtered to "New" | Filter to the orders that need you. | highlight the filter |

   Beside the table it states who the video is for, its rough length, which data will be on screen, and anything it will change in the app.
4. **They correct the table until it's right. Nothing is filmed or written before they agree.**
5. The assistant films, writes `demo.yaml`, checks the stills, fixes what it finds, and makes the video.
6. They watch it, then ask for changes, edit `demo.yaml`, or open the project in the ss2vid app.

This pause was chosen by the user over going straight to a draft, and over approving every stage.

## Goals

- One request and one agreed table give a finished video, with no hand-made screenshots or measured focus areas.
- Pictures are 3840x2160 and focus areas are exact, whichever assistant is used.
- After the app changes, one command films it again.
- The config settings described in the skill can't drift from the ones that ss2vid accepts.

## Not included

- Desktop and mobile apps. The user can still supply those screenshots, and the skill handles the rest.
- A `ss2vid film` command, or any browser dependency in the ss2vid package.
- New ss2vid features, or changes to the ss2vid app.
- Rewriting the sample's own `film.py` to use the helper. It works and is tested. **(my call)**
- A plugin or marketplace listing. Copying a folder is enough for now. **(my call)**

## What would make it a failure

- The assistant films before the story is agreed.
- The narration claims something the app doesn't do.
- Private data, a password or a saved sign-in ends up in a picture or in git.
- Filming changes or deletes someone's real data.
- It works only on this repo's own sample.

## Approaches considered

| | Trade-off |
|---|---|
| A. Instructions only | Least to maintain. Every assistant would solve picture size, waiting and focus positions again, with uneven results. |
| **B. Instructions and a small filming helper (chosen by the user)** | Consistent results, and filming can be repeated. The helper has to be tested and maintained, users need Playwright, and it covers web apps only. |
| C. A `ss2vid film` command | No assistant needed. It would mean inventing a file format for clicks, sign-ins and waiting, and make ss2vid a browser tool. |

## The parts

```
skills/ss2vid/
  SKILL.md                 when to use it, the workflow and its rules
  references/config.md     every config setting, with examples
  references/filming.md    how to use the helper, and how to solve common problems
  scripts/camera.py        the filming helper
```

`SKILL.md` stays under 200 lines, and assistants open the references only when needed. Its frontmatter has only `name: ss2vid` (the same
as its folder, which Copilot in VS Code requires) and a `description` under 1024 characters. It is written for any assistant: no
Claude-only features or tool names.

### SKILL.md

It covers, in order:

1. **Check the setup:** ss2vid, the voice model, Playwright, and Edge or Chrome. Give the exact command for anything missing, and ask
   before installing or downloading.
2. **Learn the app** from its documentation, routes and pages, then by looking at it running. Ask how to start it only if the project
   doesn't say.
3. **Propose the story** and stop, as above. Advice for a good one: one story rather than a tour of every page, a result early, one
   point for each step, short spoken sentences, about 60 to 90 seconds, and things behind a click shown before and after.
4. **Film** with the helper, then open the saved pictures and look at them.
5. **Write `demo.yaml`.**
6. **Check:** run `ss2vid validate`, then `ss2vid preview`, and look at every still for wrong or covered focus areas, private data,
   loading spinners and unreadable text. Fix and repeat until there are no errors, and every remaining warning can be explained.
7. **Make the video** with `ss2vid render`. Tell the user where it is, how to change it, how to film again, and what was not checked.
   An assistant can't judge the voice, so it asks the user to listen for mispronounced names and knows the `say` and `subtitle` fix.

Rules that apply throughout:

- Use a local or test copy with made-up data where there is one. Ask before filming a live system or real people's data.
- Ask before any click that sends, pays, deletes or changes real data, unless the agreed table already lists it.
- Never ask for, type or save a password. The user signs in themselves (see "Signing in").
- `blur` softens what is *outside* the focus area. It is not a way to hide private data. Change the data instead.
- Every claim in the narration must be visible in the app or supported by its code or documentation.
- If a picture doesn't support an agreed line, tell the user and suggest new words. Don't alter what the app shows.

### Where the files go

In the user's app, in a folder named after the video: **(my call)**

```
demo-videos/
  new-customers/
    demo.yaml   01-dashboard.png   02-orders.png   demo.mp4   demo.srt
    film/film.py        the clicks for this video, written by the assistant
    film/camera.py      a copy of the helper, so filming works without the skill
```

Keeping it beside the app's code means it can be filmed again when the app changes. The ss2vid app opens these projects when
`SS2VID_PROJECTS` is set to the `demo-videos` folder; the skill gives the command. The skill suggests adding `*.mp4`, `*.srt` and
`preview/` to `.gitignore`, and doesn't commit anything itself.

### The helper

A single file that needs only Playwright, Pillow and ss2vid. A `film.py` looks like this:

```python
from camera import film

def shots(camera):
    camera.open("/")
    camera.shoot("01-dashboard.png", focus=["#sales"])
    camera.page.get_by_role("link", name="Orders").click()
    camera.shoot("02-orders.png", focus=["#filter", ["#row-1", "#row-2"]])

film(shots, address="http://localhost:3000")
```

- **Picture:** a 1920x1080 window at 2x, so 3840x2160, in the installed Edge or Chrome, with a light colour scheme unless told otherwise.
- **`camera.page`** is the ordinary Playwright page. The helper adds only what is easy to get wrong, and has no click language of its own.
- **`shoot(name, focus)`** waits until the page is still (fonts and visible images loaded, no running finite animations, layout
  unchanged for a moment), then saves the picture. Endless animations don't hold it up. It has a time limit, and an option to skip the
  wait for pictures of something in progress.
- **`focus`** has one entry for each step of the scene. An entry is a selector or Playwright locator, a list of them for the area around
  all of them, or `None` for a step without one. Areas get a little space around them and are cut to the window. An area that is missing,
  hidden or outside the window is an error that names it.
- **First time,** with no `demo.yaml`, it saves the pictures and prints a ready-to-paste `focus` line for each step.
- **Again later,** it replaces the pictures and updates the `focus` of matching steps in `demo.yaml`. Narration, effects and comments stay.
  A `None` entry leaves that step alone. A picture that `demo.yaml` doesn't use yet is saved and its `focus` lines are printed. Pictures
  that only `demo.yaml` mentions, such as ones the user supplied, are left alone.
- **It stops with a clear message** if a scene has a different number of steps from `focus`, or if two scenes use one filmed picture.
- **All or nothing:** everything is prepared in a copy first. If anything fails, the project is as it was before.

The generic parts of the sample's `film.py` (focus areas, replacing files safely, opening the browser) are the starting point.

### Signing in

- `python film/film.py --sign-in` opens a visible window at the app's address. The user signs in and closes it. Later filming reuses that
  sign-in.
- The browser profile is stored in `.cache/ss2vid/browser/` in the user's folder, one for each project folder and address. It is never
  inside the project. It holds a live sign-in, so the helper prints where it is, and `--sign-out` deletes it. **(my call)**
- Many sign-ins last only until the browser closes, so their cookies must be saved in that same folder and restored for filming.
- Without an earlier `--sign-in`, filming uses an empty, temporary profile.
- Some sign-in pages refuse automated browsers. Then the user takes those screenshots, following the README's "Sharp screenshots".

### References

- `config.md` describes every setting, default and limit, the 16:9 and sharpness rules, how subtitles are placed, how long steps last,
  and which effects suit what. The README keeps its shorter tables for people.
- `filming.md` covers the helper and common problems: cookie banners, pop-ups, loading data, scrolling inside a panel, changing dates
  and numbers, dark mode, and native dropdown lists, which don't appear in browser screenshots.

## Installing it

The README gets a section, "Let your coding assistant make it", with commands for Claude Code and Copilot. Each copies `skills/ss2vid`
to the assistant's personal skills folder:

| Assistant | Folder |
|---|---|
| Claude Code | `~/.claude/skills/ss2vid` |
| GitHub Copilot | `~/.copilot/skills/ss2vid` |

Checked in the vendors' documentation on 2026-12-27. Copilot in VS Code no longer dependably reads Claude's folder, so each needs its own.

ss2vid itself can be installed straight from GitHub with pip, without cloning. Opening the result in the ss2vid app does need a clone.

**Also changed in the README:**

- **Privacy.** ss2vid still sends nothing anywhere. But an assistant that runs in the cloud receives the code, screenshots and narration
  it works with. The opening promise is limited to ss2vid itself, and the new section says this plainly.
- **Licence.** The repo has none, so others have no clear right to use the skill or ss2vid. Decided by the owner: MIT for the whole repo, matching
  `demo-app/LICENSE`. `docs/licences.md` stays as it is.

The 2026-12-25 design lists capturing screenshots as a non-goal for version 1. That still holds for the ss2vid package. It gets a link here.

## Testing

- **Config reference:** automated tests load every YAML example in the skill with ss2vid, and check that every setting, effect,
  subtitle position and logo corner that ss2vid accepts is described, so adding one without documenting it fails.
- **Skill file:** a test checks the frontmatter rules and that every file it links to exists.
- **Helper:** unit tests without a browser for focus areas, updating `demo.yaml`, and leaving everything alone on failure. Browser tests
  on a small local page cover size, waiting, focus positions, hidden and missing areas, and reuse of a sign-in. As in the existing
  tests, they are skipped where Playwright or a browser is missing, and must be run before release.
- **The whole thing, with Claude:** a fresh session with only the skill makes a video of an app other than the ss2vid app. Compare it with
  a session without the skill, and fix the instructions where it goes wrong. Also try one request that tempts it to film before
  agreeing the story.
- **With Copilot:** the owner runs the same request. Until then, the README says Copilot is untested.

## Done when

- The commands in the README install the skill on a clean folder.
- The fresh Claude session pauses for the story, then produces a video whose config has no errors, with 3840x2160 pictures and focus areas
  around the right things.
- Filming again after moving something on the page updates its focus area and keeps the narration.
- All tests pass, including the browser tests.

## Left to the builder

Names inside the helper, exact waiting times and padding, wording of the skill, and which app is used for the trial.
