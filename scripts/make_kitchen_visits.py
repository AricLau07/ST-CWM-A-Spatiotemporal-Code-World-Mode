"""Compose the two original kitchen material proxies using Pillow, NumPy and ffmpeg.

From the checkout, run: python scripts/make_kitchen_visits.py --study path/to/visits_pair
The input must have single/ and clear_release/ fitted/future{,_material}/ recordings.
"""

import argparse
import hashlib
from pathlib import Path
import subprocess
import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
FPS, WIDTH, HEIGHT = 24, 1040, 548
BRANCHES = ("single", "clear_release")
PROXIES = (
    "a476430f4ca19b284d80ed09fa1460956aeb2c76027b2b3568b8a9d4fa0c08ae",
    "f73c08be1783e7db981f7c3a4c31584ea218dcf957795af8eb39e0173bc1dd43",
)
INK, MUTED, GREEN, VIOLET = "#172A37", "#495C65", "#006F66", "#794D94"


def font(size, bold=False):
    names = (("DejaVuSans-Bold.ttf", "Arial Bold.ttf", "LiberationSans-Bold.ttf")
             if bold else ("DejaVuSans.ttf", "Arial.ttf", "LiberationSans-Regular.ttf"))
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    raise RuntimeError("Install DejaVu Sans, Liberation Sans or Arial")


def template():
    base = Image.new("RGB", (WIDTH, HEIGHT), "white")
    d = ImageDraw.Draw(base)
    d.text((24, 11), "One stove visit or two?", font=font(35, True), fill=INK)
    d.text((24, 58), "Same kitchen and final goal. Change the rule between pickup and return.",
           font=font(19), fill=MUTED)
    d.line((24, 94, WIDTH-24, 94), fill="#D4DFE2", width=2)
    for label, x, color in (("SINGLE VISIT", 24, GREEN), ("TWO VISITS", 533, VIOLET)):
        d.text((x, 102), label, font=font(17, True), fill=color)
    d.line((24, 501, WIDTH-24, 501), fill="#D4DFE2")
    return base


def status(frame, atoms):
    lit, burner, table = atoms[frame]
    location = "on burner" if burner else "on table" if table else "in transit"
    return f"Pot {location}  /  stove {'on' if lit else 'off'}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, required=True)
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument("--out", type=Path, default=ROOT / "docs" / "media")
    opts = parser.parse_args()
    out = opts.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    frames = [*range(0, 664, 4), 663]
    atoms, proxies = [], []
    for branch, expected in zip(BRANCHES, PROXIES):
        fitted = opts.study / branch / "fitted"
        proxy = fitted / "future_material" / "proxy.mp4"
        if hashlib.sha256(proxy.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Material proxy checksum mismatch for {branch}")
        proxies.append(proxy)
        with np.load(fitted / "future" / "physical.npz", allow_pickle=False) as archive:
            atoms.append(archive["atoms"].copy())
    if any(trace.shape != (664, 3) for trace in atoms):
        raise ValueError("Expected 664 synchronized stove, burner and table observations")
    if not (atoms[0][500].tolist() == [True, False, True]
            and atoms[1][500].tolist() == [True, True, False]
            and all(a[-1].tolist() == [True, False, True] for a in atoms)):
        raise ValueError("Observed mid-episode and terminal predicates disagree with registration")

    base = template()
    status_font, clock_font = font(17, True), font(16)
    with tempfile.TemporaryDirectory() as scratch:
        tmp = Path(scratch)
        # The two inputs share a camera, and use exactly the same retained frame indices.
        for index, proxy in enumerate(proxies):
            subprocess.run([opts.ffmpeg, "-v", "error", "-i", str(proxy), "-vf",
                            "select='not(mod(n,4))+eq(n,663)',scale=484:363:flags=lanczos",
                            "-fps_mode", "passthrough", str(tmp / f"p{index}-%03d.png")], check=True)
        mp4 = out / "kitchen-visits.mp4"
        args = [opts.ffmpeg, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                "-video_size", f"{WIDTH}x{HEIGHT}", "-framerate", str(FPS), "-i", "-",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19", "-movflags", "+faststart", str(mp4)]
        with subprocess.Popen(args, stdin=subprocess.PIPE) as encoder:
            for seq, frame in enumerate(frames, 1):
                card = base.copy()
                for i, x in enumerate((24, 533)):
                    with Image.open(tmp / f"p{i}-{seq:03d}.png") as im:
                        card.paste(im, (x, 133))
                d = ImageDraw.Draw(card)
                for i, x, color in ((0, 510, GREEN), (1, WIDTH-24, VIOLET)):
                    d.text((x, 102), status(frame, atoms[i]), font=status_font, fill=color, anchor="ra")
                hold = {500: 27, 663: 20}.get(frame, 1)
                note = "Material proxies   /   4x playback" if hold == 1 else "Material proxies   /   paused"
                d.text((24, 514), note, font=clock_font, fill=MUTED)
                d.text((WIDTH-24, 514), f"Source frame {frame} / 663", font=clock_font, fill=MUTED, anchor="ra")
                buf = card.tobytes()
                for _ in range(hold):
                    encoder.stdin.write(buf)
            encoder.stdin.close()
            if encoder.wait() != 0:
                raise RuntimeError("H.264 encoding failed")

        gif = out / "kitchen-visits.gif"
        palette = tmp / "palette.png"
        subprocess.run([opts.ffmpeg, "-v", "error", "-y", "-i", str(mp4), "-vf",
                        "fps=12,scale=832:-2:flags=lanczos,palettegen",
                        "-frames:v", "1", str(palette)], check=True)
        subprocess.run([opts.ffmpeg, "-v", "error", "-y", "-i", str(mp4), "-i", str(palette),
                        "-lavfi", "fps=12,scale=832:-2:flags=lanczos[x];[x][1:v]paletteuse=dither=none",
                        "-loop", "0", str(gif)], check=True)


if __name__ == "__main__":
    main()
