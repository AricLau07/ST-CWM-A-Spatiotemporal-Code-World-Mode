"""Recreate the registered kitchen mask; score RGB clock traces from matched and swapped H3 films."""

import argparse
import json
from pathlib import Path

import numpy as np

from st_cwm.render_condition import compile_surface_clocks, cooling_frame


FIXTURE = Path(__file__).with_name("kitchen_clock_pair.json")


def replay(fixture, output=None):
    data = json.loads(Path(fixture).read_text(encoding="utf-8"))
    start = data["chunk_start"]
    ticks = np.arange(start, start + 124)
    rows, cols = data["layout"]
    names = ("early", "late")
    clocks, cells = [], []
    for name in names:
        branch = data["branches"][name]
        clocks.append(ticks < branch["fitted_cooling_frame"])
        patches = np.zeros((124, rows * cols), dtype=bool)
        next_frame = start
        for lo, hi, indices in branch["visible_cell_runs"]:
            if lo != next_frame or hi < lo or hi >= start + 124:
                raise ValueError("Cell runs must cover consecutive, complete chunk frames")
            if any(index < 0 or index >= rows * cols for index in indices):
                raise ValueError("Visibility trace contains an out-of-grid patch")
            patches[lo-start:hi-start+1, indices] = True
            next_frame = hi + 1
        if next_frame != start + 124:
            raise ValueError("Incomplete visibility trace")
        cells.append(patches.reshape(124, rows, cols))

    gate, phase = compile_surface_clocks(clocks, cells)
    changed = gate & (phase[0] != phase[1])[:, None, None]
    print(f"Fixed space-time patches: {gate.sum()}  |  swapped assignments: {changed.sum()}")
    if output is not None:
        np.savez_compressed(output, spatial=gate, early=phase[0], late=phase[1])
    print("Motion  Fitted edge  Matched H3  Swapped H3  Swapped in own / other window")
    readings = {}
    for name, other in zip(names, reversed(names)):
        branch = data["branches"][name]
        edges = {}
        for mode, record in branch["readout"].items():
            counts = record["warm_pixels"]
            if len(counts) != start + 124 - data["observer_start"]:
                raise ValueError("Incomplete movie suffix")
            edges[mode] = cooling_frame(counts, data["observer_start"])
        def score(window):
            lo, hi = window
            return "pass" if edges["swapped"] is not None and lo <= edges["swapped"] <= hi else "fail"
        readings[name] = edges
        print(f"{name:6}  {branch['fitted_cooling_frame']:11}  {str(edges['matched']):>10}  "
              f"{str(edges['swapped']):>10}  {score(branch['window'])} / "
              f"{score(data['branches'][other]['window'])}")
    return gate, phase, readings


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, default=FIXTURE)
    parser.add_argument("--save-gate", type=Path, help="Optional .npz destination for the mask and clocks")
    args = parser.parse_args()
    replay(args.fixture, args.save_gate)
