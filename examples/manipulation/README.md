# Same kitchen, four temporal edits

One initial kitchen image, one motion library and one shared endpoint. The kettle must finish on the table while the burner remains lit. Editing the intervening requirements selects a different recorded robot control.

Run from the repository root with Python 3 and its standard library.

```sh
python3 -m st_cwm.manipulation
python3 -m st_cwm.manipulation --rule visit_twice --export-actions two_visits.npy
```

The second command writes the selected 663 × 7 array of simulator actions to a new NumPy file. The action at index *i* takes the original controller from sample *i* to *i* + 1. Inspect it with `numpy.load("two_visits.npy", allow_pickle=False)` if NumPy is installed.

## What changes

The four formulas in [rules.json](rules.json) are the original bounded tasks. All require the first ignition in frames 185–197 and a hot stove with the pot back on the table throughout frames 658–663. All intervals include both endpoints. The fitted and source archives cover 664 samples at 24 Hz.

| Rule | Additional process requirement | First feasible candidate in the archived ordering | First lit frame / first supported burner frame in its source replay |
|---|---|---|---|
| `stay_on_table` | Keep the pot off the burner throughout. | k00 | 191 / none |
| `visit_before` | Maintain a cold-burner placement for 25 samples starting in frames 40–140. Stay off the burner from frame 405. | k07 | 187 / 84 |
| `visit_after` | Stay off the burner through frame 185. Maintain a lit-burner placement for 25 samples starting in frames 230–405. Later returns to the burner are allowed. | k12 | 191 / 311 |
| `visit_twice` | Complete an early cold-burner placement, return to the table, then place on the burner again within the nested window. | k15 | 191 / 84, with a second sustained placement starting at 471 |

The monitor reads three measured predicates. `stove_on` is the stove switch state. `on_burner` and `on_table` require both the named spatial relation and supporting contact. One placement can lose contact for a sample or two. The printed runs expose these gaps, and the temporal formulas use persistence to check the behavior.

The selector evaluates all 19 rehearsal traces in the same preregistered “plain” ordering before opening [source_replays.json](source_replays.json). The original controls had been independently replayed in a freshly reset simulator. On this single development image the fitted state and source state happened to coincide and the three predicate traces agree for all 19 controls. Each selected control satisfies its own rule, and all 12 cross-rule evaluations of the other selected controls violate. This is an offline selection and verification example. The original physics, image fitting, natural-language inference and H3 sampling were done separately.

Eighteen of the 19 controls satisfy the shared endpoint. These include all four selected controls and actions that miss the ignition window. The first endpoint-eligible entry in this archived order (k04) satisfies none of the four full rules. An entry order that starts with k00 would satisfy the stay-off-burner rule. The meaningful comparison here is that the endpoint admits many incompatible histories. The endpoint score depends on how those ties are broken.

## Provenance

The original study enumerated 27 legal PDDL skill programs in a single kitchen. Grouping by identical low-level action bytes yielded 19 distinct controls. [rehearsals.json](rehearsals.json) gives each retained program, its predicates, its original action hash and the digest of the included NumPy member. Each program step records the PDDL action and original ignition launch setting (zero for other actions). [controls.npz](controls.npz) contains these 19 original little-endian float64 arrays, one per candidate. The original input image is identified by its SHA-256. No simulator assets or model weights are needed for this replay.

| Research archive record | SHA-256 of original file |
|---|---|
| `language_matched/pools/kitchen/development/pool.json` | `ebc7da67c38f3c4dfc4916badf2d17ef4612436681d811172a730d36dbea7cc2` |
| `language_matched/pools/kitchen/development/sealed_source.json` | `309ec2d7774a9dfd55ed93a40089d60e362313e4b6a22b01a34479ac716e680f` |
| `language_matched/pools/kitchen/development/commands.npz` (all 27 entries) | `4cbd8c93cd13c0846a352dc85a1a2eabfb41bb20c3be8531f5cf21f84d300e53` |
| `reactive/kitchen_matched_reasoning/mapping.json` (representatives and tie order) | `96bddbbdf33340cfee1f465df24aa8716792ef07cc6da7d6f9c525655fd33a31` |
| `reactive/kitchen_matched_reasoning/feasibility.json` (original all-candidate results) | `c22b334ade68cfef52e028fc8349563b381dc80825cdccbbb06fb4bcd89d0e67` |

These historical identifiers are relative to the internal experiment’s `process_order` directory. The public example is self-contained. The source task formulas are the `tl` fields from `burner_factorial/requests/skill_programs/{stay_on_table,visit_before,visit_after,visit_twice}.json`. This development example has one initial pose; the paper’s separate 24-pose manipulation cohort uses additional contact and release criteria.
