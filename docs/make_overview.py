"""Redraw the README overview from the public experiment records.

Usage: python docs/make_overview.py (optional dependency: matplotlib).
Method for figure review: Kassis et al., Scientific Agent Skills (2026),
https://doi.org/10.48550/arXiv.2609.00065 . No model inference is involved.
"""

import csv
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from st_cwm.control import solve


INK = "#172A37"
MUTED = "#495E69"
GRID = "#DFE6E8"
TEAL = "#00766C"
PURPLE = "#734D90"
PALE = "#E5DBEC"


def read_navigation():
    folder = ROOT / "examples/control"
    room = folder / "room"
    rehearsals = json.loads((room / "neutral_rehearsals.json").read_text())
    pulse = rehearsals["pulse_frame"]
    conditions = []
    for tag in ("early", "late"):
        task = folder / f"{tag}.json"
        decision = solve(task, folder / "scene.bddl", room, False)
        branch = decision["branches"]["blue"]
        row = rehearsals["rows"][branch["candidate_index"]]["neutral_intervals"]
        wait_start, wait_end = row["stopped_" + decision["station_sides"]["A"]][0]
        enter = row["inside_" + decision["station_sides"]["B"]][0][0]
        clauses = json.loads(task.read_text())["tl"]["and"]
        blue_rules, = [guard["G"][2]["or"][1]["and"] for guard in clauses
                       if isinstance(guard["G"][2], dict)
                       and guard["G"][2]["or"][0] == {"not": "blue"}]
        target, = [term["U"][:2] for term in blue_rules
                   if "U" in term and term["U"][2:] == [{"not": "inB"}, "inB"]]
        assert target[0] <= enter - pulse <= target[1]
        conditions.append((tag, wait_start - pulse, wait_end - pulse, target, enter - pulse))
    return conditions


def read_cooling():
    rows = {"matched_h3": [], "swapped_h3": []}
    with (ROOT / "examples/audit/cooling_traces.csv").open() as stream:
        for row in csv.DictReader(stream):
            if row["motion"] == "early" and row["stage"] in rows:
                count = int(row["warm_pixels"])
                if row["fully_exposed"] != "1" and count < 32:
                    raise ValueError("Cooling during occlusion would be uncertain")
                rows[row["stage"]].append((int(row["frame"]), count))
    return rows


def title(fig, x, label, headline, detail):
    fig.text(x, .91, label, fontsize=10.7, color=TEAL, weight="bold")
    fig.text(x, .807, headline, fontsize=19.1, weight="bold", color=INK)
    fig.text(x, .723, detail, fontsize=11.8, color=MUTED)


def style_axis(ax):
    ax.tick_params(axis="both", colors=MUTED, labelsize=10, length=0, pad=5)
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.spines["bottom"].set_visible(True)
    ax.spines["bottom"].set_color("#A9B8BE")
    ax.tick_params(axis="x", length=3, color="#A9B8BE")


def draw_navigation(ax, conditions):
    for y, (_, start, end, target, arrival) in zip((1, 0), conditions):
        ax.hlines(y, 0, 92, color=GRID, lw=1.2, zorder=0)
        ax.add_patch(Rectangle((target[0] - 0.5, y - .16),
                               target[1] - target[0] + 1, .32, fc=PALE, ec=PURPLE, lw=.9))
        ax.add_patch(Rectangle((start - .5, y - .11), end - start + 1, .22,
                               ec="none", fc=TEAL))
        ax.text((start + end) / 2, y + .21, f"{end - start + 1} frames",
                ha="center", va="bottom", weight="medium", color=TEAL, fontsize=10.5)
        ax.plot(arrival, y, marker="D", color=PURPLE, ms=6)
        ax.annotate(str(arrival), (arrival, y + .19), xytext=(0, 2),
                    textcoords="offset points", ha="center", va="bottom",
                    color=PURPLE, fontsize=11, weight="bold")
    ax.set(yticks=[1, 0], yticklabels=["Early rule", "Late rule"], xticks=[0, 20, 40, 60, 80],
           xlim=(-1, 92), ylim=(-.48, 1.49))
    ax.set_xlabel("Frames after blue trigger", fontsize=11, color=INK, labelpad=7)
    handles = [Line2D([], [], color=TEAL, lw=5, label="Stopped at A"),
               Rectangle((0, 0), 1, 1, ec=PURPLE, fc=PALE, label="B entry window"),
               Line2D([], [], color=PURPLE, marker="D", lw=0, ms=5, label="Entry")]
    ax.legend(handles=handles, ncol=3, loc="lower center", bbox_to_anchor=(.46, -.655),
              frameon=False, fontsize=9.7, handlelength=1.25, handletextpad=.45, columnspacing=1.05)


def draw_cooling(ax, rows):
    styles = [("matched_h3", TEAL, "-", "o", "Matched clock"),
              ("swapped_h3", PURPLE, "--", "D", "Swapped clock")]
    for stage, color, line, marker, name in styles:
        frames, counts = zip(*rows[stage])
        hot = [count >= 32 for count in counts]
        changes = [i for i in range(1, len(hot)) if hot[i - 1] != hot[i]]
        assert hot[0] and not hot[-1] and len(changes) == 1
        cutoff = changes[0]
        ax.plot(frames, counts, line, lw=2.0, color=color, label=name)
        ax.plot(frames[cutoff], counts[cutoff], marker=marker, color=color, ms=6.5, zorder=4)
        ax.annotate(str(frames[cutoff]), xy=(frames[cutoff], counts[cutoff]),
                    xytext=(5, 12), textcoords="offset points", ha="left", color=color,
                    weight="bold", fontsize=11)
    ax.axhline(32, color=MUTED, lw=.8, ls=":", alpha=.8, zorder=0)
    ax.set(xlim=(568, 663), ylim=(-72, 990), xticks=[570, 600, 630, 660],
           yticks=[0, 400, 800])
    ax.yaxis.grid(True, color=GRID, linewidth=.8)
    ax.set_axisbelow(True)
    ax.set_xlabel("Video frame", color=INK, fontsize=11, labelpad=7)
    ax.legend(ncol=2, loc="lower center", bbox_to_anchor=(.5, -.655),
              frameon=False, fontsize=9.7, handlelength=2, columnspacing=1.45)


def main():
    with plt.rc_context({"font.family": "DejaVu Sans", "font.size": 11,
                         "figure.facecolor": "white", "axes.facecolor": "white",
                         "legend.labelcolor": MUTED}):
        fig = plt.figure(figsize=(11.15, 3.75))
        title(fig, .039, "CONTROL  /  NAVIGATION", "Edit the arrival window",
              "One room and trigger, two timing rules.")
        title(fig, .552, "RENDERING  /  MANIPULATION", "Swap the cooling clock",
              "Fixed robot motion, paired H3 videos (seed 73).")
        fig.add_artist(Line2D([.516, .516], [.08, .92], transform=fig.transFigure,
                              color=GRID, lw=1))
        left = fig.add_axes([.112, .257, .365, .352])
        right = fig.add_axes([.604, .257, .351, .352])
        for ax in (left, right):
            style_axis(ax)
        draw_navigation(left, read_navigation())
        draw_cooling(right, read_cooling())
        fig.text(.602, .632, "Warm pixels on the visible coil · threshold 32", fontsize=10, color=MUTED)
        fig.savefig(Path(__file__).with_name("overview.png"), dpi=175,
                    metadata={"Title": "ST-CWM: two paired interventions",
                              "Description": "Recorded intervals in one blue-trigger rehearsal and RGB coil readings for early motion, seed 73."})
        plt.close(fig)


if __name__ == "__main__":
    main()
