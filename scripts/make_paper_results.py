"""Redraw three paired manuscript comparisons from the two released case tables.

Run with Python and Matplotlib: python scripts/make_paper_results.py
Figure review follows Kassis et al., Scientific Agent Skills (2026),
https://doi.org/10.48550/arXiv.2609.00065.
"""

import csv
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
TEAL, RUST, GRAY = "#087768", "#a74d29", "#626a7a"
INK, MUTED, RULE = "#18313f", "#465d68", "#d4dddf"


def load():
    with (ROOT / "results/planning_cases.csv").open() as f:
        plans = list(csv.DictReader(f))
    with (ROOT / "results/render_cases.csv").open() as f:
        renders = list(csv.DictReader(f))
    groups = [
        ("Signal navigation", "All five trigger histories must pass", [
            ("direct", "Direct action selection"), ("translation", "Rule parsing + search")]),
        ("Lamp and route", "Visible cue and robot response must agree", [
            ("ordinary_h3", "Ordinary H3"), ("lamp_clamp", "ST-CWM lamp clamp"),
            ("correct_overlay", "Correct overlay"), ("wrong_overlay", "Wrong-color overlay")]),
        ("Burner cooling", "Visible cooling must fall inside the requested window", [
            ("ordinary_text", "Ordinary text"), ("detailed_text", "Detailed text"),
            ("detailed_text_and_coil_clamp", "Detailed text + coil clamp"),
            ("correct_overlay", "Correct overlay")]),
    ]
    panels = []
    for idx, (title, criterion, methods) in enumerate(groups):
        rows = plans if idx == 0 else [
            r for r in renders if r["domain"] == ("navigation" if idx == 1 else "kitchen")]
        by_method = {}
        for r in rows:
            if idx == 0:
                key = r["family"], r["layout"], r["binding"], r["version"], r["task"]
                status = {"1": "Pass", "0": "Fail"}[r["task_pass"]]
                if int(r["histories_assigned"]) != 5:
                    raise ValueError(f"Unexpected number of histories for {key}")
            else:
                key = r["rule"], int(r["seed"])
                status = {"satisfied": "Pass", "violated": "Fail", "unknown": "Unknown"}[r["verdict"]]
            group = by_method.setdefault(r["method"], {})
            if key in group:
                raise ValueError(f"Duplicate case {key} for {r['method']}")
            group[key] = status
        if set(by_method) != {key for key, _ in methods}:
            raise ValueError(f"Unexpected arms in {title}")
        keys = sorted(by_method[methods[0][0]])
        if len(keys) != 24 or any(set(group) != set(keys) for group in by_method.values()):
            raise ValueError(f"Incomplete paired case table in {title}")
        headings = ([("Early window", 12), ("Late window", 12)] if idx != 1 else
                    [("Room 1 · amber", 6), ("Room 1 · blue", 6),
                     ("Room 2 · amber", 6), ("Room 2 · blue", 6)])
        sizes = [sum(key[0] == tag for key in keys) for tag in sorted({key[0] for key in keys})]
        if sizes != [width for _, width in headings]:
            raise ValueError(f"Unexpected case groups in {title}")
        arms = [(label, [by_method[name][key] for key in keys]) for name, label in methods]
        panels.append((title, criterion, headings, arms))
    return panels


def draw():
    with plt.rc_context({"font.family": "DejaVu Sans", "axes.unicode_minus": False}):
        fig = plt.figure(figsize=(12.1, 7.08), facecolor="white")
        ax = fig.add_axes([0, 0, 1, 1], xlim=(0, 100), ylim=(0, 100))
        ax.set_axis_off()

        def label(x, y, text, size, *, color=INK, bold=False, align="left"):
            ax.text(x, y, text, fontsize=size, ha=align, va="center",
                    fontweight="bold" if bold else "normal", color=color)

        def mark(x, y, status):
            style = {
                "Pass": dict(marker="o", color=TEAL, linewidths=0, s=46),
                "Fail": dict(marker="x", color=RUST, linewidths=1.5, s=34),
                "Unknown": dict(marker="o", facecolors="white", edgecolors=GRAY, linewidths=1.3, s=40),
            }
            ax.scatter(x, y, **style[status], zorder=3)

        label(2.4, 95.2, "Task execution and visible events", 21.5, bold=True)
        label(2.4, 89.6, "Each row contains 24 cases. Columns align across methods within each experiment.", 11.8, color=MUTED)
        count_x = [84.2, 89.6, 96.0]
        for x, name in zip(count_x, ("Pass", "Fail", "Unknown")):
            mark(x, 96.6, name)
            label(x, 93.1, name, 9.7, align="center", bold=True)
        ax.plot([2.4, 97.7], [85.4]*2, color=RULE, lw=1.25)

        markers = [31.0 + n*2.12 for n in range(24)]
        positions = [(80.9, 72.8), (61.1, 52.8), (32.5, 24.3)]
        for (title, criterion, columns, arms), (header_y, row_y) in zip(load(), positions):
            label(2.4, header_y, title, 15.8, bold=True)
            label(2.4, header_y-3.5, criterion, 9.1, color=MUTED)
            start = 0
            for block, width in columns:
                midpoint = (markers[start] + markers[start + width-1]) / 2
                label(midpoint, header_y-2, block, 8.8, color=MUTED, align="center")
                ax.plot([markers[start]-.55, markers[start+width-1]+.55],
                        [header_y-4.4]*2, color=RULE, lw=1.2)
                start += width
            for row, (method, outcomes) in enumerate(arms):
                y = row_y - row*4.65
                label(2.4, y, method, 11.5)
                for x, status in zip(markers, outcomes):
                    mark(x, y, status)
                counts = Counter(outcomes)
                for x, status in zip(count_x, ("Pass", "Fail", "Unknown")):
                    label(x, y, str(counts[status]), 12.1, align="center",
                          bold=(status == "Pass"), color=TEAL if status == "Pass" else INK)
            ax.plot([2.4, 97.7], [y-3.95]*2, color=RULE, lw=0.85)

        label(2.4, 2.9, "Planning failures include a submission with no executable action. Unknown denotes inconclusive video evidence.", 9.8, color=MUTED)
        out = ROOT / "docs/media/paper-results.png"
        out.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(out, dpi=170, facecolor="white", metadata={
            "Title": "Task execution and visible events",
            "Description": "Case-level redraw from the ST-CWM paper. Each row contains 24 paired cases."})
        plt.close(fig)


if __name__ == "__main__":
    draw()
