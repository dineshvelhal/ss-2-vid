# The config file

A video is one YAML file, `demo.yaml`, beside its pictures. Paths are relative to it. Only `scenes` is required. An unknown setting is an
error, so don't invent any.

```yaml
# Acme Orders, for new customers.
output: demo.mp4
voice: { engine: kokoro, name: af_heart, speed: 1.0 }
logo: { image: logo.png, corner: bottom-right }
style: { accent: "#F97316", background: "#0B2A2E" }

scenes:
  - title: "Acme Orders"
    tagline: "Every order in one place"
    say: "Meet Acme Orders. Every order, in one place."

  - image: 01-dashboard.png
    say: "Today's sales appear first."
    focus: [96, 420, 1180, 460]
    effect: [zoom, highlight]

  - image: 02-orders.png
    steps:
      - say: "Follow each order from new to shipped."
        focus: [1840, 610, 520, 1200]
        effect: highlight
      - say: "Filter them to find the one you need."
        focus: [96, 300, 900, 120]
        effect: [blur, highlight]

  - title: "Try it today"
    say: "Try it today."
```

## Settings for the whole video

| Setting | Default | Notes |
|---|---|---|
| `output` | `demo.mp4` | Must end in `.mp4`. The subtitles go beside it, as `.srt`. |
| `size` | `[1920, 1080]` | Landscape 16:9 only, with an even width and height |
| `fps` | `30` | 1 to 60 |
| `voice` | | `engine`: `kokoro`, or `silent` for quick drafts without a voice. `name`: a voice from `ss2vid voices`, by default `af_heart`. `speed`: 0.5 to 2. English only. |
| `logo` | none | `image`, and `corner`: `top-left`, `top-right` (default), `bottom-left` or `bottom-right`. Hidden on title cards. |
| `style` | | `accent` (the highlight, `"#3B82F6"`), `background` (title cards and padding, `"#0F172A"`) and `text` (`"#FFFFFF"`), each as `"#RRGGBB"` in quotes. `font`: the path of a font file. |
| `scenes` | | A list of title cards and screenshots, in order |

## Scenes

A scene is either a title card or a screenshot, never both.

- **Title card:** `title`, and optionally `tagline` (a smaller second line), `say`, `subtitle` and `duration`. No `focus` or `effect`.
- **Screenshot:** `image`. For one point, put the step's settings directly on the scene. For several points on the same screenshot, put them
  in a list called `steps`. Never use both ways on one scene.

Each step can have:

| Setting | Notes |
|---|---|
| `say` | What the voice says. It becomes the subtitle too. |
| `focus` | `[x, y, width, height]` in pixels of the screenshot file, fully inside it. Take it from the filming helper. Never estimate it from a picture you were shown, because that may be scaled. |
| `effect` | `zoom`, `highlight`, `blur`, or a list of them. Needs `focus`. |
| `subtitle` | See below |
| `duration` | Total seconds, when the step should last longer than its narration needs. Too short is an error. |

## Choosing effects

- `zoom` glides in until the area fills about 60% of the frame. Use it for something small, such as a field or a figure. On an area that
  already fills most of the picture it does almost nothing.
- `highlight` draws a rounded box around the area. It is the safe choice for most steps.
- `blur` softens everything **outside** the area, to isolate a part of a busy page. It doesn't hide private data.
- No effect shows the whole picture, which suits a first look at a page.

Combine `zoom` or `blur` with `highlight`. Don't zoom on every step, because constant movement is tiring.
Consecutive `zoom` steps on one screenshot glide from one area to the next, and a step without `zoom` returns to the whole picture:

```yaml
- image: 02-orders.png
  steps:
    - say: "Every order is here."
    - say: "This one is late."
      focus: [96, 900, 1400, 90]
      effect: [zoom, highlight]
    - say: "So it moves to the top of the list."
```

## Pictures

- The best size is 3840x2160. A picture is never enlarged beyond 1.5 times its own pixels, so a small one can't zoom far.
- The shape should be 16:9. A small mismatch, up to 5% of the picture, is trimmed. Otherwise the whole picture is shown with the
  background colour around it.

## Subtitles

```yaml
- image: 01-dashboard.png
  steps:
    - say: "Meet Ack me."                       # spelled by sound, for the voice
      subtitle: { text: "Meet Acme." }          # spelled correctly, for the viewer
    - say: "The total is at the bottom."
      subtitle: { position: top }
    - say: "This chart says it all."
      subtitle: false                           # hidden
```

`position` is `auto`, `top` or `bottom`. By default, `auto` puts the subtitle at the bottom, or at the top when the bottom would cover the
focus area. If both would, `ss2vid validate` warns. Long narration is split into parts of two lines.

## Timing

Everything follows the length of the narration, so there is seldom a reason to set `duration`:

- a step with narration: movement (0.8 seconds, if the view changes), the narration, then a pause of 0.5 seconds
- a step or title card without narration: 3 seconds, after any movement
- between scenes: a crossfade of 0.5 seconds

For a rough length, count 3 words a second, and add a second for each step.

Extra time for a picture that needs a longer look:

```yaml
- image: 03-report.png
  duration: 6
```

A quick draft without the voice:

```yaml
voice: { engine: silent }
```

## Warnings from `ss2vid validate`

| Warning | What to do |
|---|---|
| the zoom was reduced to keep the picture sharp | With a 3840x2160 picture it's harmless, whatever the message advises: the area is very small. Include a little more around it, or leave it. Otherwise film the picture at full size. |
| the subtitle covers part of the focus area | Set `position`, choose a smaller focus area, scroll the page before filming, or hide the subtitle. |
| the logo covers part of the focus area | Move the logo to another corner. |
| doesn't have the video's 16:9 shape | Film it again with the helper, or accept the coloured border. |
| is small for this video and will look soft | Film it again with the helper. |
| the font can't show ... | Remove the character, such as an emoji, or set a `font` that has it. |

Keep the user's comments in the file, and write short ones of your own where a choice isn't obvious.
