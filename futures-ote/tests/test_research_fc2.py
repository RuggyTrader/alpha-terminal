"""FC-2A evaluator on synthetic summable statistics (no market data)."""
import math
import random
import unittest

from research import fc2_eval


def synth(seed=1, n=800, gain=0.3):
    rnd = random.Random(seed)
    dg = {}

    def add(k, v):
        dg[k] = dg.get(k, 0.0) + v
    for _ in range(n):
        for lab in fc2_eval.LABELS:
            if lab in fc2_eval.CLF:
                continue
            s = rnd.gauss(0, 1)
            y = s + rnd.gauss(0, 1)
            pm, px = 0.1 * s, gain * s
            add(f"{lab}_n", 1); add(f"{lab}_sy", y); add(f"{lab}_syy", y * y); add(f"{lab}_sseb", y * y)
            for v, p in (("M", pm), ("X", px)):
                add(f"{lab}_{v}sp", p); add(f"{lab}_{v}spp", p * p); add(f"{lab}_{v}spy", p * y); add(f"{lab}_{v}sse", (y - p) ** 2)
            d = (y - pm) ** 2 - (y - px) ** 2
            add(f"{lab}_sd", d); add(f"{lab}_sdd", d * d)
    return dg


class T(unittest.TestCase):
    def test_paired_gain_detected_and_none_without(self):
        out = fc2_eval.evaluate({"X:FC2:LIN@B": {"diag": synth(gain=0.5), "wk_avg": 1.0, "ddr": 10.0, "split": {}}})
        row = out["models"]["LIN"]["labels"]["RET"]
        self.assertTrue(row["xa_informative"])
        self.assertGreater(row["dm_z"], fc2_eval.Z)
        out = fc2_eval.evaluate({"X:FC2:LIN@B": {"diag": synth(gain=0.1), "wk_avg": 1.0, "ddr": 10.0, "split": {}}})
        row = out["models"]["LIN"]["labels"]["RET"]
        self.assertFalse(row["xa_informative"])           # X equals M: no paired gain
        self.assertEqual(out["models"]["LIN"]["verdict"], "INFORMATION ONLY (no direction label is cross-asset informative)")

    def test_day_stats_and_gate(self):
        dg = synth(gain=0.5)
        for k, mu in (("tx", 5.0), ("tm", 1.0), ("tl", 2.0)):
            dg[k + "_n"] = 100; dg[k + "_s"] = 100 * mu; dg[k + "_ss"] = 100 * (mu * mu + 400)
        r = {"diag": dg, "wk_avg": 10.0, "wk_t": 3.2, "ddr": 500.0, "split": {"train": {"wk_avg": 5}, "val": {"wk_avg": 15}}}
        m = fc2_eval.evaluate({"X:FC2:GBM@B": r})["models"]["GBM"]
        self.assertEqual(m["day_level"]["tx"]["mean_net"], 5.0)
        self.assertTrue(all(m["gate"].values()))
        self.assertEqual(m["verdict"], "E1-E3 PASS: run stress S (E4)")
        self.assertAlmostEqual(m["day_level"]["tx"]["t"], round(5 / (math.sqrt(400 * 100 / 99) / 10), 2))


if __name__ == "__main__":
    unittest.main()
