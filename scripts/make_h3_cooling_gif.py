"""Make the README coil-clock preview from the two unedited H3 video files.

Requires Pillow and FFmpeg. Each of the 60 source frames appears once, at half
the original playback speed. The magnifier displays the registered 93 x 79 visible-coil scoring region.
"""

import argparse
import csv
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
START, END = 590, 649
CROP = (395, 256, 488, 335)
FRAME_SIZE = (640, 480)
TEAL, PLUM, INK = "#00756D", "#74498D", "#172A37"
PAPER, GRAY = "#F7F8F5", "#455961"


def font(size, bold=False):
    for face in (f"DejaVuSans{'-Bold' if bold else ''}.ttf",
                 f"Arial{' Bold' if bold else ''}.ttf"):
        try:
            return ImageFont.truetype(face, size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def extract(ffmpeg, movie, directory, name):
    output = directory / f"{name}-%03d.png"
    subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "error", "-i", str(movie), "-an",
                    "-vf", f"select=between(n\\,{START}\\,{END})", "-fps_mode", "passthrough",
                    "-start_number", str(START), str(output)], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ffmpeg", default=shutil.which("ffmpeg") or "ffmpeg")
    parser.add_argument("--source-dir", type=Path, default=ROOT / "docs/media/h3")
    parser.add_argument("--output", type=Path, default=ROOT / "docs/media/h3-cooling.gif")
    args = parser.parse_args()

    pair = json.loads((ROOT / "examples/render/kitchen_clock_pair.json").read_text())
    expected = pair["branches"]["early"]["readout"]
    sources = {name: args.source_dir / f"cooling-{name}.mp4" for name in ("matched", "swapped")}
    for name, path in sources.items():
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected[name]["video_sha256"]:
            raise ValueError(f"Unexpected source movie for {name}")
    with (ROOT / "examples/audit/cooling_traces.csv").open() as stream:
        evidence = {(row["stage"], int(row["frame"])): int(row["warm_pixels"])
                    for row in csv.DictReader(stream)
                    if row["motion"] == "early" and row["fully_exposed"] == "1"}
    cutoff = {}
    for name in sources:
        suffix = [evidence[name + "_h3", t] >= 32 for t in range(568, 664)]
        edges = [568 + i for i in range(1, len(suffix)) if suffix[i] != suffix[i-1]]
        if not suffix[0] or suffix[-1] or len(edges) != 1:
            raise ValueError("Expected one persistent visible fall")
        cutoff[name] = edges[0]

    fonts = {k: font(*k) for k in [(27, True), (18, True), (16, False), (14, False), (22, True)]}
    with TemporaryDirectory() as temp:
        directory = Path(temp)
        for name, path in sources.items():
            extract(args.ffmpeg, path, directory, name)
        for t in range(START, END + 1):
            page = Image.new("RGB", (872, 551), PAPER)
            draw = ImageDraw.Draw(page)
            draw.text((20, 10), "One robot motion, two burner clocks", font=fonts[27, True], fill=INK)
            draw.text((20, 47), "Original H3 frames   /   Seed 73   /   Half-speed playback",
                      font=fonts[16, False], fill=GRAY)
            draw.text((851, 16), f"Frame {t}", anchor="ra", font=fonts[22, True], fill=INK)
            for i, name in enumerate(sources):
                x = 20 + 427 * i
                color = TEAL if i == 0 else PLUM
                draw.line((x, 77, x + 404, 77), fill=color, width=3)
                draw.text((x, 88), ("Matched clock" if i == 0 else "Swapped clock"),
                          font=fonts[18, True], fill=color)
                with Image.open(directory / f"{name}-{t:03d}.png") as raw:
                    if raw.size != FRAME_SIZE:
                        raise ValueError("Unexpected source dimensions")
                    full = raw.convert("RGB")
                thumb = full.resize((404, 303), Image.Resampling.LANCZOS)
                rect = tuple(round(v * 404 / 640) for v in CROP)
                ImageDraw.Draw(thumb).rectangle(rect, outline="#FFFFFF", width=1)
                page.paste(thumb, (x, 119))
                zoom = full.crop(CROP).resize((137, 116), Image.Resampling.LANCZOS)
                page.paste(zoom, (x, 428))
                warm = evidence[name + "_h3", t]
                appears = "Glowing" if warm >= 32 else "Dark"
                draw.text((x+152, 440), appears, font=fonts[22, True], fill=INK)
                draw.text((x+152, 478), f"Visible cooling at frame {cutoff[name]}",
                          font=fonts[16, False], fill=GRAY)
                draw.text((x+152, 505), f"Coil region   /   {warm} warm pixels",
                          font=fonts[14, False], fill=GRAY)
            page.save(directory / f"panel-{t:03d}.png", compress_level=1)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        filt = "split[x][y];[x]palettegen[p];[y][p]paletteuse=dither=bayer:bayer_scale=4"
        subprocess.run([args.ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-framerate", "12",
                        "-start_number", str(START), "-i", str(directory / "panel-%03d.png"),
                        "-filter_complex", filt, "-loop", "0", str(args.output)], check=True)


if __name__ == "__main__":
    main()
