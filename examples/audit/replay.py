"""Score recorded simulation, proxy and H3 measurements with the same rule."""

import csv
from collections import defaultdict
from pathlib import Path

from st_cwm.logic import monitor

START, END = 568, 663
WINDOWS = {"early": (607, 622), "late": (631, 646)}
TRACES = Path(__file__).with_name("cooling_traces.csv")


def cooling_rule(low, high):
    """From START, stay hot until exactly one fall in [low, high], then stay cold."""
    if not START < low <= high <= END:
        raise ValueError("Cooling window must lie after the first observed frame")
    choices = []
    for cutoff in range(low, high + 1):
        hot = {"G": [0, cutoff - START - 1, "heat"]}
        cold = {"G": [cutoff - START, END - START, {"not": "heat"}]}
        choices.append({"and": [hot, cold]})
    return {"or": choices}


def read_traces():
    traces = defaultdict(list)
    with TRACES.open() as stream:
        for row in csv.DictReader(stream):
            samples = traces[row["motion"], row["stage"]]
            if int(row["frame"]) != START + len(samples):
                raise ValueError("Missing or out-of-order frame")
            if row["simulator_heat"]:
                heat = bool(int(row["simulator_heat"]))
            else:
                hot = int(row["warm_pixels"]) >= 32
                # Visible warmth is evidence even under partial occlusion.
                heat = hot if hot or row["fully_exposed"] == "1" else None
            samples.append(heat)
    for key, samples in traces.items():
        if len(samples) != END - START + 1:
            raise ValueError(f"Incomplete measurement interval for {key}")
    return traces


def persistent_fall(heat):
    if None in heat or not heat[0] or heat[-1]:
        return None
    changes = [START + i for i in range(1, len(heat)) if heat[i] != heat[i - 1]]
    return changes[0] if len(changes) == 1 else None


def main():
    print("Motion  Evidence        Fall frame  Early window  Late window")
    for (motion, stage), heat in read_traces().items():
        verdicts = [monitor(cooling_rule(*window), {"heat": heat}) for window in WINDOWS.values()]
        fall = persistent_fall(heat)
        print(f"{motion:<7} {stage:<15} {str(fall):<11} {verdicts[0]:<13} {verdicts[1]}")


if __name__ == "__main__":
    main()
