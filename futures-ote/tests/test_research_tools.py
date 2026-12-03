"""Research tools: durable queue, trade loading, shared-account statistics, walk-forward drawdown overlays.
Standard library only (python3 -m unittest discover -s tests -p "test_research_*.py" from futures-ote/).
All trades here are SYNTHETIC test fixtures, not market or strategy results."""
import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from research.account import conservative_drawdown, max_drawdown, prop_rules, shared_account, summarize, week_key, weekly_series
from research.drawdown import OVERLAYS, apply_overlay, consecutive_losses, equity_filter, evaluate, weekly_loss_cap
from research.queue import Queue, spec_hash
from research.trades import Trade, load_trades

UTC = timezone.utc
T0 = datetime(2025, 1, 6, 14, 30, tzinfo=UTC)  # a Monday, 09:30 New York


def tr(name, start, minutes, net, mae=None, direction="long"):
    return Trade(strategy=name, entry=start, exit=start + timedelta(minutes=minutes), net=net, mae=mae, direction=direction)


class QueueTests(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp()); self.q = Queue(self.d)

    def test_lifecycle_and_no_rerun_of_done_spec(self):
        self.q.add("E1", {"a": 1})
        self.assertEqual(self.q.next()["id"], "E1")
        self.q.start("E1")
        res = self.d / "r.json"; res.write_text("{}")
        with self.assertRaises(FileNotFoundError):
            self.q.done("E1", str(self.d / "missing.json"))
        self.q.done("E1", str(res))
        with self.assertRaises(ValueError):
            self.q.add("E2", {"a": 1})  # same spec, already done
        self.assertIsNone(self.q.next())
        self.assertEqual(self.q.verify_results(), [])
        res.write_text('{"changed": true}')
        self.assertEqual(self.q.verify_results(), ["E1"], "a changed result file is detected")

    def test_interrupted_run_is_reported_stale_and_resumable(self):
        self.q.add("E1", {"a": 2}); self.q.start("E1")
        q2 = Queue(self.d)  # a new session
        self.assertEqual(q2.status()["running_or_stale"], ["E1"])
        q2.start("E1")  # explicit resume
        self.assertEqual(len(q2.load()["experiments"]["E1"]["history"]), 2)

    def test_journal_is_append_only_and_ids_never_reused(self):
        self.q.add("E1", {"a": 3}); self.q.fail("E1", "x")
        with self.assertRaises(ValueError):
            self.q.add("E1", {"a": 4})
        lines = (self.d / "journal.jsonl").read_text().strip().split("\n")
        self.assertEqual([json.loads(l)["event"] for l in lines], ["add", "failed"])
        self.q.reject("E1", "rejected on evidence")
        self.assertEqual(self.q.load()["experiments"]["E1"]["status"], "rejected")

    def test_spec_hash_is_order_independent(self):
        self.assertEqual(spec_hash({"a": 1, "b": 2}), spec_hash({"b": 2, "a": 1}))


class TradeLoadingTests(unittest.TestCase):
    def test_requires_columns_and_time_zone(self):
        d = Path(tempfile.mkdtemp())
        (d / "a.csv").write_text("entry_time,exit_time\n2025-01-06T09:30:00-05:00,2025-01-06T10:00:00-05:00\n")
        with self.assertRaises(ValueError):
            load_trades(d / "a.csv")
        (d / "b.csv").write_text("entry_time,exit_time,net_pnl\n2025-01-06T09:30:00,2025-01-06T10:00:00,5\n")
        with self.assertRaises(ValueError):
            load_trades(d / "b.csv")
        (d / "c.csv").write_text("entry_time,exit_time,net_pnl,mae\n2025-01-06T09:30:00-05:00,2025-01-06T10:00:00-05:00,5,-12\n")
        t = load_trades(d / "c.csv", "X")
        self.assertEqual((t[0].net, t[0].mae, t[0].strategy), (5.0, -12.0, "X"))


class AccountTests(unittest.TestCase):
    def test_weeks_include_zero_weeks(self):
        ts = [tr("A", T0, 30, 100), tr("A", T0 + timedelta(days=21), 30, 50)]
        w = weekly_series(ts)
        self.assertEqual(list(w.values()), [100, 0, 0, 50])
        self.assertEqual(summarize(ts)["avg_weekly_net"], 37.5)

    def test_sunday_evening_globex_belongs_to_next_week(self):
        sun = datetime(2025, 1, 12, 23, 30, tzinfo=UTC)  # Sunday 18:30 New York
        self.assertEqual(week_key(sun), week_key(datetime(2025, 1, 13, 15, 0, tzinfo=UTC)))

    def test_drawdown_closed_and_conservative(self):
        self.assertEqual(max_drawdown([100, 50, 120, 20])[0], 100)
        ts = [tr("A", T0, 60, 10, mae=-40), tr("B", T0 + timedelta(minutes=10), 60, -5, mae=-30)]
        # at B's entry both are open: closed 0 + (-40) + (-30) = -70
        self.assertEqual(conservative_drawdown(ts), 70)
        self.assertIsNone(conservative_drawdown([tr("A", T0, 5, 1)]))

    def test_shared_account_combines_and_reports_diversification(self):
        a = [tr("A", T0 + timedelta(days=7 * i), 30, 100 if i % 2 else -80) for i in range(20)]
        b = [tr("B", T0 + timedelta(days=7 * i, hours=2), 30, -80 if i % 2 else 100) for i in range(20)]
        r = shared_account({"A": a, "B": b})
        self.assertEqual(r["combined"]["net"], r["per_strategy"]["A"]["net"] + r["per_strategy"]["B"]["net"])
        self.assertLess(r["weekly_correlation"]["A|B"], -0.9)
        # intra-week ordering can still line up both losses, so the combined drawdown is bounded by the sum, not
        # guaranteed below it
        self.assertLessEqual(r["diversification"]["combined_max_dd"], r["diversification"]["sum_of_individual_max_dd"])
        self.assertLess(abs(r["combined"]["avg_weekly_net"]), abs(r["per_strategy"]["A"]["avg_weekly_net"]) + 30)
        self.assertEqual(r["max_concurrent_contracts"], 1)
        self.assertIn("sample_warning", r["combined"])

    def test_prop_rules_count_breaches_and_reset(self):
        ts = [tr("A", T0 + timedelta(days=i), 10, v) for i, v in enumerate([500, -1000, -1100, 200])]
        r = prop_rules(ts, trailing_dd=2000)
        self.assertEqual(r["resets"], 1)
        self.assertEqual(r["breaches"][0]["reason"], "TRAILING_DD")


class DrawdownTests(unittest.TestCase):
    def test_information_boundary_overlapping_trade_cannot_see_open_result(self):
        a = tr("X", T0, 120, -500)                       # still open when b enters
        b = tr("X", T0 + timedelta(minutes=30), 10, 50)
        kept = apply_overlay([a, b], weekly_loss_cap(300))
        self.assertEqual(len(kept), 2, "b entered before a closed, so a's loss cannot stop it")
        c = tr("X", T0 + timedelta(minutes=200), 10, 50)  # after a closed: the weekly cap applies
        self.assertEqual(len(apply_overlay([a, b, c], weekly_loss_cap(300))), 2)

    def test_consecutive_losses_pause_only_that_day(self):
        ts = [tr("X", T0 + timedelta(hours=h), 10, -10) for h in (0, 1)] + [tr("X", T0 + timedelta(hours=2), 10, 99), tr("X", T0 + timedelta(days=1), 10, 5)]
        kept = apply_overlay(ts, consecutive_losses(2))
        self.assertEqual([t.net for t in kept], [-10, -10, 5])

    def test_equity_filter_sees_skipped_signals(self):
        ts = [tr("X", T0 + timedelta(hours=i), 10, v) for i, v in enumerate([-5, -5, 20, 1])]
        kept = apply_overlay(ts, equity_filter(2))
        # 3rd: last two = -10 -> skip; 4th: last two (incl. the skipped +20) = 15 -> take
        self.assertEqual([t.net for t in kept], [-5, -5, 1])

    def test_walk_forward_selects_on_development_and_reports_all(self):
        ts = []
        for w in range(60):
            base = T0 + timedelta(days=7 * w)
            for k, v in enumerate([-120, -120, -120, 400] if w % 3 == 0 else [60, -40, 50]):
                ts.append(tr("X", base + timedelta(hours=k), 20, v))
        r = evaluate(ts)
        self.assertEqual(set(r["overlays"]), set(OVERLAYS))
        self.assertIn("pass", r["verdict"])
        self.assertLess(r["split"]["development"][1], r["split"]["holdout"][1])


if __name__ == "__main__":
    unittest.main()
