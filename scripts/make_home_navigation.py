"""Build the ProcTHOR house 43 route comparison from its two archived geometry recordings.

Usage: python scripts/make_home_navigation.py --native PATH_TO_HOUSE_43_NATIVE
Inputs: {bed_first,fridge_first}/{proxy.mp4,trace.jsonl}. Each proxy is the authors'
recorded egocentric AI2-THOR depth shading with instance/depth boundaries. The
source fixture is ProcTHOR-10K validation index 43 (zero-based), recorded with
AI2-THOR 5.0.0 (Unity f0825767cd50d69f666c7f282e54abfe58f1e917). Dataset:
https://github.com/allenai/procthor-10k/tree/439193522244720b86d8c81cde2e51e3a4d150cf . These media use
no RGB frame, texture or generated film. Requires Pillow, OpenCV, NumPy, and
imageio-ffmpeg. The full movie plays both clocks at 24 Hz. The short GIF cuts
between the start, the two stops, and the return, aligning the events by stage.
"""

import argparse
import hashlib
import json
from pathlib import Path

import cv2
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageColor, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
BRANCHES = ("bed_first", "fridge_first")
SOURCES = {
    "bed_first": ("1c4c5f65e65fd59e46920dc6957d59acada83ceac7610f80f88798f2bb22e937",
                  "d1eef6d209bbed6030d39ef40a4085c7951faed98926c4efd29026886dc5ca1a"),
    "fridge_first": ("3d524b4bc822c5b3741c19abff6c7d5134436c9559cde40dafdb65c70ff666bd",
                     "4ea738b059d077e79e046e26d36a07826ab47acb091673a8709c33e16eedbaa6"),
}
INK, MUTED = "#19323d", "#475e65"
COLORS = {"bed_first": "#006b5d", "fridge_first": "#705481"}
W, H = 1080, 570
CARD_W, CARD_H = 507, 380
# Fixed linear display curve for both streams. Release contains the same
# camera-frame extent and geometry, with no local enhancement or cropping.
LUT = [max(0, min(255, round((value - 125) * 1.62 + 47))) for value in range(256)]


def font(size, bold=False):
    for name in (("DejaVuSans-Bold.ttf", "Arial Bold.ttf", "LiberationSans-Bold.ttf") if bold
                 else ("DejaVuSans.ttf", "Arial.ttf", "LiberationSans-Regular.ttf")):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


FONTS = {key: font(size, bold) for key, size, bold in [
    ("heading", 26, True), ("route", 21, True), ("small", 17, False),
    ("event", 21, True), ("footer", 15, False)]}


class Route:
    def __init__(self, native, name):
        self.name = name
        video = native / name / "proxy.mp4"
        log = native / name / "trace.jsonl"
        hashes = tuple(hashlib.sha256(p.read_bytes()).hexdigest() for p in (video, log))
        if hashes != SOURCES[name]:
            raise ValueError(f"Unexpected house-43 source files for {name}")
        self.video = video
        self.rows = [json.loads(line) for line in log.read_text().splitlines()]
        self.count = len(self.rows)
        self.cap = cv2.VideoCapture(str(video))
        self.last = -1
        self.cached = None
        if int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT)) != self.count or self.cap.get(cv2.CAP_PROP_FPS) != 24:
            raise ValueError("Camera and trace are on different clocks")
        if [r["tick"] for r in self.rows] != list(range(self.count)):
            raise ValueError("Incomplete trace")
        self.stops = []
        for target in (("bed", "fridge") if name == "bed_first" else ("fridge", "bed")):
            held = [r["tick"] for r in self.rows if r["phase"] == "hold_" + target]
            if len(held) != 48 or held != list(range(held[0], held[0] + 48)):
                raise ValueError(f"Unexpected {target} hold")
            self.stops.append(held[0])
        for i in (0, self.count - 1):
            if self.rows[i]["object_pixels"]["sofa"] == 0:
                raise ValueError("The living room sofa is missing at the endpoint")

    def image(self, tick):
        if tick < self.last:
            raise ValueError("Camera frames must be requested in chronological order")
        while self.last < tick:
            ok, frame = self.cap.read()
            if not ok:
                raise ValueError(f"Truncated proxy {self.name}")
            self.last += 1
            if self.last == tick:
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                self.cached = Image.fromarray(gray).point(LUT).resize((CARD_W, CARD_H), Image.Resampling.LANCZOS)
        return self.cached

    def event(self, tick):
        if tick == 0:
            return "Start in living room"
        if tick == self.count - 1:
            return "Back at starting view"
        phase = self.rows[tick]["phase"]
        if phase == "return":
            return "Return to living room"
        action, target = phase.split("_")
        if action in ("hold", "arrive"):
            return "At " + target
        return "Approach " + target

    def close(self):
        self.cap.release()


def frames(route):
    # All clip pieces play at 1x. The GIF samples every other source frame.
    a, b = route.stops
    end = route.count - 1
    return [(0, 24), (a - 26, a + 28), (b - 26, b + 28), (end - 47, end + 1)]


def render(routes, ticks, footer):
    canvas = Image.new("RGB", (W, H), "white")
    draw = ImageDraw.Draw(canvas)
    draw.text((24, 11), "Reverse the stop order in one furnished home", font=FONTS["heading"], fill=INK)
    draw.text((W - 24, 17), "ProcTHOR  /  house 43", font=FONTS["small"], fill=MUTED, anchor="rt")
    for idx, (route, tick) in enumerate(zip(routes, ticks)):
        x = (24, 549)[idx]
        color = COLORS[route.name]
        first, second = (("Bed", "Fridge"), ("Fridge", "Bed"))[idx]
        draw.line((x, 54, x + CARD_W, 54), fill=color, width=3)
        draw.text((x, 62), f"{first} first, then {second.lower()}", fill=color, font=FONTS["route"])
        canvas.paste(route.image(tick), (x, 96))
        draw.text((x, 485), route.event(tick), fill=INK, font=FONTS["event"])
        draw.text((x + CARD_W, 489), f"{tick / 24:.1f} s  /  frame {tick}", font=FONTS["small"], fill=MUTED, anchor="rt")
    draw.line((24, 525, W - 24, 525), fill="#d1dddf")
    draw.text((24, 538), "Depth + instance boundaries", fill=MUTED, font=FONTS["footer"])
    draw.text((W - 24, 538), footer, fill=MUTED, font=FONTS["footer"], anchor="rt")
    return canvas


def preview_palette():
    # Reserve fine neutral steps for the depth image. Reuse one palette so
    # unchanged scene pixels have identical indices across all GIF frames.
    colors = [(g, g, g) for g in range(0, 256, 4)] + [(255, 255, 255)]
    for ink in (INK, MUTED, *COLORS.values(), "#d1dddf"):
        r, g, b = ImageColor.getrgb(ink)
        for i in range(24):
            colors.append(tuple(round(v + (255 - v) * i / 23) for v in (r, g, b)))
    palette = Image.new("P", (1, 1))
    palette.putpalette([v for rgb in colors for v in rgb] + [255] * (768 - len(colors) * 3))
    return palette


def encode(native, out, preview):
    routes = [Route(native, b) for b in BRANCHES]
    try:
        if preview:
            blocks = [frames(r) for r in routes]
            images = []
            palette = preview_palette()
            timing = []
            names = ("Start", "First stop", "Second stop", "Return")
            for i, spans in enumerate(zip(*blocks)):
                (l0, l1), (r0, r1) = spans
                if l1 - l0 != r1 - r0:
                    raise ValueError("Unmatched edit lengths")
                for a, b in zip(range(l0, l1, 2), range(r0, r1, 2)):
                    # Include the observed return frame in the final two-frame sample.
                    if i == 3 and a == l1 - 2:
                        a, b = l1 - 1, r1 - 1
                    image = render(routes, (a, b), f"{names[i]}  /  event-aligned excerpts at 1×")
                    scaled = image.resize((864, 456), Image.Resampling.LANCZOS)
                    images.append(scaled.quantize(palette=palette, dither=Image.Dither.NONE))
                    # GIF duty cycle approximates 12 Hz to its 10 ms precision.
                    j = len(images)
                    timing.append((round(j * 100 / 12) - round((j - 1) * 100 / 12)) * 10)
            images[0].save(out, save_all=True, append_images=images[1:], duration=timing,
                           optimize=False, loop=0, disposal=1)
        else:
            writer = imageio_ffmpeg.write_frames(str(out), size=(W, H), fps=24, codec="libx264",
                pix_fmt_in="rgb24", pix_fmt_out="yuv420p", macro_block_size=1,
                output_params=["-crf", "22", "-preset", "fast", "-movflags", "+faststart"])
            writer.send(None)
            try:
                for t in range(max(r.count for r in routes)):
                    ticks = [min(t, r.count - 1) for r in routes]
                    footer = "Continuous playback at 1×  /  same 24 Hz clock"
                    if t >= min(r.count for r in routes):
                        footer = "Bed-first route ended  /  last observed frame held"
                    writer.send(np.asarray(render(routes, ticks, footer)))
            finally:
                writer.close()
    finally:
        for route in routes:
            route.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=ROOT / "docs/media")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    encode(args.native, args.output / "home-navigation.mp4", False)
    encode(args.native, args.output / "home-navigation.gif", True)


if __name__ == "__main__":
    main()
