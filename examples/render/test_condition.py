"""Regression checks for the H3 prefix, edge groups and the meaning of the denoise bit."""

import importlib.util
import unittest

import numpy as np

from st_cwm.render_condition import (
    compile_surface_clocks, condition_mundo_carry, cooling_frame, h3_frame_groups,
    visible_patch_support, warm_pixels,
)


class SurfaceClockTests(unittest.TestCase):
    def test_boundary_and_visibility(self):
        # Change state precisely on the first frame of a group. That entire
        # group must be released, even though its own four frames agree.
        groups = h3_frame_groups()
        boundary = groups[16][0]
        clocks = np.ones((2, 124), dtype=bool)
        clocks[0, boundary:] = False
        cells = np.ones((2, 124, 1, 2), dtype=bool)
        cells[1, groups[17][1], 0, 1] = False
        gate, phase = compile_surface_clocks(clocks, cells)
        self.assertFalse(gate[:10].any())
        self.assertFalse(gate[16].any())
        self.assertEqual(gate[17].tolist(), [[True, False]])
        self.assertEqual(phase[:, 17].tolist(), [False, True])

    def test_whole_footprint_and_color(self):
        footprint = np.ones((2, 4), dtype=bool)
        changed = np.zeros_like(footprint)
        changed[1, 1] = True
        self.assertEqual(visible_patch_support(footprint, footprint, changed, 2).tolist(),
                         [[False, True]])
        partial = footprint.copy()
        partial[0, 3] = False
        self.assertFalse(visible_patch_support(footprint, partial, changed, 2).any())
        rgb = np.array([[[86, 50, 50], [85, 15, 10], [20, 120, 130]]], dtype=np.uint8)
        self.assertEqual(warm_pixels(rgb), 1)
        self.assertEqual(cooling_frame([32, 32, 31], 568), 570)
        self.assertIsNone(cooling_frame([32, 31, 32, 31], 568))

    @unittest.skipUnless(importlib.util.find_spec("torch"), "optional PyTorch adapter")
    def test_donor_and_preexisting_condition(self):
        import torch
        video = torch.full((1, 2, 37, 2, 4), 3.0)
        denoise = torch.ones((1, 1, 37, 1, 1), dtype=torch.bool)
        denoise[:, :, :10] = False
        carry = {"input_video_latents": video, "video_denoise_mask": denoise, "audio": object()}
        gate = np.zeros((37, 1, 2), dtype=bool)
        gate[10, 0, 0] = gate[11, 0, 1] = True
        phase = np.zeros(37, dtype=bool)
        phase[11] = True
        hot = torch.full_like(video, 11)
        cold = torch.full_like(video, -11)
        out = condition_mundo_carry(carry, gate, phase, hot, cold)
        target = out["input_video_latents"]
        self.assertTrue((target[:, :, 10, :, :2] == -11).all().item())
        self.assertTrue((target[:, :, 11, :, 2:] == 11).all().item())
        self.assertTrue((target[:, :, :10] == video[:, :, :10]).all().item())
        self.assertTrue((target[:, :, 10, :, 2:] == 3).all().item())
        self.assertFalse(out["video_denoise_mask"][:, :, 10, :, :2].any().item())
        self.assertTrue(out["video_denoise_mask"][:, :, 10, :, 2:].all().item())
        self.assertIs(carry["audio"], out["audio"])
        self.assertTrue((video == 3).all().item())
        denoise[:, :, 10] = False
        with self.assertRaises(ValueError):
            condition_mundo_carry(carry, gate, phase, hot, cold)


if __name__ == "__main__":
    unittest.main()
