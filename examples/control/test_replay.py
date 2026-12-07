"""A fresh two-bay physical replay must agree with the archived controls."""
import importlib.util
from pathlib import Path
import unittest


HERE = Path(__file__).resolve().parent


@unittest.skipUnless(importlib.util.find_spec("pybullet") and importlib.util.find_spec("numpy"),
                     "optional PyBullet and NumPy replay")
class PhysicsReplayTests(unittest.TestCase):
    def test_early_and_late_controls(self):
        import numpy as np
        from examples.control.replay import replay
        from st_cwm.control import solve

        room = HERE / "room"
        for family in ("early", "late"):
            with self.subTest(family=family):
                result = solve(HERE / f"{family}.json", HERE / "scene.bddl", room)
                branch = result["branches"]["blue"]
                with np.load(room / branch["rehearsal"], allow_pickle=False) as saved:
                    xy, contacts, proxies = replay(room, saved["command"], (60,))
                    self.assertEqual(xy.shape, (1231, 2))
                    self.assertLess(np.max(np.linalg.norm(xy-saved["xy"], axis=1)), 1e-8)
                    np.testing.assert_array_equal(contacts, saved["hits"])
                    self.assertEqual(proxies[60].shape, (480, 640))
                    self.assertIn(238, proxies[60])  # visible robot instance
