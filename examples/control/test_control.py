"""Trace semantics and rule edits on one of the registered navigation fixtures."""
import hashlib
import importlib.util
from pathlib import Path
import unittest

from st_cwm.control import measure_landmarks, read_json, solve
from st_cwm.logic import monitor


HERE = Path(__file__).resolve().parent
ROOM = HERE / "room"


class ControlTests(unittest.TestCase):
    def test_rule_and_scene_edits(self):
        for when, scene, expected in [
            ("early", "scene", (2, 4)), ("late", "scene", (3, 5)),
            ("early", "swapped", (4, 2)), ("late", "swapped", (5, 3)),
        ]:
            result = solve(HERE / f"{when}.json", HERE / f"{scene}.bddl", ROOM)
            self.assertTrue(result["solved"])
            self.assertEqual(result["no_signal"], "satisfied")
            self.assertEqual(tuple(result["branches"][color]["candidate_index"]
                                   for color in ("blue", "amber")), expected)

    def test_bounds_and_unknowns(self):
        signals = {"a": [True, True, False], "b": [False, None, True]}
        self.assertEqual(monitor({"U": [2, 2, "a", "b"]}, signals), "satisfied")
        self.assertEqual(monitor({"F": [0, 1, "b"]}, signals), "unknown")
        self.assertEqual(monitor({"G": [2, 3, "a"]}, signals), "violated")
        self.assertEqual(monitor({"U": [4, 7, "a", "b"]}, signals), "violated")
        self.assertEqual(monitor({"U": [4, 7, True, "b"]}, signals), "unknown")

    def test_unobserved_windows_and_boolean_identities(self):
        signals = {"x": [True, True]}
        self.assertEqual(monitor({"and": []}, signals), "satisfied")
        self.assertEqual(monitor({"or": []}, signals), "violated")
        self.assertEqual(monitor({"U": [10**12, 10**12 + 1, "x", True]}, signals), "unknown")
        self.assertEqual(monitor({"G": [0, 10**12, "x"]}, signals, at=1), "unknown")
        self.assertEqual(monitor({"F": [0, 10**12, "x"]}, signals), "satisfied")

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "NumPy checks binary trajectories")
    def test_rehearsal_commands(self):
        import numpy as np
        for i, row in enumerate(read_json(ROOM / "neutral_rehearsals.json")["rows"]):
            with np.load(ROOM / f"rehearsal/program_{i}.npz", allow_pickle=False) as data:
                self.assertEqual(hashlib.sha256(data["command"].tobytes()).hexdigest(),
                                 row["command_sha256"])
                self.assertEqual(data["xy"].shape, (1231, 2))

    @unittest.skipUnless(importlib.util.find_spec("numpy") and importlib.util.find_spec("PIL"),
                         "NumPy and Pillow measure camera landmarks")
    def test_camera_measurements(self):
        measured = measure_landmarks(ROOM)
        archived = {o["category"]: o["center_m"]
                    for o in read_json(ROOM / "unbound_observations.json")["objects"]}
        for marker in measured["objects"]:
            for value, expected in zip(marker["center_m"], archived[marker["category"]]):
                self.assertAlmostEqual(value, expected, places=8)
