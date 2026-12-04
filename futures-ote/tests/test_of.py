"""PRED-2 order-flow engine (amd/of.py): algebra on summary moments, OFI event rules, week rule, and an end-to-end run on
SYNTHETIC ticks (generated here; no market data) with a planted order-flow effect that the study must find."""
import datetime as dt
import math
import random
import unittest

import numpy as np

from amd import of


class TestWeeks(unittest.TestCase):
    def test_rule(self):
        w = of.of_weeks()
        self.assertEqual(len(w), 24)
        self.assertEqual(w[0], (dt.date(2019, 8, 12), dt.date(2019, 8, 16)))       # 2nd Wednesday of Aug 2019 = 14th
        self.assertEqual(w[-1], (dt.date(2025, 5, 12), dt.date(2025, 5, 16)))
        for a, b in w:
            self.assertEqual(a.weekday(), 0)
            self.assertEqual((b - a).days, 4)
            self.assertLess(b, dt.date(2025, 9, 1))                                 # never the spent holdout
        self.assertEqual(len(of.of_weeks("HALF")), 12)
        self.assertEqual(of.of_weeks("FIRST2"), w[:2])


class TestAlgebra(unittest.TestCase):
    def test_fit_and_sse_match_numpy(self):
        rng = np.random.default_rng(0)
        n = 500
        X = rng.normal(size=(n, of.NF)) * rng.uniform(0.5, 3, size=of.NF) + rng.normal(size=of.NF)
        y = X[:, 3] * 0.4 - X[:, 9] * 0.2 + rng.normal(size=n)
        M = [0.0] * (of._ntri(of.NF + 1) + of.NF + 3)
        for i in range(n):
            of._moments(M, list(X[i]), float(y[i]))
        cols = of.GROUPS["PO"]
        c = of._fit(M, cols)
        Z = X[:, cols]
        mu, sd = Z.mean(0), Z.std(0)
        Zs = (Z - mu) / sd
        b = np.linalg.solve(Zs.T @ (Zs) + of.RIDGE * n * np.eye(len(cols)), Zs.T @ (y - y.mean()))
        pred = y.mean() + Zs @ b
        mine = c[0] + X @ np.array(c[1:])
        self.assertTrue(np.allclose(pred, mine, atol=1e-8))
        self.assertAlmostEqual(of._sse(M, c), float(((y - mine) ** 2).sum()), places=6)
        c0 = of._fit(M, ())
        self.assertAlmostEqual(c0[0], y.mean(), places=10)


class TestOFI(unittest.TestCase):
    def test_cont_rules(self):
        s = of.OFStudy("COV", "FIRST1")
        d = of.of_weeks()[0][0]
        t = of.RTH0 + 100
        s.quote(d, t, 100.0, 5, 0, 0)
        s.quote(d, t, 0, 0, 100.25, 7)          # first quotes on each side: no event
        self.assertEqual(s.ofi[100], 0.0)
        s.quote(d, t, 100.0, 8, 0, 0)           # bid size +3 at the same price
        s.quote(d, t, 100.25, 2, 0, 0)          # bid price up: +new size 2
        s.quote(d, t, 0, 0, 100.25, 4)          # ask same price, size 7 -> 4: +3
        s.quote(d, t, 0, 0, 100.5, 6)           # ask price up: +old size 4
        s.quote(d, t, 0, 0, 100.25, 9)          # ask price down: -new size 9
        s.quote(d, t, 100.0, 1, 0, 0)           # bid price down: -old size 2
        self.assertEqual(s.ofi[100], 3 + 2 + 3 + 4 - 9 - 2)

    def test_trade_side_quote_rule(self):
        s = of.OFStudy("COV", "FIRST1")
        d = of.of_weeks()[0][0]
        t = of.RTH0 + 50
        s.quote(d, t, 100.0, 5, 100.25, 5)
        s.trade(d, t, 100.25, 3)                # at the ask: buy
        s.trade(d, t, 100.0, 2)                 # at the bid: sell
        self.assertEqual(s.sv[50], 1.0)
        self.assertEqual(s.vol[50], 5.0)


def _feed(study, weeks, beta=0.6, seed=1):
    """Synthetic market: the mid follows a random walk whose next-60-second drift is proportional to the order-flow
    imbalance of the last 60 seconds (the planted effect). One quote update and one trade per second."""
    rng = random.Random(seed)
    for a, b in weeks:
        d = a
        while d <= b:
            mid, flow = 15000.0, [0.0] * 60
            for i in range(of.NSEC):
                s = of.RTH0 + i
                if i % 60 == 0:
                    drift = beta * sum(flow) / 60.0
                mid += rng.gauss(drift * 0.05, 0.25)
                mid = round(mid / 0.125) * 0.125
                q = 0.25 * round(mid / 0.25)
                bp, ap = (q - 0.25, q) if q >= mid else (q, q + 0.25)
                f = rng.gauss(0, 1)
                flow[i % 60] = f
                study.quote(d, s, bp, 10 + 5 * max(f, 0), ap, 10 + 5 * max(-f, 0))
                study.trade(d, s, ap if f > 0 else bp, 1 + abs(round(3 * f)))
            d += dt.timedelta(days=1)
    return study.finish()


class TestEndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        weeks = [(dt.date(2020, 1, 6) + dt.timedelta(days=7 * j), dt.date(2020, 1, 6) + dt.timedelta(days=7 * j + 1)) for j in range(6)]
        s = of.OFStudy("INFO", "ALL")
        s.weeks = weeks
        cls.r = _feed(s, weeks)

    def test_structure(self):
        r = self.r
        self.assertEqual(r["counts"]["days"], 12)
        self.assertEqual(r["weeks_with_data"], list(range(6)))
        self.assertEqual(len(r["test_weeks"]), 2)
        for hn, _ in of.HOR:
            self.assertIn(hn, r["info"])
            self.assertEqual(set(r["info"][hn]["feat_r2"]), set(of.FEAT))

    def test_planted_flow_effect_is_found(self):
        h = self.r["info"]["H60"]
        self.assertGreater(h["r2"]["PF"], h["r2"]["P"])
        self.assertGreater(h["r2"]["ALL"], 0.0)

    def test_econ_keys(self):
        keys = set(self.r["econ"])
        self.assertTrue(any(k.startswith("H300|ALL|1|1") for k in keys) or any(k.startswith("H60|ALL|1|1") for k in keys))
        for k, e in self.r["econ"].items():
            self.assertEqual(len(k.split("|")), 4)
            if e["n"]:
                self.assertIsNotNone(e["per_trade"])

    def test_contemporaneous_check(self):
        self.assertIn("c10", self.r)
        self.assertGreater(self.r["c10"]["n"], 1000)


if __name__ == "__main__":
    unittest.main()
