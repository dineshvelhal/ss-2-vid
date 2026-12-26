"""Temporary check of zoom, voice and speed. Deleted once the real renderer exists."""
import argparse
import time
from pathlib import Path

from PIL import Image

from ss2vid.encode import encode
from ss2vid.framing import blend_views, focus_view, full_view, plan_frame
from ss2vid.models import Box, Voice
from ss2vid.voice import narrate

p = argparse.ArgumentParser()
p.add_argument("image")
p.add_argument("box", nargs=4, type=int)
p.add_argument("line")
p.add_argument("--engine", default="kokoro")
p.add_argument("--voice")
p.add_argument("--out", default="slice.mp4")
a = p.parse_args()

SIZE, FPS = (1920, 1080), 30
started = time.perf_counter()
clip = narrate({(1, 1): a.line}, Voice(a.engine, a.voice))[(1, 1)]
voiced = time.perf_counter()

image, focus = Image.open(a.image).convert("RGB"), Box(*a.box)
plan = plan_frame(image.size, SIZE, [focus])
stage = Image.new("RGB", plan.stage_size, "#0F172A")
stage.paste(image, plan.offset)
start, (end, limited) = full_view(plan), focus_view(plan, focus, SIZE)
moving = []


def frames():
    last = None
    for n in range(round((0.8 + clip.length + 0.5) * FPS)):
        t = n / FPS / 0.8
        if t < 1 or last is None or n / FPS - 0.8 < 1 / FPS:
            begin = time.perf_counter()
            v = blend_views(start, end, t)
            last = stage.resize(SIZE, Image.Resampling.BICUBIC, box=(v.x, v.y, v.x + v.w, v.y + v.h)).tobytes()
            moving.append(time.perf_counter() - begin)
        yield last


# The narration starts when the view settles, so put 0.8 s of silence before it.
import wave  # noqa: E402

track = Path(a.out).with_suffix(".wav")
with wave.open(str(clip.path)) as r, wave.open(str(track), "wb") as w:
    w.setparams(r.getparams())
    w.writeframes(bytes(2 * int(0.8 * r.getframerate())) + r.readframes(r.getnframes()))
encode(frames(), SIZE, FPS, track, Path(a.out))
track.unlink()
done = time.perf_counter()
print(f"{a.out}: speech {clip.length:.1f}s, voice {voiced - started:.1f}s, video {done - voiced:.1f}s, "
      f"{1000 * sum(moving) / len(moving):.0f} ms per moving picture, zoom limited: {limited}")
