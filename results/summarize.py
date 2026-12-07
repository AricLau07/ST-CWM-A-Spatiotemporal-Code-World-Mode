"""Recompute paper-level counts from case-level data shipped in this checkout."""

import csv
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

DATA = Path(__file__).resolve().parent


def read_cases(name, keys):
    with (DATA / (name + ".csv")).open() as stream:
        rows = list(csv.DictReader(stream))
    if len({tuple(row[k] for k in keys) for row in rows}) != len(rows):
        raise ValueError(f"Duplicate registered unit in {name}")
    return rows


def grouped(rows, *keys):
    groups = defaultdict(list)
    for row in rows:
        groups[tuple(row[k] for k in keys)].append(row)
    return groups


def main():
    plans = read_cases("planning_cases", ["task", "method"])
    print("Signal navigation | all five histories passed | early | late")
    for (method,), rows in grouped(plans, "method").items():
        rates = []
        for family in ("all", "early", "late"):
            group = [r for r in rows if family == "all" or r["family"] == family]
            rates.append(f"{sum(int(r['task_pass']) for r in group)}/{len(group)}")
        print(method, *rates, sep=" | ")

    films = read_cases("render_cases", ["domain", "rule", "seed", "method"])
    print("\nRendered witness | method | satisfied / violated / unknown")
    for (domain, method), rows in sorted(grouped(films, "domain", "method").items()):
        counts = Counter(r["verdict"] for r in rows)
        print(domain, method, "/".join(str(counts[v]) for v in ("satisfied", "violated", "unknown")), sep=" | ")

    timing = read_cases("timing_shifts", ["seed", "method"])
    print("\nCooling-clock edit | mean absolute error from target delay (frames)")
    for (method,), rows in sorted(grouped(timing, "method").items()):
        errors = [abs(int(r["late_cooling_frame"]) - int(r["early_cooling_frame"])
                      - int(r["target_shift_frames"])) for r in rows]
        print(f"{method} | {mean(errors):.2f}")

    homes = read_cases("home_stops", ["seed", "house", "order"])
    stops = [r[k] for r in homes for k in ("first_stop", "second_stop")]
    both = sum(r["first_stop"] == r["second_stop"] == "confirmed" for r in homes)
    print(f"\nHomes | both ordered stops recognized {both}/{len(homes)} | recognizable stops {stops.count('confirmed')}/{len(stops)}")

    kitchen = read_cases("kitchen_cohort", ["tag", "rule"])
    print("\nKitchen | rule | fitted passes | held-out passes")
    for (rule,), rows in grouped(kitchen, "rule").items():
        rates = [f"{sum(r[k] == 'True' for r in rows)}/{len(rows)}" for k in ("fitted_pass", "independent_pass")]
        print("replay", rule, *rates, sep=" | ")
    scored = [r for r in kitchen if r["stage"] == "scored"]
    print(f"Paired films scored: {len(scored)}/{len(kitchen)} registered pose/rule combinations")
    for mode in ("ordinary", "activity"):
        for metric in ("heat", "terminal", "strict"):
            values = [r[mode + "_" + metric] for r in scored if r[mode + "_" + metric]]
            print(f"{mode} {metric} | {values.count('satisfied')}/{len(values)} satisfied | {values.count('unknown')} unknown")


if __name__ == "__main__":
    main()
