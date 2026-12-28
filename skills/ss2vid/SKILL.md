---
name: ss2vid
description: Make a narrated demo video of a web app with ss2vid. Learns the app from its code and documentation, agrees the story with the user, films the screenshots in a browser, and writes the demo.yaml config with narration, subtitles, zooms and highlights. Use when the user asks for a demo, walkthrough or product video of an app, wants screenshots turned into a video, or wants to change or film again a video that has a demo.yaml.
---

# Make a demo video with ss2vid

ss2vid turns screenshots and a config file, `demo.yaml`, into a narrated video with zooms, highlights and subtitles. You learn the app, agree
a story with the user, film the screenshots with the helper in this skill, and write the config.

The order matters. A wrong story means filming everything again, so **the user agrees the story before you film or write anything.** This also
holds when they are in a hurry, say "just do it", or seem to have described the video already. Reading a table takes them a minute.

## 1. Check the setup

You need Python 3.11 or later, Microsoft Edge or Google Chrome, and:

```shell
pip install "ss2vid[kokoro] @ git+https://github.com/dineshvelhal/ss-2-vid" playwright
ss2vid voices --download
```

The second command downloads the voice, about 350 MB, once. `ss2vid voices` lists the voices when it's already there. Check what is missing,
and ask before installing or downloading anything. The story can be agreed meanwhile.

## 2. Learn the app

1. Read its documentation, then its routes and pages. Look for what it's for, who uses it, and what a user achieves with it.
2. Find out how to run it, whether it has made-up data, and whether it needs a sign-in. Ask only what the project doesn't tell you.
3. Look at it running, with your own browser tool or as described in [filming.md](references/filming.md#look-around-first). Don't save
   anything in the user's project yet.
4. If it needs a sign-in, open the sign-in window, and ask the user to sign in and to check the story in the same message. Say that the
   story comes from the code. Once they have signed in, look at the pages before filming, and tell them if something doesn't fit.

## 3. Agree the story

Propose the video as a table:

| # | Picture | Narration | Effect |
|---|---|---|---|
| 1 | Title card: Acme Orders | Meet Acme Orders. | |
| 2 | Dashboard | Today's sales appear first. | zoom, highlight the sales figure |
| 3 | Orders, filtered to "New" | Filter to the orders that need you. | highlight the filter |

Above it, say in a line each:

- who the video is for, and what they should do or feel at the end. If the request can be read in two ways, say which you chose.
- about how long it will be: 3 spoken words a second, plus a second for each step
- which data will be on screen, and whether it's made up
- anything you will click that changes the app's data, or "nothing"

What makes a good story:

- One story from a need to a result, not a tour of every page. Show a result early.
- About 60 to 90 seconds. One point for each step, in one short sentence that sounds natural when spoken.
- Say what the viewer gains, not what the page contains. "See who's late at a glance", not "This is the dashboard".
- Show things behind a click twice: before it, and after it. The video is made of still pictures.
- Only claims that the app shows, or its code or documentation supports.

End by asking what to change. **Stop here and wait for the user's answer. Don't film or write any file until they agree.** If they
correct something, show the changed rows. When their answer leaves no open question, carry on without asking again.

## 4. Film

Make this folder in the user's project, named after the video:

```
demo-videos/
  new-customers/
    demo.yaml   01-dashboard.png   02-orders.png   demo.mp4   demo.srt
    film/film.py        the clicks for this video, written by you
    film/camera.py      a copy of scripts/camera.py from this skill
```

Copy [camera.py](scripts/camera.py) and don't edit the copy. Write `film.py` as described in [filming.md](references/filming.md), with the app's
address, and run it. It saves sharp 3840x2160 pictures, and prints exact focus areas read from the page.

Then open every picture and look at it. Film again if something is still loading, a pop-up is in the way, private data shows, or a button such
as "Delete" draws the eye without being part of the story.

If a picture doesn't support an agreed line, tell the user and suggest new words. Never change the app or its data to fit the story.

If the user already has the screenshots, skip the filming. Look at each one, and ask the user to run `ss2vid mark picture.png` where you need
an exact focus area.

## 5. Write demo.yaml

Read [config.md](references/config.md) first: unknown settings are errors. Use the agreed words, and the focus lines that `film.py` printed.
Take the accent colour, and the logo if there is one, from the app.

## 6. Check

```shell
ss2vid validate demo.yaml
ss2vid preview demo.yaml
```

`preview` saves a still of every step in `preview/`, with focus areas outlined. Look at **every** still. Is the outline around the right thing, and
not much bigger than it? Is anything covered by the subtitle or logo? Is the text readable? Fix and repeat until there are no errors, and you can
explain any warning that remains.

## 7. Make the video

```shell
ss2vid render demo.yaml
```

Then tell the user:

- where the video is, and how long it is
- anything that differs from the agreed story, and any warning that remains
- that you can't hear the voice, so they should listen for mispronounced names. The fix is under "Subtitles" in
  [config.md](references/config.md#subtitles).
- how to change it (below), and that `python film/film.py` films it again after the app changes

Suggest adding `*.mp4`, `*.srt` and `preview/` to the project's `.gitignore`. Don't commit unless they ask.

## Rules

- Film a local or test copy with made-up data where there is one. Ask before filming a live system or real people's data.
- Before any click that sends, pays, deletes or changes real data, ask, unless the agreed story lists it.
- Never ask for, type, print or save a password, even a test one from the documentation. The user signs in themselves with
  `film.py --sign-in`.
- `blur` softens what is **outside** the focus area. It doesn't hide private data. Use other data instead.
- If you work in the cloud, the code, pictures and narration you handle leave the user's computer. Say so if they ask. ss2vid itself sends
  nothing anywhere.

## Changing a video later

- **Words, effects or colours:** edit `demo.yaml` and render again. Unchanged narration isn't generated again. No filming.
- **The app looks different:** start the app and run `python film/film.py`, after `--sign-in` if the sign-in has expired or was deleted. It replaces the pictures and focus areas, and keeps the
  narration, effects and comments. Then check as in step 6.
- **A new step on a picture:** add it to `demo.yaml` first, then its entry to `focus` in `film.py`, and film.
- **A new picture:** add it to `film.py` and film, then add its scene to `demo.yaml`.
- **Agree the new words first** when the story changes, not just a detail.
- **By hand, in the ss2vid app:** clone https://github.com/dineshvelhal/ss-2-vid and follow its README to install the app. Before starting it, set
  `SS2VID_PROJECTS` to the full path of the `demo-videos` folder. In PowerShell: `$env:SS2VID_PROJECTS = "C:\path\to\demo-videos"`.
