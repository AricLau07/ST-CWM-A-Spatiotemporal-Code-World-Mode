# ST-CWM · From Editable Task Rules to Robot Videos

PAPER in ARXIV: https://arxiv.org/abs/2612.10326 
PROJECT WEBSITE：https://ariclau07.github.io/ST-CWM/

**ST-CWM** turns an initial image and an editable robot task into a video. A BDDL scene declaration binds names to objects and regions. A bounded temporal-logic rule says where the robot must go, in what order and when. ST-CWM selects actions in simulation, measures events during execution, and uses those measurements to condition Mundo's H3 renderer. The same rule is then checked against the trajectory, the proxy and the final video.

[Watch the generated videos](#watch-the-generated-videos) · [Paper results](#paper-results) · [Run the examples](#run-the-examples) · [Mundo integration](docs/mundo.md)

## Watch the generated videos

### Same living room, opposite visit order

Both runs start in the same living room. In one, the robot must stop at the fridge for two seconds, then at the bed, then return home. Exchanging *fridge* and *bed* in the rule changes which room it visits first. The stills below come from the **final H3 videos**. Each row is one continuous run.

![Two H3 navigation films in the same furnished home. The top row visits the bed and then the fridge. The bottom row visits the fridge and then the bed.](docs/media/home-h3.jpg)

**Play the full H3 films** · [Fridge first · 31 s](docs/media/h3/home-fridge-first.mp4) · [Bed first · 30 s](docs/media/h3/home-bed-first.mp4) · [Compare both geometry proxies](docs/media/home-navigation.mp4)

The example is ProcTHOR house 43, seed 73. Blinded readers identified both stops in both films. Across all three homes, six routes and four seeds, both ordered stops were identifiable in **11/24** films. In the remaining 13, the fridge was inconclusive. [All 24 readings](results/home_stops.csv)

### Same robot motion, different cooling time

Keep the gripper motion, geometry proxy, prompt and diffusion noise fixed. Give the renderer either the measured burner clock or one shifted later. Watch the ring during frames **615–638**. It has gone dark in the matched film and is still glowing in the swapped film. The second ring goes dark at **639**, exactly one second later at 24 fps. This measures the visible heat event. The knob's mechanical state requires separate evidence.

![Synchronized excerpt from both seed-73 H3 videos showing the matched and delayed cooling times.](docs/media/h3-cooling.gif)

**Play the full H3 films** · [Measured clock · 28 s](docs/media/h3/cooling-matched.mp4) · [Swapped clock · 28 s](docs/media/h3/cooling-swapped.mp4) · [Compare the material proxy and the pixel measurements](docs/media/clock-audit.mp4)

### Two more pairs to inspect

| Question | Final H3 videos | What to look for |
|---|---|---|
| Does a second stove visit change the middle of the film? | [One visit](docs/media/h3/pot-single.mp4) · [Two visits](docs/media/h3/pot-double.mp4) · [Paired material proxies](docs/media/kitchen-visits.mp4) | At frame 500 (20.8 s), look for the pot on the table in the first film and on the stove in the second. Both executions end with the pot back on the table. |
| Does the video show the signal that called for the route? | [Ordinary H3](docs/media/h3/lamp-ordinary.mp4) · [ST-CWM lamp condition](docs/media/h3/lamp-conditioned.mp4) | In the ordinary film the blue lamp lights a second time at frame 60. That creates a second patrol obligation. The conditioned film passes the joint lamp-and-route check. |

<details>
<summary>Watch the simulation, geometry proxies and observer traces</summary>

**Furnished home.** The preview aligns four excerpts by event. The full video preserves the original 24 Hz clock for both routes. Brightness and outlines encode simulator depth and instance boundaries. [Full geometry replay](docs/media/home-navigation.mp4)

![Geometry of two routes in ProcTHOR house 43, aligned at the start, the two stops and the return.](docs/media/home-navigation.gif)

**Kitchen manipulation.** The two material proxies cover the same 664-frame timeline at 4× speed, pausing at frames 500 and 663 so the intermediate difference and common endpoint are visible. [Paired proxies](docs/media/kitchen-visits.mp4)

![During the second stove visit the right pot is on the stove while the left pot is on the table. Both finish on the table.](docs/media/kitchen-visits.gif)

**Signal navigation.** Move the allowed arrival window for station B later. In the blue branch, the robot stays at A for 15 or 28 frames and enters B at frame 68 or 81 after the cue. Both policies return home. [Full 124-frame PyBullet replay](docs/media/navigation.mp4)

![Two signal-navigation physics replays showing the longer stop before the second station.](docs/media/navigation.gif)

**Cooling audit.** At left is the shared material proxy. At right are the warm-pixel counts measured from the two original H3 films. [Full four-second comparison](docs/media/clock-audit.mp4)

![Shared material proxy and two warm-pixel measurements crossing the cooling threshold at different frames.](docs/media/clock-audit.gif)

</details>

[Film provenance, frame numbering and credits](docs/media/README.md)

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

Each column in a panel below is the same case across methods. In navigation, a task passes only when its policy handles all five cue histories. In the rendering panels, an open circle means the video provides too little evidence to decide. [Case data and metric definitions](results/README.md) · [Rebuild the chart](scripts/make_paper_results.py)

![Paired outcomes for natural-language action selection versus rule parsing and search, visible lamp and route, and on-time burner cooling. Exact scores appear in the table below.](docs/media/paper-results.png)

| Experiment and metric | Outcomes |
|---|---|
| Signal navigation, tasks passing **all five** cue histories | Direct natural-language action selection **13/24**, rule parsing + search **23/24**. Early windows **12/12** for both, late windows **1/12** and **11/12**. |
| Rendered lamp and route both correct | Ordinary H3 **10/24**, lamp clamp **19/24**, correct post-render overlay **21/24**, wrong-color overlay **0/24**. |
| Visible cooling inside the requested window | Ordinary text **23/24**, detailed text **19/24**, same detailed text + coil clamp **24/24**, correct overlay **24/24**. For a one-second task edit, the clamp shifted the visible event by **22–26 frames** across 12 paired seeds (target 24). |
| Furnished homes, both ordered landmarks recognizable | **11/24** films over six routes in three homes. Across individual stops, **35/48** were recognizable. |
| Kitchen manipulation, successful held-out physical replay | Single stove visit **19/24**, double visit **5/24**. The corresponding fitted-scene counts were **21/24** and **23/24**. |
| Persistent stove glow in the 88-film pot cohort | Heat-state text and heat-state + activity text each passed **27/44**. The table-return-and-glow conjunction passed **26/40** position-calibrated pairs in each arm. The full mechanical task was **unknown in all 88 films**. |

**Paper Figure 8.** Moving the cooling window one second later should delay the visible transition by 24 frames. Across 12 paired seeds, detailed text alone reversed the order twice. Adding the coil condition produced a 22–26-frame delay in every pair and reduced mean absolute error from **11.17 to 1.33 frames**. [Original vector figure](docs/media/figure-8-timing.pdf) · [Per-seed measurements](results/timing_shifts.csv)

<img src="docs/media/figure-8-timing.png" width="430" alt="Paper Figure 8. Twelve paired-seed cooling shifts for four methods, with a target of plus 24 frames.">

The navigation comparison measures the combined change from direct action selection to **rule parsing plus search**. Correct post-render overlays also perform well on these fixed cameras. [Navigation and coil trace overview](docs/overview.png) · [Redraw the overview](docs/make_overview.py)

## Citation and license

Zezhi Liu, Hongjin Chen, Jingwen Sun, Shaojie Ren, Peiyan Tu, Chen Gao, Xin Jin and Zhibo Chen. *From Editable Task Rules to Robot Videos: A Spatiotemporal Code World Model.* [Citation metadata](CITATION.cff)

The authors release their ST-CWM code under the [MIT License](LICENSE). H3 demonstration footage, simulator assets and upstream models have separate terms. [Media provenance and credits](docs/media/README.md) · [Upstream sources and licenses](docs/mundo.md)
