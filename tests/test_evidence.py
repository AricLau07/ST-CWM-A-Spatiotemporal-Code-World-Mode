"""Check the released traces against their paired experimental outcomes."""

import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from examples.audit.replay import WINDOWS, cooling_rule, persistent_fall, read_traces
from results.summarize import main as summarize
from st_cwm.logic import monitor
from st_cwm.manipulation import load_signals, matching_controls


class EvidenceTests(unittest.TestCase):
    def test_swapping_rules_on_the_same_recorded_motion(self):
        traces = read_traces()
        self.assertEqual(len(traces), 10)
        for (motion, stage), heat in traces.items():
            other = "late" if motion == "early" else "early"
            expected = other if stage == "swapped_h3" else motion
            for name, window in WINDOWS.items():
                outcome = monitor(cooling_rule(*window), {"heat": heat})
                self.assertEqual(outcome, "satisfied" if name == expected else "violated")
        self.assertEqual(persistent_fall(traces["early", "swapped_h3"]), 639)
        self.assertEqual(persistent_fall(traces["late", "swapped_h3"]), 618)

    def test_occlusion_is_unknown(self):
        heat = read_traces()["early", "matched_h3"]
        # A dark reading during occlusion cannot establish persistent cooling.
        heat[-1] = None
        self.assertEqual(monitor(cooling_rule(*WINDOWS["early"]), {"heat": heat}), "unknown")
        heat[-1] = True
        self.assertEqual(monitor(cooling_rule(*WINDOWS["early"]), {"heat": heat}), "violated")

    def test_kitchen_control_selection_transfers(self):
        folder = Path(__file__).resolve().parents[1] / "examples" / "manipulation"
        rules = json.loads((folder / "rules.json").read_text())
        rehearsals = load_signals(json.loads((folder / "rehearsals.json").read_text()))
        replays = load_signals(json.loads((folder / "source_replays.json").read_text()))
        self.assertEqual(len(rehearsals), 19)
        for name, rule in rules.items():
            chosen = matching_controls(rule, rehearsals)[0]
            outcomes = {alt: monitor(formula, replays[chosen]) for alt, formula in rules.items()}
            self.assertEqual(outcomes[name], "satisfied")
            self.assertEqual(list(outcomes.values()).count("violated"), 3)

    def test_published_denominators(self):
        stream = io.StringIO()
        with redirect_stdout(stream):
            summarize()
        output = stream.getvalue()
        for result in (
            "translation | 23/24 | 12/12 | 11/12", "navigation | lamp_clamp | 19/0/5",
            "kitchen | detailed_text_and_coil_clamp | 24/0/0", "detailed_text_and_coil_clamp | 1.33",
            "both ordered stops recognized 11/24", "activity terminal | 26/40",
            "ordinary strict | 0/44 satisfied | 44 unknown",
        ):
            self.assertIn(result, output)


if __name__ == "__main__":
    unittest.main()
