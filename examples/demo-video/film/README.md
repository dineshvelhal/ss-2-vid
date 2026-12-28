# Filming the sample video

`film.py` takes the screenshots of the sample video again, after the demo app has changed. It opens the real app with an empty,
temporary projects folder, makes a video about the made-up product "Acme Orders" by clicking through the pages, and takes a picture at
each stop. It never touches your own projects.

## Set up once

It needs Microsoft Edge or Google Chrome, the voice model (`ss2vid voices --download`) and Playwright:

```powershell
pip install -r examples/demo-video/film/requirements.txt
```

## Film

```powershell
python examples/demo-video/film/film.py
```

This takes about a minute. It replaces the pictures in `examples/demo-video` and updates the `focus` areas in `demo.yaml`. Narration,
effects and comments stay as they are. If anything goes wrong, nothing is replaced. Then check the stills and make the video:

```powershell
ss2vid validate examples/demo-video/demo.yaml
ss2vid preview examples/demo-video/demo.yaml
ss2vid render examples/demo-video/demo.yaml
```

To look at the pictures first, `--keep new-folder` saves them there and leaves the sample alone.

## Change the video

- **Narration, effects or subtitles:** edit `demo.yaml`. There is no need to film again.
- **A new picture:** add a `camera.shoot(...)` to `film_app` in `film.py`, with one focus area for each step, and a scene to `demo.yaml`.
- **The assistant diagram:** `13-assistant.png` is made by hand, so filming leaves it alone. Replace the file to change it. List any
  other picture made by hand in `BY_HAND` in `film.py`.
- **Acme Orders itself:** edit `acme.html`. Every name and number in it is invented. Keep it that way.
