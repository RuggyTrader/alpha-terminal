"""Recovered research (2026-12-03 package): frozen NB-1 export reproduces its frozen figures; the dump loader and the
rounding-correction guard; the NB-1 + ORB-T runner's reproduction gate and pre-registered comparison; the backtest
import into the durable queue. Standard library only (python3 -m unittest discover -s tests -p "test_research_*.py")."""
import json
import tempfile
import unittest
from pathlib import Path

from research import nb1_orbt
from research.dumps import corrected, load_file, load_parts, on_half_dollar_grid, to_trades
from research.import_recovery import parse_index, plan
from research.queue import Queue

ROOT = Path(__file__).resolve().parent.parent
REC = ROOT / "recovery" / "2026-12-03"
NB = REC / "results" / "dumps" / "NB.json"


class FrozenNB1(unittest.TestCase):
    def test_nb1_export_reproduces_frozen_figures(self):
        A, X = nb1_orbt._sim()
        s = X.stats(corrected(load_file(NB)), *nb1_orbt.WINDOW)
        self.assertEqual((s["n"], s["weeks"], s["net"], s["wk_avg"], s["max_dd"]), (1193, 330, 17988.86, 54.51, 1783.66))
        self.assertEqual((s["train"]["wk"], s["val"]["wk"]), (37.0, 78.57))
        self.assertTrue(nb1_orbt.gate(s, nb1_orbt.NB1_REPORTED)["reproduces"])

    def test_nb1_frozen_source_copy_matches_its_recorded_hash(self):
        import hashlib
        src = (REC / "simulator" / "nb1_frozen_source.py").read_text()
        self.assertEqual(hashlib.sha256(src.encode()).hexdigest(), "fbba7f989bf513f1cab7cc30b237bd533428a454974358c7200b5218ec0cd8f5")


class Dumps(unittest.TestCase):
    def test_decoding_and_grid_guard(self):
        rows = load_parts([{"d0": "2024-01-02", "t": "0,10.5,3;1,-2,0;7,0.5,1"}])
        self.assertEqual([str(d) for d, _, _ in rows], ["2024-01-02", "2024-01-03", "2024-01-10"])
        self.assertTrue(on_half_dollar_grid(rows))
        self.assertEqual([n for _, n, _ in corrected(rows)], [10.52, -1.98, 0.52])
        with self.assertRaises(ValueError):
            corrected([(rows[0][0], 10.3, 1.0)])
        t = to_trades(rows, "ORB-T")
        self.assertTrue(all(x.mae <= 0 and x.exit > x.entry for x in t))


class Runner(unittest.TestCase):
    def _dump(self, parts):
        p = Path(tempfile.mkdtemp()) / "OT.json"; p.write_text(json.dumps(parts)); return str(p)

    def test_gate_stops_when_orbt_does_not_reproduce(self):
        r = nb1_orbt.run(self._dump(json.load(open(NB))))  # NB-1's own dump is NOT ORB-T: must not reproduce R4-1
        self.assertTrue(r["gate_nb1"]["reproduces"])
        self.assertFalse(r["gate_orbt"]["reproduces"])
        self.assertTrue(r["verdict"].startswith("STOPPED"))
        self.assertNotIn("portfolios", r)

    def test_full_path_runs_when_the_gate_passes(self):
        A, X = nb1_orbt._sim()
        parts = json.load(open(NB))
        s = X.stats(corrected(load_file(NB)), *nb1_orbt.WINDOW)
        saved = dict(nb1_orbt.ORBT_REPORTED)
        try:  # a stand-in "ORB-T" equal to NB-1: the gate passes against its own figures, so the comparison runs
            nb1_orbt.ORBT_REPORTED.update(wk_avg=s["wk_avg"], pf=round(s["pf"], 2), max_dd=s["max_dd"], train=s["train"]["wk"], val=s["val"]["wk"])
            r = nb1_orbt.run(self._dump(parts))
        finally:
            nb1_orbt.ORBT_REPORTED.clear(); nb1_orbt.ORBT_REPORTED.update(saved)
        self.assertEqual(set(r["portfolios"]), {"NB-1 x1", "NB-1 x2", "ORB-T x1", "NB-1 + ORB-T"})
        self.assertEqual(r["daily_corr_nb1_orbt"], 1.0)
        # identical strategies merged = NB-1 x2: equal weekly and drawdown, so "beats scaling" must fail
        self.assertEqual(r["portfolios"]["NB-1 + ORB-T"]["max_dd"], r["portfolios"]["NB-1 x2"]["max_dd"])
        self.assertFalse(r["criteria"]["c3_beats_scaling"])
        self.assertTrue(r["verdict"].startswith("NOT ACCEPTED"))


class Import(unittest.TestCase):
    def test_all_123_backtests_imported_idempotently(self):
        rows = parse_index(REC / "qc_backtest_index.txt")
        self.assertEqual(len(rows), 123)
        items = plan(rows, sorted((REC / "reports").glob("*.md")) + [REC / "MANIFEST.md"])
        self.assertEqual(sum(1 for i in items if i[2] == "done"), 118)
        self.assertTrue(all(i[4] for i in items), "every backtest has local evidence")
        q = Queue(Path(tempfile.mkdtemp()))
        for _ in range(2):
            for exp_id, spec, status, ext, ev, note in items:
                q.record_external(exp_id, spec, status, ext, str(ROOT / ev) if not Path(ev).is_absolute() else ev, note)
        self.assertEqual(q.status()["counts"]["done"], 118)
        self.assertEqual(q.verify_results(), [])
        with self.assertRaises(ValueError):
            q.add("X", items[0][1])  # a done QC run cannot be queued again


if __name__ == "__main__":
    unittest.main()
