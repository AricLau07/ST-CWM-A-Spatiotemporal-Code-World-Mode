"""Build the public navigation GIF and MP4 from the registered control fixtures.

Run from the repository root with the physics extra and FFmpeg installed:
    python scripts/make_navigation_video.py

--ffmpeg accepts a standalone FFmpeg binary. The two panels show a calibrated
geometry proxy overlaid with station labels and the robot's trail. All numbers
are video frames relative to the cue unless the displayed clock says "episode".
"""

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from examples.control.replay import replay
from st_cwm.control import solve

FIXTURE = ROOT / "examples/control"
OUTPUT = ROOT / "docs/media"
W, H = 1000, 582
BG, INK, GRAY = "#F6F7F4", "#162D36", "#415860"
EARLY, LATE = "#00756D", "#74498D"
CROP = (80, 69, 560, 410)
FRAMES, FPS = 124, 24


def font(size, bold=False):
    descriptor = "Bold" if bold else "Regular"
    names = (f"DejaVuSans{'-Bold' if bold else ''}.ttf",
             f"LiberationSans-{descriptor}.ttf",
             f"Arial{' Bold' if bold else ''}.ttf")
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


FONTS = {(size, bold): font(size, bold) for size, bold in
         ((33, True), (21, True), (17, False), (16, True), (15, False), (14, True))}


def label(draw, xy, text, size, color=INK, bold=False, anchor="la"):
    draw.text(xy, text, font=FONTS[size, bold], fill=color, anchor=anchor)


def paired_replay(rule_name, neutral):
    room = FIXTURE / "room"
    request = FIXTURE / f"{rule_name}.json"
    rule = json.loads(request.read_text())
    decision = solve(request, FIXTURE / "scene.bddl", room)
    branch = decision["branches"]["blue"]
    with np.load(room / branch["rehearsal"], allow_pickle=False) as saved:
        commands = saved["command"]
        assert hashlib.sha256(commands.tobytes()).hexdigest() == branch["command_sha256"]
        xy, contacts, proxies = replay(room, commands, range(FRAMES))
        np.testing.assert_allclose(xy, saved["xy"], atol=1e-8, rtol=0)
        np.testing.assert_array_equal(contacts, saved["hits"])

    pulse = neutral["pulse_frame"]
    bands = neutral["rows"][branch["candidate_index"]]["neutral_intervals"]
    side = decision["station_sides"]
    stop = bands[f"stopped_{side['A']}"][0]
    entry = bands[f"inside_{side['B']}"][0][0]
    guard, = [clause["G"][2]["or"][1]["and"] for clause in rule["tl"]["and"]
              if isinstance(clause["G"][2], dict)
              and clause["G"][2]["or"][0] == {"not": "blue"}]
    window, = [term["U"][:2] for term in guard if "U" in term
               and term["U"][2:] == [{"not": "inB"}, "inB"]]
    assert window[0] <= entry - pulse <= window[1]
    assert bands["home"][0][0] == 0 and bands["home"][-1][-1] == FRAMES - 1
    # The robot's published instance shade is 238. Read its projected positions
    # from the camera raster itself, including perspective and occlusion.
    positions = []
    for idx in range(FRAMES):
        ys, xs = np.nonzero(proxies[idx] == 238)
        if not len(xs):
            raise ValueError(f"Robot not visible at frame {idx}")
        positions.append((round(xs.mean()), round(ys.mean())))
    return proxies, positions, stop, window, entry, bands["home"][-1][0], xy


def panel(canvas, x, early, recording, frame, pulse):
    proxies, positions, (stop_lo, stop_hi), (low, high), entry, home, _ = recording
    color = EARLY if early else LATE
    ink_on_map = "#B0F0DF" if early else "#EAC8FF"
    width = 458
    d = ImageDraw.Draw(canvas)
    d.line((x, 84, x + width, 84), fill=color, width=3)
    label(d, (x, 97), "Early arrival" if early else "Late arrival", 21, color, True)
    label(d, (x + width, 102), f"B entry window  +{low} to +{high}", 16, INK, True, "ra")
    original = Image.fromarray(proxies[frame]).convert("RGB")
    m = ImageDraw.Draw(original)
    if frame:
        m.line(positions[:frame + 1], fill=ink_on_map, width=3, joint="curve")
    px, py = positions[frame]
    m.ellipse((px-19, py-19, px+19, py+19), outline=ink_on_map, width=3)
    # A and B are fixed physical regions for the released calibration.
    for center, name in (((230, 149), "A"), ((405, 149), "B"), ((319, 361), "Home")):
        m.text(center, name, font=FONTS[16, True], anchor="mm",
               fill="#FFFFFF", stroke_width=2, stroke_fill="#323A40")
    crop = original.crop(CROP).resize((width, 325), Image.Resampling.LANCZOS)
    canvas.paste(crop, (x, 133))
    if frame < pulse:
        status = "Waiting for the blue cue"
    elif stop_lo <= frame <= stop_hi:
        status = f"Stopped at A   {frame-stop_lo+1} / {stop_hi-stop_lo+1} frames"
    elif frame < stop_lo:
        status = "Moving to station A"
    elif frame < entry:
        status = "Moving to station B"
    elif frame < home:
        status = f"Entered B at +{entry-pulse} frames"
    else:
        status = f"Back home   ·   B entry was +{entry-pulse}"
    label(d, (x, 472), status, 16, INK, True)
    zero_x, end_x, line_y = x + 9, x + width - 8, 516
    pulse_to_end = FRAMES-1-pulse

    def to_x(t):
        return round(zero_x + t * (end_x - zero_x) / pulse_to_end)

    d.line((zero_x, line_y, end_x, line_y), fill="#ADB9BA", width=2)
    d.rounded_rectangle((to_x(low), line_y-6, to_x(high), line_y+6),
                        radius=3, fill="#D1E6DF" if early else "#E5DCEA", outline=color)
    if frame >= pulse:
        marker = to_x(frame-pulse)
        d.line((marker, line_y-9, marker, line_y+10), fill=INK, width=3)
    if frame >= entry:
        d.ellipse((to_x(entry-pulse)-4, line_y-4, to_x(entry-pulse)+4, line_y+4), fill=color)
    label(d, (x, 532), "0  cue", 15, GRAY)
    label(d, (x+width, 532), "frames after cue", 15, GRAY, anchor="ra")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ffmpeg", default=shutil.which("ffmpeg") or "ffmpeg")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    neutral = json.loads((FIXTURE / "room/neutral_rehearsals.json").read_text())
    early, late = [paired_replay(name, neutral) for name in ("early", "late")]
    np.testing.assert_array_equal(early[0][0], late[0][0])
    np.testing.assert_allclose(early[-1][[0, -1]], late[-1][[0, -1]], atol=1e-8, rtol=0)
    mp4 = args.output / "navigation.mp4"
    encode = [args.ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
              "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
              "-i", "-", "-an", "-c:v", "libx264", "-crf", "18", "-preset", "medium",
              "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(mp4)]
    with subprocess.Popen(encode, stdin=subprocess.PIPE) as proc:
        for n in range(FRAMES):
            canvas = Image.new("RGB", (W, H), BG)
            d = ImageDraw.Draw(canvas)
            label(d, (30, 13), "Changing when the robot reaches B", 33, bold=True)
            label(d, (32, 55), "One starting scene   /   Visit A, then B, and return home", 17, GRAY)
            label(d, (970, 18), f"{n/FPS:.2f} s", 21, bold=True, anchor="ra")
            label(d, (970, 50), "episode time", 15, GRAY, anchor="ra")
            panel(canvas, 30, True, early, n, neutral["pulse_frame"])
            panel(canvas, 512, False, late, n, neutral["pulse_frame"])
            proc.stdin.write(canvas.tobytes())
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError("FFmpeg failed to encode the full-rate video")
    preview = "fps=12,scale=840:-1:flags=lanczos,split[x][y];[x]palettegen[p];[y][p]paletteuse=dither=bayer:bayer_scale=4"
    subprocess.run([args.ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", str(mp4),
                    "-filter_complex", preview, "-loop", "0", str(args.output / "navigation.gif")], check=True)


if __name__ == "__main__":
    main()
