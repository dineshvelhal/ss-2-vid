# Filming a web app

`camera.py` opens Edge or Chrome without showing it, with a 1920x1080 window at 2x, and takes pictures of 3840x2160 pixels. You write the clicks,
in `film/film.py` beside a copy of `camera.py`:

```python
from camera import film


def shots(camera):
    page = camera.page  # the ordinary Playwright page

    camera.open("/")
    camera.shoot("01-dashboard.png", focus=["#sales"])

    page.get_by_role("link", name="Orders").click()
    page.get_by_role("heading", name="Orders").wait_for()
    camera.shoot("02-orders.png", focus=["#filter", ["#row-1", "#row-2"], None])


film(shots, address="http://localhost:3000")
```

Start the app, then run `python film/film.py`. If anything goes wrong, nothing in the project has changed.

## The helper

| Call | What it does |
|---|---|
| `camera.open("/orders")` | Opens a page of the app, or a full address, and waits until it's still. An error page stops the filming. |
| `camera.shoot(name, focus)` | Waits until the page is still, and takes a picture of the window. `name` ends in `.png`. |
| `camera.settle()` | Only waits. `settle(seconds=60)` waits longer than the usual 15. |
| `camera.page` | Click, type and scroll with the ordinary [Playwright page](https://playwright.dev/python/docs/api/class-page). |

`shoot` has two options. `pad=8` is the space around each focus area, in page pixels. The video draws its highlight about 8 pixels outside
that, so among close neighbours, such as the rows of a table or a field beside its label, use `pad=0` or a small negative number, down to about
`-8`. It applies to every area of the picture. `wait=False` takes the picture at once, for something in
progress such as a progress bar.

A page with a visible password field is refused, because it's usually the sign-in page. For a page where the field belongs, such as a settings
page, add `password_fields=True`.

"Still" means that images and fonts are loaded and nothing has moved for half a second. The helper can't know that data is still on its way, so after
a click, wait for what the click should bring, as in the example.

`film` has two options: `dark=True` asks for the app's dark colours, and `project="..."` names the video's folder when the script isn't in its `film`
folder.

### Focus areas

`focus` has one entry for each step of the picture's scene, in order:

- a CSS selector, or a Playwright locator such as `page.get_by_text("Late returns")`
- a list of them, for one area around them all
- `None`, for a step without a focus area

Each must match one visible thing inside the window. Prefer ids, labels and roles from the code, which survive a redesign.

**Many elements are much wider than what you see in them,** such as a form, a heading or a paragraph that spans the page. Choose the field, the
button or a list of the visible parts instead. A printed area more than about 3000 wide is a hint. When text has no element of its own, use the smallest
element around it, or a list of its neighbours.

### After filming

- Pictures that `demo.yaml` doesn't use yet: their `focus` lines are printed, ready to paste.
- Pictures that it uses: their `focus` settings are updated, and everything else stays. A focus area that was changed by hand is replaced; to
  keep it, use `None` in `film.py`.
- The number of entries must match the number of steps in `demo.yaml`. Without `focus`, only the picture is updated.
- A picture may be used by one scene only. For a second scene, take it again under another name.

## Look around first

Before the story is agreed, nothing may be saved in the user's project. If you have no browser tool of your own, copy `camera.py` to a temporary folder
and write a `look.py` beside it:

```python
from camera import film


def look(camera):
    for name, path in {"home": "/", "orders": "/orders"}.items():
        camera.open(path)
        print(camera.page.locator("body").aria_snapshot())  # the page as text, with roles and names
        camera.shoot(f"{name}.png")


film(look, address="http://localhost:3000", project="C:/code/shop/demo-videos/new-customers")
```

`python look.py --keep pictures` saves the pictures in the folder `pictures`, and leaves the project alone. `project` is where the video will be. It
needn't exist yet. Naming it lets you use the same sign-in for looking and for filming.

## Signing in

`python film.py --sign-in` (or `look.py`) opens a window at the app's address. Ask the user to sign in there and close the window. The command ends when
they do, so run it in the background, or with a long time limit. Later filming uses that sign-in.

- It is kept outside the project, in the folder that the command prints. `--sign-out` deletes it. Offer that when the video is finished.
- Use the same `address` for signing in and filming: `localhost` and `127.0.0.1` count as different apps.
- "The page has a password field" usually means that the sign-in has expired or was deleted. Run `--sign-in` again. Many local apps forget everyone when they restart, so keep the app
  running from the sign-in until the filming is done.
- The helper recognises a sign-in page only by its password field. When the first page asks for an email address only, wait for something that only a
  signed-in user sees before you take the picture: `page.get_by_text("Your orders").wait_for()`.
- The command ends by saying where the sign-in is kept. Without that line, it was cut short: run it again.
- Some apps keep the sign-in only for one tab (in session storage), and some sign-in pages refuse automated browsers. Then ask the user for the
  screenshots: a 1920x1080 window at 2x scaling, with the browser's developer tools.

## Common problems

| Problem | What to do |
|---|---|
| Cookie banner | Click its reject button once, at the start of `shots`. |
| Pop-up, tour or message in the way | Close it as a user would, or wait until it's gone: `page.locator(".toast").wait_for(state="hidden")`. |
| Data still loading | Wait for a part of it: `page.get_by_text("B-1041").wait_for()`. |
| The page never becomes still | Something moves all the time, such as a carousel. Pause it as a user would, or use `wait=False` after waiting for what matters. |
| Something is below the window | `page.locator("#total").scroll_into_view_if_needed()`. In a panel that scrolls by itself, this works too. |
| The subtitle would cover the subject | Subtitles take the bottom sixth of the picture. Scroll so that the subject is higher. |
| Dropdown list is missing | The browser draws the list of a `<select>` outside the page. Show the field before and after choosing: `page.locator("select").select_option("late")`. |
| Dates and numbers change every day | Don't say them in the narration. To fix the clock: `page.clock.set_fixed_time("2026-03-02T10:00")` before `camera.open`. |
| Hover effects or a menu | `page.locator("#menu").hover()` before `shoot`. The mouse stays where it is. To clear a hover: `page.mouse.move(0, 0)`. |
| A blinking or highlighted field after typing | `page.keyboard.press("Tab")`, or click an empty part of the page. |
| A new tab or window opens | Open its address with `camera.open` instead. |
| Slow app | `page.set_default_timeout(60_000)` at the start of `shots`. |
