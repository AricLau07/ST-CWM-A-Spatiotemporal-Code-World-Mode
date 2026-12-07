"""Select archived kitchen controls from measured predicate traces."""

import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

from st_cwm.logic import monitor


EXAMPLE = Path("examples/manipulation")


def expand_intervals(intervals, frames):
    """Expand inclusive runs from a fully observed simulator trace."""
    signals = {}
    for atom, runs in intervals.items():
        values = [False] * frames
        last = -1
        for start, end in runs:
            if not last < start <= end < frames:
                raise ValueError(f"Overlapping, unordered or invalid interval for {atom}")
            values[start:end + 1] = [True] * (end - start + 1)
            last = end
        signals[atom] = values
    return signals


def load_signals(record):
    return {
        row["id"]: expand_intervals(row["true_intervals"], record["frames"])
        for row in record["candidates"]
    }


def matching_controls(formula, signals):
    """Keep all matches in the supplied rehearsal order; ties retain that order."""
    return [key for key, atoms in signals.items() if monitor(formula, atoms) == "satisfied"]


def write_controls(archive, candidate, output):
    """Export the exact recorded [663, 7] control array as a NumPy .npy file."""
    with ZipFile(archive) as stored:
        data = stored.read(candidate["id"] + ".npy")
    if hashlib.sha256(data).hexdigest() != candidate["npy_sha256"]:
        raise ValueError("Archived control file does not match its recorded hash")
    with output.open("xb") as destination:
        destination.write(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--example-dir", type=Path, default=EXAMPLE, help="directory with the recorded kitchen pool")
    parser.add_argument("--rule", help="rule name from rules.json; default: show all four edits")
    parser.add_argument("--export-actions", type=Path, help="save the selected array to a new .npy file (requires --rule)")
    args = parser.parse_args()
    folder = args.example_dir
    rules = json.loads((folder / "rules.json").read_text())
    if args.rule and args.rule not in rules:
        parser.error("Choose one of " + ", ".join(rules))
    if args.export_actions and not args.rule:
        parser.error("--export-actions requires --rule")

    pool = json.loads((folder / "rehearsals.json").read_text())
    records = {row["id"]: row for row in pool["candidates"]}
    fit = load_signals(pool)
    selected_rules = {args.rule: rules[args.rule]} if args.rule else rules
    matches = {rule: matching_controls(formula, fit) for rule, formula in selected_rules.items()}

    # Compare against exactly the common terminal clause across the original four rules.
    terminal = rules["stay_on_table"]["and"][-1]
    if not all(formula["and"][-1] == terminal for formula in rules.values()):
        parser.error("The endpoint-only comparison requires a shared final clause")
    terminal_ids = matching_controls(terminal, fit)

    # Load independent source replay observations only after fixing all decisions.
    replay = json.loads((folder / "source_replays.json").read_text())
    source = load_signals(replay)
    if source.keys() != fit.keys() or replay["frames"] != pool["frames"]:
        raise ValueError("Rehearsal and source archives describe different trials")
    source_rows = {row["id"]: row["true_intervals"] for row in replay["candidates"]}

    print(f"{len(fit)} distinct recorded controls; {pool['frames']} states at {pool['fps']} Hz")
    for rule, ids in matches.items():
        if not ids:
            print(f"{rule}: no satisfying rehearsal")
            continue
        key = ids[0]
        row = records[key]
        grades = {r: monitor(f, source[key]) for r, f in rules.items()}
        print(f"{rule}: {key}; all matching rehearsals: {', '.join(ids)}")
        print("  skills:", " -> ".join(op.split()[0][1:] for op, _ in row["program"]))
        print("  source stove-on runs:", source_rows[key]["stove_on"],
              "burner-contact runs:", source_rows[key]["on_burner"])
        print("  source replay under each rule:", ", ".join(f"{r}={g}" for r, g in grades.items()))
        if args.export_actions:
            write_controls(folder / "controls.npz", row, args.export_actions)
            print(f"  exported {args.export_actions} (raw-action SHA-256 {row['actions_sha256']})")

    if terminal_ids:
        key = terminal_ids[0]
        n = sum(monitor(formula, source[key]) == "satisfied" for formula in rules.values())
        print(f"Endpoint alone accepts {len(terminal_ids)}/{len(fit)} rehearsals: {', '.join(terminal_ids)}")
        print(f"The first endpoint match in the archived plain ordering is {key}; it satisfies {n}/{len(rules)} full rules.")
    else:
        print("No rehearsal satisfies the terminal clause.")


if __name__ == "__main__":
    main()
