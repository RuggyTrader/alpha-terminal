"""FC-1 evaluator on synthetic summable statistics (no market data)."""
import math
import unittest

from research import fc1_eval as E


def reg(n, r, r2):
    # sums for a standardised pair with correlation r; SSE ratio gives r2
    return {"n": n, "sp": 0.0, "sy": 0.0, "spp": float(n), "syy": float(n), "spy": r * n, "sse": (1 - r2) * n, "sseb": float(n)}


class FC1(unittest.TestCase):
    def test_gates(self):
        dg = {}
        for k, v in reg(1000, 0.4, 0.15).items():
            dg[f"RNG_{k}"] = v
        for k, v in reg(1000, 0.05, -0.01).items():
            dg[f"NB_{k}"] = v
        dg.update({"PER_n": 1000, "PER_pos": 500, "PER_U": 0.60 * 500 * 500, "PER_ll": 0.66 * 1000, "PER_llb": 0.693 * 1000})
        run = {"n": 300, "net": 1000.0, "wk_avg": 3.0, "ddr": 2000.0, "wk_t": 1.0, "split": {"train": {"wk_avg": 1}, "val": {"wk_avg": 5}}, "diag": dg}
        out = E.evaluate({"X:FC:LIN@B": run, "X:FC:BASE@B": dict(run, diag={}), "X:FC:SIMPLE@B": dict(run, diag={})})
        lin = out["labels"]
        self.assertTrue(lin["RNG"]["LIN"]["info_pass"] and lin["RNG"]["LIN"]["useful"])
        self.assertFalse(lin["NB"]["LIN"]["info_pass"])
        self.assertTrue(lin["PER"]["LIN"]["info_pass"] and lin["PER"]["LIN"]["useful"])
        self.assertEqual(out["selector"]["LIN"]["verdict"], "INFORMATION ONLY (NB / OT labels fail A)")
        self.assertAlmostEqual(lin["RNG"]["LIN"]["fisher_z"], round(math.atanh(0.4) * math.sqrt(997), 2))

    def test_exact_auc(self):
        auc, se = E.exact_auc(4, 2, 3.0)
        self.assertEqual(auc, 0.75)
        self.assertGreater(se, 0)


if __name__ == "__main__":
    unittest.main()
