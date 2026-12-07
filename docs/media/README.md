# Demo footage and figure sources

The eight MP4s in [h3/](h3/) are final, machine-generated RGB videos from the authors' ST-CWM experiments using frozen MiniMax H3 with the Mundo LoRA. The following table identifies each experiment in the project website's media catalog by the first 18 characters of the archived film's SHA-256. Frame numbers are zero-based at 24 fps.

| Film | Catalog ID | Frames | Intervention or comparison |
|---|---|---:|---|
| [Fridge first](h3/home-fridge-first.mp4) | `78a1852006827ce286` | 748 | House 43, seed 73. Fridge, bed, return. |
| [Bed first](h3/home-bed-first.mp4) | `405c989e04d0606e82` | 725 | Same house, seed and starting view. Bed, fridge, return. |
| [Single visit](h3/pot-single.mp4) | `9647534b0c74a97243` | 664 | Paper Figure 4, activity-text setting. One stove visit. |
| [Two visits](h3/pot-double.mp4) | `ced6a5c97fc9ec0ab6` | 664 | Same starting view and rendering setting. The rule requires a second stove visit. |
| [Measured clock](h3/cooling-matched.mp4) | `2ecdd19191d2db7677` | 664 | Early kitchen motion, seed 73. Original clock, visible cooling at frame 615. |
| [Swapped clock](h3/cooling-swapped.mp4) | `67cdba4851b267a09d` | 664 | Same motion, seed, proxy, prompt and mask support. Exchanged clock, visible cooling at frame 639. |
| [Ordinary lamp](h3/lamp-ordinary.mp4) | `a7526ef14bd8e6d332` | 124 | Layout 1, blue cue, seed 42. Joint signal-and-response verdict: violated. |
| [Conditioned lamp](h3/lamp-conditioned.mp4) | `20a69fa9c7e38e6179` | 124 | Same layout, cue and seed. Joint verdict: satisfied. |

The two home files are the website's viewing encodes of the complete runs, with the original frame count and timing. The six kitchen and lamp MP4s are byte-identical to the archived scored or illustrated films. Quantitative observations use the original films. [Home judgments](../../results/home_stops.csv) · [Lamp and cooling verdicts](../../results/render_cases.csv) · [Cooling traces](../../examples/audit/cooling_traces.csv)

The [home contact sheet](home-h3.jpg) shows frame 0 and the midpoint of each registered 48-frame stop. The bed-first route in the top row shows frames 0, 197 and 546. The fridge-first route below shows frames 0, 185 and 543. Readers confirmed both stops in each of these two films. [Rebuild the contact sheet](../../scripts/make_home_h3.py)

The [cooling comparison](h3-cooling.gif) displays every frame from 590 through 649, synchronized across the two H3 films and played at half speed. The inset enlarges the 93 × 79 pixel region used to score visible burner light. The full MP4s above retain their original playback speed. [Rebuild the excerpt](../../scripts/make_h3_cooling_gif.py)

## Simulation and observer views

| View | Source and timing | Rebuild |
|---|---|---|
| [Home navigation](home-navigation.mp4) | ProcTHOR house 43 in AI2-THOR. First-person depth shading and instance boundaries. The MP4 plays both complete routes at 24 Hz, holding the last frame after the shorter one finishes. The GIF aligns four short excerpts by event. | [Script](../../scripts/make_home_navigation.py), requires the two archived proxy videos and route traces. |
| [Kitchen manipulation](kitchen-visits.mp4) | LIBERO fitted material proxies from the two Figure 4 executions. The side-by-side comparison is accelerated 4×, with editorial holds at frames 500 and 663. State labels come from the simulation. | [Script](../../scripts/make_kitchen_visits.py), requires the two archived material proxies and fitted state arrays. |
| [Signal navigation](navigation.mp4) | Fresh 24 Hz PyBullet replays of the released early and late blue-branch controls. The MP4 preserves all 124 frames. | [Script](../../scripts/make_navigation_video.py), uses the data in this repository. |
| [Cooling observer](clock-audit.mp4) | The shared fitted material proxy and warm-pixel counts read from the two seed-73 H3 films for frames 568–663. The plot uses the original film measurements. | [Script](../../scripts/make_clock_audit.py), requires the archived material proxy and the released measurements. |

## Paper figures

The [case-by-case results chart](paper-results.png) is redrawn from the released case tables. Matching columns denote the same task or rule–seed pair. Unknown film verdicts retain their own symbol. [Plot script](../../scripts/make_paper_results.py) · [Case tables](../../results/README.md)

[Figure 8](figure-8-timing.pdf) is the original vector figure from the arXiv manuscript. Its PNG preview shows the same figure. Each seed contributes one early/late pair per condition. [Paired measurements](../../results/timing_shifts.csv)

## Credits

The authors' original software carries the repository's MIT license. H3-generated films and previews are subject to the MiniMax H3 output terms, including their territorial scope. Mundo supplies the LoRA and upstream rendering pipeline. The home and manipulation scenes use ProcTHOR/AI2-THOR and LIBERO respectively. [MiniMax H3 Community License](https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/main/LICENSE) · [Mundo integration and upstream credits](../mundo.md) · [ProcTHOR](https://github.com/allenai/procthor) · [AI2-THOR](https://github.com/allenai/ai2thor) · [LIBERO](https://github.com/Lifelong-Robot-Learning/LIBERO)
