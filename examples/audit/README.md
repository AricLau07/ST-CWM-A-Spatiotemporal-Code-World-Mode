# Audit the same temporal rule at three stages

Run `python -m examples.audit.replay` from the repository root. This CPU example uses measured traces from the paired early/late kitchen experiment. The robot follows the same control within each matched-versus-swapped comparison. Seed 73 is shared by all four H3 films.

For each motion, the script tries both cutoff windows, frames 607–622 and 631–646 at 24 Hz. The coil must start hot at frame 568, cool once inside the window and remain cold through frame 663. The TL monitor evaluates this as a disjunction over all allowed cutoffs, with an always-hot prefix and an always-cold suffix. The outputs use three values. A visibly warm sample counts as hot. A dark, occluded surface is unknown. A cool surface alone supplies no evidence about physical knob contact.

| Evidence | Early motion, first sustained fall | Late motion, first sustained fall |
|---|---:|---:|
| Held-out simulator state | 614 | 638 |
| Fitted simulator state | 615 | 639 |
| Material proxy, read from pixels | 615 | 639 |
| H3 with the matching fitted clock | 615 | 639 |
| H3 with the other motion's clock | 639 | 618 |

`cooling_traces.csv` contains frames 568–663 for each row of this comparison. The simulator column comes from the thermal predicate in the state sequence. The image columns are archived counts of warm pixels in the coil region and the observer's surface exposure flag. `source_hashes.json` identifies the original score or state recording and, for image measurements, the film used. The script recomputes verdicts from those measurements. The example distributes measurements only. The full matched evaluation across all seeds is in [results](../../results/README.md). The two swapped films were an additional intervention.
