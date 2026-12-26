"""A small window for finding focus coordinates by dragging a box on a screenshot."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, UnidentifiedImageError

from .draw import load_image
from .models import Box, Ss2vidError

SMALLEST = 3  # screenshot pixels; anything less was a click, not a drag


def to_source_box(start: tuple[float, float], end: tuple[float, float], scale: float,
                  image_size: tuple[int, int]) -> Box | None:
    """Turn a drag in the window into a box in screenshot pixels. ``scale`` is window size / screenshot size."""
    (left, right), (top, bottom) = (
        sorted(min(max(round(p / scale), 0), limit) for p in pair)
        for pair, limit in zip(zip(start, end), image_size))
    if right - left < SMALLEST or bottom - top < SMALLEST:
        return None
    return Box(left, top, right - left, bottom - top)


def focus_line(box: Box) -> str:
    return f"focus: [{box.x}, {box.y}, {box.w}, {box.h}]"


def run(path: Path) -> Box | None:
    """Open the window. Each drag prints and copies its box; the last one is returned on closing."""
    try:
        image = load_image(path, "#FFFFFF")
    except FileNotFoundError:
        raise Ss2vidError(f"{path} was not found.") from None
    except (UnidentifiedImageError, OSError) as e:
        raise Ss2vidError(f"{path} is not a readable image.") from e

    import tkinter as tk

    from PIL import ImageTk

    try:
        window = tk.Tk()
    except tk.TclError as e:
        raise Ss2vidError(f"Can't open a window: {e}") from e
    window.title(f"{path.name}: drag a box around the focus area, then close this window")
    scale = min(1.0, window.winfo_screenwidth() * 0.9 / image.width, window.winfo_screenheight() * 0.8 / image.height)
    shown = ImageTk.PhotoImage(
        image.resize((round(image.width * scale), round(image.height * scale)), Image.Resampling.LANCZOS))
    canvas = tk.Canvas(window, width=shown.width(), height=shown.height(), cursor="crosshair", highlightthickness=0)
    canvas.pack()
    canvas.create_image(0, 0, image=shown, anchor="nw")
    status = tk.Label(window, text="Drag a box around the focus area.", anchor="w", padx=8, pady=6)
    status.pack(fill="x")
    window.resizable(False, False)
    outline = canvas.create_rectangle(0, 0, 0, 0, outline="#EF4444", width=2)
    start, last = (0, 0), None

    def press(event):
        nonlocal start
        start = (event.x, event.y)

    def drag(event):
        canvas.coords(outline, *start, event.x, event.y)

    def release(event):
        nonlocal last
        box = to_source_box(start, (event.x, event.y), scale, image.size)
        if box is None:
            return
        last = box
        print(focus_line(box), flush=True)
        window.clipboard_clear()
        window.clipboard_append(focus_line(box))
        status.config(text=f"Copied  {focus_line(box)}   Drag again for another box, or close this window.")

    canvas.bind("<ButtonPress-1>", press)
    canvas.bind("<B1-Motion>", drag)
    canvas.bind("<ButtonRelease-1>", release)
    window.mainloop()
    return last
