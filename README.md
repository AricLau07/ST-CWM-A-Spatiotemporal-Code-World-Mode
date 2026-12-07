# ST-CWM · From Editable Task Rules to Robot Videos

**A Spatiotemporal Code World Model (ST-CWM)** uses one task specification to select robot actions, condition a video renderer on events measured during execution, and check what the resulting video actually shows.

A robot can reach the correct destination even if it arrives too early. A kitchen video can show the right hand motion while the burner cools at the wrong time. This repository lets you change those requirements and inspect the selected controls, the rendering condition and the visual evidence separately.

![Moving the arrival window extends the stop from 15 to 28 frames and shifts entry into B from frame 68 to 81 after the cue. With kitchen motion fixed, exchanging the clock shifts visible cooling from frame 615 to 639.](docs/overview.png)

## Run the examples

Use Python 3.10 or later. From the repository root, the following commands run offline with the Python standard library.

```bash
python -m st_cwm.control --rule examples/control/early.json
python -m st_cwm.control --rule examples/control/late.json
python -m st_cwm.manipulation
python -m examples.audit.replay
python -m results.summarize
```

To rebuild the H3 condition mask and remeasure the navigation landmarks from the image, install the optional example dependencies in your Python environment.

```bash
python -m pip install -e ".[demo]"
python -m examples.render.replay
python -m st_cwm.control --rule examples/control/early.json --measure-image
```

For a new physics rollout, install the optional PyBullet dependencies and run the selected navigation policy's blue branch. This rebuilds the fitted 3D room, checks all 1,231 position and contact samples against the archived rehearsal, and writes 124 geometry-proxy frames.

```bash
python -m pip install -e ".[physics]"
python -m examples.control.replay --rule examples/control/late.json --event blue --proxy-frames proxy_late
```

## What you can edit

| Experiment | Edit | Observable consequence |
|---|---|---|
| [Signal navigation](examples/control/README.md) | Keep the starting image and station bindings, move the second arrival window from frames 58–70 to 75–84 after a cue. Alternatively swap the stations in the BDDL declaration. | The blue-cue policy selects 15 or 28 wait steps. Swapping the bindings redirects the first visit from the left bay to the right one. Eight original velocity programs and their 240 Hz motion traces are included. |
| [Kitchen manipulation](examples/manipulation/README.md) | Keep the initial scene and final goal, require the pot to stay off the burner, visit before ignition, visit after ignition, or make two visits separated by a table return. | Four different controls satisfy their own rule on independent replay. Each violates the other three rules. This development fixture has one initial pose. You can export the selected 663 × 7 action sequence. |
| [Event-conditioned rendering](examples/render/README.md) | Hold the robot motion fixed and exchange the measured early and late burner clocks. | Across the pair, 30 of 124 conditioned space-time cells change hot/cold assignment. In the recorded seed-73 H3 videos, cooling moves from frame 615 to 639 for the early motion and from 639 to 618 for the late motion. |
| [Three-stage verification](examples/audit/README.md) | Apply either cooling window to the same simulator, material-proxy and H3 measurements. | Both original simulated motions pass their own window. After the clock swap, each generated film violates the window of its motion and satisfies the other one. Unknown observations are retained by the monitor. |

The kitchen example searches a recorded library of physical rehearsals. The CPU rendering example rebuilds the intervention and evaluates existing film measurements. Sampling a new photorealistic film requires a configured renderer and the corresponding scene, camera, proxy and continuation state. The formal input supports a documented finite-trace subset with inclusive windows at 24 Hz. The complete manuscript also studies held-out physics, additional homes, language-model decisions and new noise seeds.

## Where Mundo fits

The ST-CWM code in this repository binds scene entities, solves bounded temporal tasks, compiles measured event clocks into local conditions, and audits the output. **Mundo** supplies the upstream scene/proxy-to-video pipeline and the **frozen MiniMax H3 renderer with Mundo LoRA** used in the experiments. ST-CWM passes its condition to that sampler through the existing video-latent and denoise-mask interface. Each foreground event must be visible in the calibrated view for the relevant local condition. The rendering example includes the exact adapter call and pins the upstream revisions. [Mundo setup and credits](docs/mundo.md) · [Condition adapter](st_cwm/render_condition.py)

## Paper results

These are paired outcomes from the archived experiments. The five studies have different units and denominators. The included CSVs allow recomputation of each row. [Case data and metric definitions](results/README.md)

| Experiment and metric | Outcomes |
|---|---|
| Signal navigation, tasks passing **all five** cue histories | Direct natural-language action selection **13/24**, rule parsing + search **23/24**. Early windows **12/12** for both, late windows **1/12** and **11/12**. |
| Rendered lamp and route both correct | Ordinary H3 **10/24**, lamp clamp **19/24**, correct post-render overlay **21/24**, wrong-color overlay **0/24**. |
| Visible cooling inside the requested window | Ordinary text **23/24**, detailed text **19/24**, same detailed text + coil clamp **24/24**, correct overlay **24/24**. For a one-second task edit, the clamp shifted the visible event by **22–26 frames** across 12 paired seeds (target 24). |
| Furnished homes, both ordered landmarks recognizable | **11/24** films over six routes in three homes. Across individual stops, **35/48** were recognizable. |
| Kitchen manipulation, successful held-out physical replay | Single stove visit **19/24**, double visit **5/24**. The corresponding fitted-scene counts were **21/24** and **23/24**. |
| Persistent stove glow in the 88-film pot cohort | Heat-state text and heat-state + activity text each passed **27/44**. The table-return-and-glow conjunction passed **26/40** position-calibrated pairs in each arm. The full mechanical task was **unknown in all 88 films**. |

The overview is drawn from the released navigation and coil traces. To regenerate it with Matplotlib installed, run `python docs/make_overview.py`. [Plot source](docs/make_overview.py)

## Citation and license

Zezhi Liu, Hongjin Chen, Jingwen Sun, Shaojie Ren, Peiyan Tu, Chen Gao, Xin Jin and Zhibo Chen. *From Editable Task Rules to Robot Videos: A Spatiotemporal Code World Model.* [Citation metadata](CITATION.cff)

This project releases the authors' ST-CWM code under the [MIT License](LICENSE). The recordings represented by numeric measurements, candidate controls and the procedural navigation fixture are described in the example directories. External software, model weights and simulation assets have their own terms. [Upstream sources and licenses](docs/mundo.md)
