"""FC-2B / FC-2C evaluator on synthetic summaries (no market data)."""
import unittest

from research import fc2bc_eval as E


def run(wk, dd, tr, va, n=100, diag=None):
    return {"n": n, "wk_avg": wk, "ddr": dd, "wk_t": 2.0, "split": {"train": {"wk_avg": tr}, "val": {"wk_avg": va}}, "diag": diag or {}}


class T(unittest.TestCase):
    def test_fc2b_gate(self):
        d = {"pred_days": 100, "pd_s": 500.0, "pd_ss": 100 * (25 + 100)}
        out = E.evaluate({"X:FC2B:OTF@B": run(80, 2000, 50, 100, diag=d)})["FC2B"]["OTF@B"]
        self.assertTrue(all(out["gate"].values()))
        out = E.evaluate({"X:FC2B:OTF@B": run(80, 3000, 50, 100, diag=d)})["FC2B"]["OTF@B"]
        self.assertFalse(out["gate"]["B2"])

    def test_fc2c_gate_and_parity(self):
        cal = {"n": 100, "pos": 60, "U": 1400, "ll": 60.0, "llb": 66.0, "br": 22.0, "brb": 24.0, "sp": 60.0,
               "pred_days": 100, "wk_act": 90, "wk_seg": 100}
        ca = dict(cal, nbd_s=400.0, nbd_ss=100 * (16 + 49))
        runs = {"X:FC2C:BASE@B": run(54.51, 1784, 37, 78, n=1193, diag=cal), "X:FC2C:CA@B": run(60, 1000, 40, 80, diag=ca),
                "X:FC2C:RAND@B": run(50, 1700, 30, 70, diag=cal), "X:FC2C:VOL@B": run(52, 1600, 30, 70, diag=cal)}
        c = E.evaluate(runs)["FC2C"]["CA@B"]
        self.assertTrue(c["base_parity"])
        self.assertTrue(all(c["gate"].values()), c["gate"])
        runs["X:FC2C:BASE@B"] = run(50.0, 1784, 37, 78, n=1100, diag=cal)
        self.assertEqual(E.evaluate(runs)["FC2C"]["CA@B"]["verdict"], "INVALID (BASE parity)")


if __name__ == "__main__":
    unittest.main()
