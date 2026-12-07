# Editing a grounded navigation task

Run from the repository root with Python 3. The default reads calibrated measurements preserved with the source RGB. It solves the task on CPU using the standard library.

~~~sh
python -m st_cwm.control --rule examples/control/early.json
python -m st_cwm.control --rule examples/control/late.json
python -m st_cwm.control --rule examples/control/early.json --scene examples/control/swapped.bddl
~~~

The first two commands share the calibrated start image, BDDL declaration and eight candidate programs. The second station must first be reached either 58–70 or 75–84 samples after the trigger. The monitor also checks order, the first arrival window, stationary dwell, wall clearance, contact avoidance, the pre-trigger wait and return home. For each trigger the solver takes the first satisfying rehearsal in the recorded candidate order. If none qualifies, that branch is null and the process exits with status 1.

| Scene and rule | Blue branch | Amber branch |
|---|---|---|
| Original, early | L, 15, H, R, H (candidate 2) | R, 15, H, L, H (4) |
| Original, late | L, 28, H, R, H (3) | R, 28, H, L, H (5) |
| Swapped, early | R, 15, H, L, H (4) | L, 15, H, R, H (2) |

L and R are measured left/right bays, H is home, and the integer is a wait in control steps. The third command changes only the two BDDL `On` bindings. It exchanges the physical bays denoted by A and B.

## Inspecting the inputs

- `early.json` and `late.json` are the original registered requests `n120451_m0_early_v1` and `n120451_m0_late_v1`. The bounded TL expression is in `tl`, with named predicate definitions in `atoms`. Boolean connectives and bounded G (always), F (eventually) and U (until) use inclusive sample bounds. Samples outside the recording are unknown.
- `scene.bddl` and `swapped.bddl` are the two recorded declarations for this room. This reader supports its typed object declarations, two station regions and hall, and initial `On` relations.
- `room/input.png` is the synthetic camera view of the measured navigation fixture. `room/calibration.npz` holds the camera intrinsics and pose. The two files are checked against the image and camera hashes stored with the original motor calibration. To measure the two colored landmark centers directly from the image, add `--measure-image` (requires NumPy and Pillow). It uses the largest color component and intersects the calibrated camera ray with the known marker plane. The default reads those centers from `room/unbound_observations.json`.
- `room/neutral_rehearsals.json` stores eight physical rehearsals, with the same carrier pulse at frame 9 and no semantic station names in the observation channels. Intervals are inclusive on the 124-frame, 24 Hz display clock. The solver evaluates both trigger colors against these same observations. The idle branch holds the measured stationary prefix.
- Each output's `rehearsal` is relative to `room/`. Its NPZ stores the actually issued 123×2 velocity commands (`command`), 1,231 measured planar robot positions (`xy`), and contact flags (`hits`). The physics logging rate was 240 Hz. The printed SHA-256 covers the raw C-order command array. For example, `numpy.load("examples/control/room/rehearsal/program_2.npz", allow_pickle=False)["xy"]` reads the early blue trajectory.

This demonstration selects measured motor commands for two supplied formal rules in one layout. The paper's 24-task language comparison additionally ran model inference and evaluated frozen controls in an independent simulator across five signal histories per task. These steps are outside this example. The fitted rehearsals at frame 9 and the held-out histories used for the reported scores are distinct.

For an internal consistency check, run `python -m unittest discover -s examples/control -p 'test_*.py'`. Image remeasurement and binary motion checks additionally run when their optional libraries are installed.

## Re-running the physical control and exporting its 3D proxy

With NumPy and PyBullet installed, the selected 123 commands can be executed in a fresh, headless simulation. Each 24 Hz control is held for ten 240 Hz rigid-body steps. The replay rebuilds the calibrated rehearsal room from the measured marker centers, floor, divider and gates, then applies the recorded velocity commands to the collision-enabled 0.18 m radius robot. The simulator supplies positions and contact flags. The archive is used afterward to check every one of the 1,231 samples. The fixture uses the fitted rehearsal world and its frame-9 signal. The independent source room and other trigger times in the paper are separate runs.

~~~sh
python -m examples.control.replay --rule examples/control/late.json --event blue
python -m examples.control.replay --rule examples/control/early.json --event amber --proxy frame060.png --frame 60
python -m examples.control.replay --rule examples/control/late.json --event blue --proxy-frames proxy_late
~~~

Proxy export additionally uses Pillow. A headless PyBullet camera rasterizes the current 3D world at 640×480. The renderer maps visible body IDs to the original grayscale palette and outlines instance boundaries. The last command writes 124 geometry-only frames at 24 Hz; the lamp clock and photorealistic rendering are separate stages. Output paths must be new. The geometry replay has no dependency on Mundo.

One tested setup on Apple Silicon used Python 3.12 with the conda-forge packages `pybullet=3.25`, `numpy` and `pillow`. Across all eight archived command streams, all 9,848 contact observations matched, the largest planar position error was below 4 × 10⁻¹⁵ m, and the proxy at frame 60 matched the experiment's original 3D rasterizer pixel for pixel on this runtime. All 124 exported proxy frames of the late blue branch also matched the original rasterizer at their respective states. The CLI allows 10⁻⁸ m for cross-platform floating-point differences and reports the actual maximum.
