"""H-1 evaluator on synthetic summaries (no market data)."""
import unittest

from research import h1_eval


def run(cost, vals):
    return {"window": "w", "period": "holdout", "runs": {f"X:U:{s}@{cost}": {
        "n": 50, "weeks": 52, "net": net, "wk_avg": round(net / 52, 2), "ddr": dd, "wk_pos": 26, "top": [["d", "L", top, 1, "EOD"]]}
        for s, (net, dd, top) in vals.items()}}


class H1(unittest.TestCase):
    def test_verdicts(self):
        base = {"E": (500, 1000, 100), "NB": (500, 1000, 100), "OT": (500, 1000, 100)}
        ok = h1_eval.verdict(run("B", {**base, "FH": (2000, 1000, 300)}), run("S", {**base, "FH": (1000, 1000, 300)}))
        self.assertEqual(ok["verdict"], "CONFIRMED")
        sel = h1_eval.verdict(run("B", {**base, "FH": (400, 1000, 100)}), run("S", {**base, "FH": (300, 1000, 100)}))
        self.assertEqual(sel["verdict"], "POSITIVE, SELECTION NOT CONFIRMED")
        one = h1_eval.verdict(run("B", {**base, "FH": (2000, 500, 2100)}), run("S", {**base, "FH": (1000, 1000, 300)}))
        self.assertEqual(one["verdict"], "FAILED")
        self.assertFalse(one["criteria"]["H3_FH_weekly_ex_largest_win_gt_0_B"])
        neg = h1_eval.verdict(run("B", {**base, "FH": (2000, 1000, 300)}), run("S", {**base, "FH": (-10, 1000, 300)}))
        self.assertEqual(neg["verdict"], "FAILED")

    def test_dev_gate(self):
        dev = {"runs": {"X:U:FH@B": {"split": {"val": {"n": 433, "net": 14013.5}}}}}
        self.assertTrue(h1_eval.dev_gate(dev)["pass"])
        dev["runs"]["X:U:FH@B"]["split"]["val"]["net"] = 14020
        self.assertFalse(h1_eval.dev_gate(dev)["pass"])


if __name__ == "__main__":
    unittest.main()
