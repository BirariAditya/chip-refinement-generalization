"""Regression checks for absolute versus within-macro timing weights."""
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from regulator_guidance import Guidance


class TimingWeightsTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.design = self.root / "design.tsv"
        self.design.write_text("wns_ps\t-100\n")
        header = "inst pin net net_pins slack_ps pin_x pin_y inst_x inst_y xmin ymin xmax ymax"
        pins = [
            "weak o a 2 -10 0 0 0 0 2 2 2 2",
            "strong o b 2 -100 0 0 0 0 2 2 2 2",
            "weak skip c 65 -100 0 0 0 0 3 3 3 3",
            "untimed o d 2 nan 0 0 0 0 1 1 1 1",
            "excluded o e 2 -70 0 0 0 0 1 1 1 1",
        ]
        (self.root / "macro_pins.tsv").write_text(
            "\n".join(line.replace(" ", "\t") for line in [header] + pins) + "\n")
        self.problem = SimpleNamespace(ratio_x=1, ratio_y=1, database={},
                                       node_info={"weak", "strong", "untimed"})

    def guidance(self, mode):
        upstream = SimpleNamespace(get_scaling_ratio=lambda database: (1, 1))
        with patch.dict(sys.modules, {"utils.read_superblue": upstream}):
            return Guidance(self.problem, 4, self.root, None, timing_coeff=2, timing_mode=mode)

    def test_weights_and_matched_control(self):
        legacy = self.guidance("sta")
        peak = self.guidance("sta_peak")
        mean = self.guidance("sta_mean")
        original = legacy.mask("strong", 1, 1)
        self.assertEqual(original.max(), 2)
        np.testing.assert_allclose(legacy.mask("weak", 1, 1), original)
        np.testing.assert_allclose(peak.mask("weak", 1, 1), original * 0.1)
        np.testing.assert_allclose(peak.mask("strong", 1, 1), original)
        for macro in ("weak", "strong"):
            np.testing.assert_allclose(mean.mask(macro, 1, 1), original * 0.55)
        self.assertEqual(peak.record["timing_terms"], 2)
        self.assertFalse(peak.mask("untimed", 1, 1).any())
        self.assertGreater(self.guidance("unweighted").mask("untimed", 1, 1).max(), 0)

    def test_no_violation(self):
        self.design.write_text("wns_ps\t0\n")
        for mode in ("sta_peak", "sta_mean"):
            guidance = self.guidance(mode)
            self.assertEqual(guidance.record["mean_macro_peak"], 0)
            self.assertFalse(guidance.mask("weak", 1, 1).any())


if __name__ == "__main__":
    unittest.main()
