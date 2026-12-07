"""Rebuild the cooling-clock animation from the original material proxy and public measurements.

Requires Python, Pillow, and ffmpeg with libx264. Run from the repository root:
    python scripts/make_clock_audit.py --proxy path/to/early/fitted/future_material/proxy.mp4
The public CSV records the early-motion camera readout for seed 73. The supplied
video is the LIBERO simulator material pass. No H3 output pixels appear here.
"""

import argparse
import csv
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "examples" / "audit"
FIRST, LAST, FPS = 568, 663, 24
W, H = 1080, 530
INK, MUTED, GRID = "#172A37", "#465B65", "#D4DFE2"
TEAL, PURPLE = "#006F66", "#794D94"
PANEL = (24, 136, 464, 466)
CHART = (552, 190, 1038, 395)
THRESHOLD = 32


@lru_cache(maxsize=30)
def font(size, bold=False):
    names = (
        ("DejaVuSans-Bold.ttf", "Arial Bold.ttf", "LiberationSans-Bold.ttf")
        if bold else ("DejaVuSans.ttf", "Arial.ttf", "LiberationSans-Regular.ttf")
    )
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    raise RuntimeError("Install DejaVu Sans, Liberation Sans or Arial to redraw the preview")


def readings():
    traces = {"matched_h3": [], "swapped_h3": []}
    with (DATA / "cooling_traces.csv").open() as handle:
        for row in csv.DictReader(handle):
            stage = row["stage"]
            if stage in traces and row["motion"] == "early":
                if int(row["frame"]) != FIRST + len(traces[stage]) or row["fully_exposed"] != "1":
                    raise ValueError("The audit needs continuous, exposed surface measurements")
                traces[stage].append(int(row["warm_pixels"]))
    edges = {}
    for stage, counts in traces.items():
        if len(counts) != LAST - FIRST + 1:
            raise ValueError("Incomplete warm-pixel trace")
        hot = [c >= THRESHOLD for c in counts]
        transitions = [FIRST + i for i in range(1, len(hot)) if hot[i - 1] != hot[i]]
        if not hot[0] or hot[-1] or len(transitions) != 1:
            raise ValueError("Expected exactly one persistent cooling edge")
        edges[stage] = transitions[0]
    return traces, edges


def point(frame, count):
    left, top, right, bottom = CHART
    return (left + (frame - FIRST) / (LAST - FIRST) * (right - left),
            bottom - count / 1000 * (bottom - top))


def trace_line(draw, counts, frame, color, dashed):
    points = [point(FIRST + i, c) for i, c in enumerate(counts[:frame - FIRST + 1])]
    # Absolute frame-index dash phase remains stable as the trace grows.
    for j in range(1, len(points)):
        if not dashed or j % 4 != 0:
            draw.line([points[j - 1], points[j]], fill=color, width=4)
    x, y = points[-1]
    if dashed:
        draw.polygon([(x, y-5), (x+5, y), (x, y+5), (x-5, y)], fill=color)
    else:
        draw.ellipse((x-4, y-4, x+4, y+4), fill=color)


def render_frame(proxy, t, series, edges):
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    def label(x, y, text, size, color=INK, bold=False, anchor="la"):
        d.text((x, y), text, font=font(size, bold), fill=color, anchor=anchor)
    label(24, 14, "Same robot motion, two rendering clocks", 36, bold=True)
    label(25, 65, "Kitchen shutoff   /   early rule   /   seed 73", 20, MUTED)
    label(W-26, 67, f"Frame {t:03d} of {LAST}", 19, MUTED, anchor="ra")
    d.line((24, 104, W-24, 104), fill=GRID, width=2)
    label(24, 111, "MATERIAL PROXY", 17, TEAL, True)
    label(515, 111, "H3 VIDEO MEASUREMENTS", 17, TEAL, True)
    img.paste(proxy.resize((440, 330), Image.Resampling.LANCZOS), PANEL[:2])
    label(515, 147, "Warm pixels on the visible coil", 22, bold=True)
    left, top, right, bottom = CHART
    for count in (0, 400, 800):
        _, y = point(FIRST, count)
        d.line((left, y, right, y), fill=GRID, width=1)
        label(left-8, y, str(count), 15, MUTED, anchor="rm")
    cutoff_y = point(FIRST, THRESHOLD)[1]
    for x in range(left, right, 6):
        d.line((x, cutoff_y, min(x+3, right), cutoff_y), fill="#596D75", width=2)
    for tick in (570, 590, 610, 630, 650):
        x, _ = point(tick, 0)
        label(x, bottom+8, str(tick), 15, MUTED, anchor="ma")
    label(right, bottom+8, "frame", 14, MUTED, anchor="ra")
    for name, color, dashed in (("matched_h3", TEAL, False), ("swapped_h3", PURPLE, True)):
        trace_line(d, series[name], t, color, dashed)
        edge = edges[name]
        if t >= edge:
            x, y = point(edge, 0)
            d.line((x, y-8, x, y-28), fill=color, width=2)
            label(x + 9, y-50, str(edge), 20, color, True)
    y = 448
    d.line((520, y, 553, y), fill=TEAL, width=4)
    label(560, y, "Matched clock", 18, TEAL, True, "lm")
    for x in (733, 744, 755):
        d.line((x, y, x+7, y), fill=PURPLE, width=4)
    label(770, y, "Swapped clock", 18, PURPLE, True, "lm")
    d.line((24, 482, W-24, 482), fill=GRID)
    label(24, 491, "Source 24 fps   /   real time", 18, MUTED)
    label(W-24, 491, "Cooling: below 32 warm pixels through frame 663", 18, MUTED, anchor="ra")
    return img


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--proxy", type=Path, required=True)
    p.add_argument("--ffmpeg", default="ffmpeg")
    p.add_argument("--out", type=Path, default=ROOT / "docs" / "media")
    args = p.parse_args()
    expected = json.loads((DATA / "source_hashes.json").read_text())["early/material_proxy"]["video_sha256"]
    if hashlib.sha256(args.proxy.read_bytes()).hexdigest() != expected:
        raise ValueError("The proxy does not match the registered fitted early-motion clip")
    traces, edges = readings()
    output = args.out.resolve()
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        subprocess.run([args.ffmpeg, "-loglevel", "error", "-i", str(args.proxy), "-vf",
                        f"trim=start_frame={FIRST}:end_frame={LAST+1},setpts=PTS-STARTPTS",
                        "-fps_mode", "passthrough", str(folder / "proxy-%03d.png")], check=True)
        for t in range(FIRST, LAST+1):
            n = t - FIRST + 1
            with Image.open(folder / f"proxy-{n:03d}.png") as proxy:
                image = render_frame(proxy, t, traces, edges)
                image.save(folder / f"card-{n:03d}.png", compress_level=1)
        seq = [args.ffmpeg, "-v", "error", "-y", "-framerate", str(FPS), "-i", str(folder / "card-%03d.png")]
        subprocess.run(seq + ["-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
                              "-movflags", "+faststart", str(output / "clock-audit.mp4")], check=True)
        # Palette from every preview frame, exact repeated outlines preserved.
        palette = folder / "palette.png"
        subprocess.run(seq + ["-vf", "fps=12,palettegen", "-frames:v", "1", str(palette)], check=True)
        subprocess.run(seq + ["-i", str(palette), "-lavfi", "fps=12[x];[x][1:v]paletteuse=dither=none",
                              "-loop", "0", str(output / "clock-audit.gif")], check=True)


if __name__ == "__main__":
    main()
