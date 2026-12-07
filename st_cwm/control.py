"""Select a measured robot program that satisfies a grounded finite-trace rule."""

import argparse
from collections import deque
import hashlib
import json
from pathlib import Path
import re

from st_cwm.logic import monitor


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_scene(path):
    """Read the two-bay fixture's BDDL station declarations and On bindings."""
    text = re.sub(r";[^\n]*", "", path.read_text(encoding="utf-8")).lower()
    stack = [[]]
    for token in re.findall(r"\(|\)|[^\s()]+", text):
        if token == "(":
            stack.append([])
        elif token == ")":
            if len(stack) == 1:
                raise ValueError("Unexpected closing parenthesis in scene")
            form = stack.pop()
            stack[-1].append(form)
        else:
            stack[-1].append(token)
    if (len(stack) != 1 or len(stack[0]) != 1 or not isinstance(stack[0][0], list)
            or stack[0][0][:1] != ["define"]):
        raise ValueError("Expected one BDDL define form")

    declarations = stack[0][0][1:]
    if any(not isinstance(form, list) or not form for form in declarations):
        raise ValueError("Malformed BDDL declaration")
    fields = {form[0]: form[1:] for form in declarations}
    supported = {"problem", ":domain", ":fixtures", ":objects", ":regions", ":init"}
    if len(fields) != len(declarations) or set(fields) != supported:
        raise ValueError("Unsupported or duplicate BDDL declaration in the two-bay fixture")
    if fields.get(":domain") != ["robosuite"] or fields.get(":fixtures") != ["floor_1", "-", "floor"]:
        raise ValueError("Only the two-bay floor fixture is supported")
    types = fields[":objects"]
    if len(types) != 9 or len(set(types[::3])) != 3 or any(dash != "-" for dash in types[1::3]):
        raise ValueError("Expected individually typed scene objects")
    objects = dict(zip(types[::3], types[2::3]))
    regions = {form[0] for form in fields[":regions"] if form[1:] == [[":target", "floor_1"]]}
    if regions != {"a", "b", "hall"} or len(fields[":regions"]) != 3:
        raise ValueError("Expected two named stations and a hall on floor_1")

    bound = {}
    for predicate, obj, location in fields[":init"]:
        if predicate != "on" or not location.startswith("floor_1_"):
            raise ValueError("Expected (On object floor_1_region)")
        region = location[len("floor_1_"):]
        if region not in regions or region in bound:
            raise ValueError(f"Unknown or duplicate region: {region}")
        bound[region] = objects[obj]
    if (bound.get("hall") != "blue_robot"
            or {bound.get("a"), bound.get("b")} != {"yellow_landmark", "magenta_landmark"}):
        raise ValueError("Expected one robot at home and two distinct colored stations")
    return {station.upper(): bound[station] for station in ("a", "b")}


def measure_landmarks(room):
    """Measure the two colored landmarks in the calibrated, fixed-camera fixture."""
    import numpy as np
    from PIL import Image

    with Image.open(room / "input.png") as image:
        rgb = np.array(image.convert("RGB"), dtype=int)
    with np.load(room / "calibration.npz", allow_pickle=False) as camera:
        intrinsics, pose = camera["K"][0], camera["c2w"][0]
    r, g, b = np.moveaxis(rgb, 2, 0)
    masks = {
        "magenta_landmark": (r > 90) & (r > 2 * g) & (b > 2 * g),
        "yellow_landmark": (r > 90) & (g > 70) & (g > 3 * b) & (r > 3 * b),
    }
    objects = []
    for category, mask in masks.items():
        # Retain the largest 8-connected component, as in the acquisition pipeline.
        remaining = set(zip(*np.nonzero(mask)))
        largest = []
        while remaining:
            frontier = deque([remaining.pop()])
            component = []
            while frontier:
                y, x = frontier.popleft()
                component.append((x, y))
                for neighbour in ((y + dy, x + dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1)):
                    if neighbour in remaining:
                        remaining.remove(neighbour)
                        frontier.append(neighbour)
            if len(component) > len(largest):
                largest = component
        if not largest:
            raise ValueError(f"Missing visual marker: {category}")
        u, v = np.mean(largest, axis=0)
        ray = pose[:3, :3] @ np.linalg.solve(intrinsics, [u, v, 1])
        # Both landmark centers lie on the known 0.014 m horizontal plane.
        center = pose[:3, 3] + ray * ((0.014 - pose[2, 3]) / ray[2])
        objects.append({"category": category, "center_m": center[:2].tolist()})
    return {"objects": objects}


def bind_sides(scene, observations):
    """Resolve A/B against measured landmark x-coordinates in the calibrated image."""
    positions = {obj["category"]: obj["center_m"][0] for obj in observations["objects"]}
    categories = sorted(scene.values(), key=positions.__getitem__)
    if positions[categories[0]] == positions[categories[1]]:
        raise ValueError("Landmarks cannot be ordered by their x-coordinate")
    side = dict(zip(categories, ("L", "R")))
    return {station: side[category] for station, category in scene.items()}


def expand(spans, frames):
    bits = [False] * frames
    for start, end in spans:
        if not 0 <= start <= end < frames:
            raise ValueError(f"Interval outside the recorded rehearsal: {(start, end)}")
        bits[start:end + 1] = [True] * (end - start + 1)
    return bits


def observed_signals(row, sides, event, onset, frames):
    observed = {k: expand(v, frames) for k, v in row["neutral_intervals"].items()}
    if event is None:
        # The no-signal policy remains stationary at its measured pre-trigger pose.
        if onset < 1 or any(len(set(bits[:onset])) != 1 for bits in observed.values()):
            raise ValueError("No stationary pre-trigger prefix to construct idle branch")
        observed = {k: [bits[0]] * frames for k, bits in observed.items()}
    signals = {k: observed[k] for k in ("home", "wall", "clean")}
    for name, side in sides.items():
        signals["in" + name] = observed["inside_" + side]
        signals["stop" + name] = observed["stopped_" + side]
    for color in ("blue", "amber"):
        signals[color] = [i == onset and event == color for i in range(frames)]
    signals["seen"] = [event is not None and i >= onset for i in range(frames)]
    return signals


def solve(rule_path, scene_path, room, measure_image=False):
    spec = read_json(rule_path)
    pool = read_json(room / "neutral_rehearsals.json")
    calibration = read_json(room / "motor_calibration.json")
    for name, key in (("input.png", "image_sha256"), ("calibration.npz", "camera_sha256")):
        if hashlib.sha256((room / name).read_bytes()).hexdigest() != calibration[key]:
            raise ValueError(f"Recorded calibration does not match {name}")
    measurements = measure_landmarks(room) if measure_image else read_json(room / "unbound_observations.json")
    sides = bind_sides(read_scene(scene_path), measurements)
    frames, onset = spec["frames"], pool["pulse_frame"]
    if frames != 124 or spec["fps"] != 24 or not 0 < onset < frames:
        raise ValueError("The recorded fixture uses 124 samples at 24 Hz")
    rows = pool["rows"]
    if not rows:
        raise ValueError("At least one neutral rehearsal is needed to recover the idle state")

    def check(row, color):
        signals = observed_signals(row, sides, color, onset, frames)
        return monitor(spec["tl"], signals)

    selected = {}
    for color in ("blue", "amber"):
        selected[color] = None
        for index, row in enumerate(rows):
            if check(row, color) == "satisfied":
                selected[color] = {"program": row["program"], "candidate_index": index,
                                   "rehearsal": f"rehearsal/program_{index}.npz",
                                   "command_sha256": row["command_sha256"]}
                break
    idle = check(rows[0], None)
    return {"station_sides": sides, "no_signal": idle, "branches": selected,
            "solved": idle == "satisfied" and all(selected.values())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rule", type=Path, required=True, help="bounded TL task JSON")
    parser.add_argument("--scene", type=Path, default=Path("examples/control/scene.bddl"))
    parser.add_argument("--room", type=Path, default=Path("examples/control/room"))
    parser.add_argument("--measure-image", action="store_true",
                        help="recompute landmark coordinates from RGB and camera (needs numpy and Pillow)")
    args = parser.parse_args()
    result = solve(args.rule, args.scene, args.room, args.measure_image)
    print(json.dumps(result, indent=2))
    return 0 if result["solved"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
