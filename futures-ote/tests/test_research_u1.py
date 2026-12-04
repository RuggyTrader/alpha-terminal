"""U-1 verdict logic on made-up summaries (no market data)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from research import u1_eval  # noqa: E402


def run(wk, dd, t, tr, va, n=1000, vt=2.5):
    return {"n": n, "wk_avg": wk, "wk_med": 0.0, "wk_t": t, "pf": 1.2, "ddr": dd, "tpw": 3.0, "avg": 1.0,
            "split": {"train": {"wk_avg": tr, "wk_t": 1.0}, "val": {"wk_avg": va, "wk_t": vt}}}


class U1Eval(unittest.TestCase):
    def base(self):
        return {"X:U:NB@B": run(54.51, 1784, 3.5, 37, 78.57, n=1193), "X:U:OT@B": run(65.42, 2946, 2.8, 44.5, 94.1, n=761)}

    def test_parity_gate_stops(self):
        r = self.base(); r["X:U:NB@B"]["wk_avg"] = 54.0
        self.assertTrue(u1_eval.verdict(r)["verdict"].startswith("STOPPED"))

    def test_pass_needs_stress(self):
        r = self.base(); r["X:U:B@B"] = run(80, 2000, 3.4, 50, 100)
        v = u1_eval.verdict(r)
        self.assertTrue(v["verdict"].startswith("PENDING"))
        v = u1_eval.verdict(r, {"X:U:B@S": {"wk_avg": 10}})
        self.assertEqual(v["verdict"], "FINALIST (holdout candidate only): B")

    def test_worse_ret_dd_fails(self):
        r = self.base(); r["X:U:A@B"] = run(80, 3000, 3.4, 50, 100)
        self.assertTrue(u1_eval.verdict(r)["verdict"].startswith("FAILED"))


if __name__ == "__main__":
    unittest.main()
