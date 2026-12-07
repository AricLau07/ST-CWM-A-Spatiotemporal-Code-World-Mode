"""Rebuild the house 43, seed 73 RGB film contact sheet. Requires OpenCV and Pillow.

Each stop is shown at offset 24 in its 48-frame registered stop window.
Indices are zero-based on the original 24 Hz H3 videos. No frame is cropped
or color-corrected. Run from any directory with python scripts/make_home_h3.py.
"""

import csv
import hashlib
from pathlib import Path

import cv2
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
MEDIA = ROOT / "docs" / "media"
# The start of each stop is recorded by the house 43 geometry replay. The
# two generated videos share its simulation frame clock.
ROUTES = (
    ("bed_first", "Bed first", ("Bed", "Fridge"), (173, 522),
     "7693a543a2c85990bdeb6a4d4c8633e6dafae73e5558760ad319266b477a629b"),
    ("fridge_first", "Fridge first", ("Fridge", "Bed"), (161, 519),
     "9ca10b7682e782da6b18c9d4d9ae785daacb7e2ee6fb87f2dc3612f790a7daa6"),
)
INK, MUTED = "#19323d", "#475e65"
TILE = (432, 324)
GAP, MARGIN = 16, 24


def font(size, bold=False):
    candidates = (("DejaVuSans-Bold.ttf", "Arial Bold.ttf", "LiberationSans-Bold.ttf")
                  if bold else ("DejaVuSans.ttf", "Arial.ttf", "LiberationSans-Regular.ttf"))
    for candidate in candidates:
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def frames(path, ticks):
    video = cv2.VideoCapture(str(path))
    try:
        if video.get(cv2.CAP_PROP_FPS) != 24:
            raise ValueError(f"Unexpected frame clock in {path}")
        for tick in ticks:
            if not video.set(cv2.CAP_PROP_POS_FRAMES, tick):
                raise ValueError(f"Could not seek to {tick} in {path}")
            ok, frame = video.read()
            if not ok or frame.shape[:2] != (480, 640):
                raise ValueError(f"Missing native frame {tick} in {path}")
            yield Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)).resize(
                TILE, Image.Resampling.LANCZOS)
    finally:
        video.release()


def main():
    with (ROOT / "results" / "home_stops.csv").open(newline="") as records:
        rows = [r for r in csv.DictReader(records) if r["house"] == "val_0043" and r["seed"] == "73"]
    observed = sorted((r["order"], r["first_stop"], r["second_stop"]) for r in rows)
    if observed != [(route[0], "confirmed", "confirmed") for route in ROUTES]:
        raise ValueError("The independent stop audit does not match this figure")

    width = 2 * MARGIN + 3 * TILE[0] + 2 * GAP
    sheet = Image.new("RGB", (width, 858), "white")
    draw = ImageDraw.Draw(sheet)
    title, heading, label = font(40, True), font(28, True), font(28, True)
    note = font(21)
    frame_label = font(24)
    draw.text((MARGIN, 17), "One home, two visit orders", font=title, fill=INK, anchor="lt")
    draw.text((width - MARGIN, 32), "H3 video frames   /   House 43   /   Seed 73",
              font=note, fill=MUTED, anchor="rt")
    draw.line((MARGIN, 70, width - MARGIN, 70), fill="#bdc8cb", width=2)
    for col, text in enumerate(("Start in the living room", "First stop", "Second stop")):
        left = MARGIN + col * (TILE[0] + GAP)
        draw.text((left, 88), text, font=heading, fill=INK, anchor="lt")
    for row, (name, route_label, targets, starts, fingerprint) in enumerate(ROUTES):
        path = MEDIA / "h3" / ("home-" + name.replace("_", "-") + ".mp4")
        if hashlib.sha256(path.read_bytes()).hexdigest() != fingerprint:
            raise ValueError(f"Unexpected film for {name}")
        ticks = (0, starts[0] + 24, starts[1] + 24)
        top = (126, 496)[row]
        accent = ("#006b5d", "#705481")[row]
        for col, (frame, tick, caption) in enumerate(zip(frames(path, ticks), ticks, (route_label, *targets))):
            left = MARGIN + col * (TILE[0] + GAP)
            sheet.paste(frame, (left, top))
            y = top + TILE[1] + 10
            draw.text((left, y), caption, font=label, fill=accent if col == 0 else INK, anchor="lt")
            draw.text((left + TILE[0], y + 2), f"Frame {tick}", font=frame_label, fill=MUTED, anchor="rt")
    sheet.save(MEDIA / "home-h3.jpg", quality=93, subsampling=0, optimize=True)


if __name__ == "__main__":
    main()
