"""VS-1 sizing mechanics on SYNTHETIC rows: strict earlier-day information boundary, calibration on train only,
integer 0..3 contracts, linear scaling."""
import datetime as dt
import statistics as st
import unittest

from research import volsize as V

D = dt.date


class VS1(unittest.TestCase):
    def rows(self, n=60):
        return [(D(2021, 1, 4) + dt.timedelta(days=i // 2), (10.0 if i % 3 else -7.0) * (1 + (i % 5)), 5.0 + i % 7) for i in range(n)]

    def test_risk_uses_only_earlier_days(self):
        r = self.rows()
        rs = V.risks(r, "SD")
        self.assertTrue(all(x is None for x in rs[:V.LOOK]))
        i = 41
        r2 = list(r); r2[i] = (r2[i][0], 99999.0, 99999.0); r2[i + 1] = (r2[i + 1][0], -99999.0, 99999.0)  # same day as i or later
        same_day_or_later = [j for j in range(len(r)) if r[j][0] >= r[i][0]]
        rs2 = V.risks(r2, "SD")
        for j in range(len(r)):
            if r[j][0] <= r[i][0]:
                self.assertEqual(rs[j], rs2[j], "a trade cannot see trades from its own day or later")

    def test_calibration_and_integer_contracts(self):
        r = self.rows(400)
        r = [(D(2021, 1, 4) + dt.timedelta(days=i), n, m) for i, (_, n, m) in enumerate(r)]
        rs = V.risks(r, "MAE")
        R = V.calibrate(r, rs)
        k = V.contracts(rs, R)
        tr = [c for (d, _, _), c in zip(r, k) if d < V.SPLIT]
        self.assertAlmostEqual(st.mean(tr), 1.0, delta=0.02)
        self.assertTrue(all(c in (0, 1, 2, 3) for c in k))

    def test_scaling_is_linear_and_drops_zero_size(self):
        s = V.scaled([(D(2022, 1, 3), 10.0, 4.0), (D(2022, 1, 4), -5.0, 6.0)], [2, 0])
        self.assertEqual(s, [(D(2022, 1, 3), 20.0, 8.0)])


if __name__ == "__main__":
    unittest.main()
