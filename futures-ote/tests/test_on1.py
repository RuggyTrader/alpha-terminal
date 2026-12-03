"""ON-1 overnight drift (pre-registered: research/prereg/ON-1-OVERNIGHT-DRIFT.md). SYNTHETIC bars on the CME Globex
schedule; no market data. Checks entry/exit times, weekend and holiday skips, the C filter's information boundary,
causality, costs, and that the frozen NB-1 / ORB-T paths are untouched."""
import os
import random
import sys

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from amd import ext, ext2, model  # noqa: E402

ET = "America/New_York"


def globex_bars(start="2024-03-03", days=21, seed=5, holiday=None):
    """1-minute bars Sun 18:00 -> Fri 17:00 New York with the daily 17:00-18:00 halt; optional full holiday date."""
    rnd = random.Random(seed)
    t, o, h, l, c = [], [], [], [], []
    px = 18000.0
    cur = pd.Timestamp(f"{start} 18:00", tz=ET)
    end = cur + pd.Timedelta(days=days)
    while cur < end:
        wd, m = cur.weekday(), cur.hour * 60 + cur.minute
        open_ = not (wd == 5 or (wd == 4 and m >= 17 * 60) or (wd == 6 and m < 18 * 60) or 17 * 60 <= m < 18 * 60)
        if holiday is not None and cur.date() == pd.Timestamp(holiday).date():
            open_ = False
        if open_:
            op = px
            px = op + rnd.choice((-2, -1, 0, 1, 2)) * 0.25 * rnd.choice((1, 2, 4))
            t.append(cur); o.append(op); c.append(px)
            h.append(max(op, px) + rnd.randint(0, 4) * 0.25); l.append(min(op, px) - rnd.randint(0, 4) * 0.25)
        cur += pd.Timedelta(minutes=1)
    return {"t": t, "o": o, "h": h, "l": l, "c": c}


EX = model.execution("B")


def _run(b, v):
    return ext2.run_overnight(b, EX, 0, len(b["t"]), v)


def test_entry_exit_times_and_weekends():
    b = globex_bars()
    tr, dg = _run(b, "A")
    assert tr and dg["nights"] == len(tr)
    for x in tr:
        assert (x.entry_time.hour, x.entry_time.minute) == (18, 0)
        assert (x.exit_time.hour, x.exit_time.minute) == (8, 25)
        assert (x.exit_time.date() - x.entry_time.date()).days == 1
        assert x.entry_time.weekday() in (6, 0, 1, 2, 3)    # Sunday-Thursday evenings only
        assert x.side == 1 and x.reason == "TIME"
    tb, _ = _run(b, "B")
    assert all((x.exit_time.hour, x.exit_time.minute) == (4, 0) for x in tb) and len(tb) == len(tr)


def test_costs_and_mae():
    tr, _ = _run(globex_bars(), "A")
    x = tr[0]
    assert abs(x.commission - 2 * 0.74) < 1e-9
    assert abs(x.net - (x.gross - x.commission)) < 1e-9
    assert x.mae_points >= 0


def test_holiday_gap_is_skipped_not_held():
    b = globex_bars(holiday="2024-03-13")  # a Wednesday with no trading at all
    tr, dg = _run(b, "A")
    assert dg["skipped_gap"] >= 1
    assert all((x.exit_time.date() - x.entry_time.date()).days == 1 for x in tr)


def test_c_filter_uses_only_the_finished_session_and_is_a_subset_of_a():
    b = globex_bars()
    a, _ = _run(b, "A")
    cc, dg = _run(b, "C")
    assert dg["skipped_filter"] > 0 and 0 < len(cc) < len(a)
    ea = {x.entry_time for x in a}
    assert all(x.entry_time in ea for x in cc)
    rth = {d: (s, e) for d, s, e in ext._days(b["t"], 0, len(b["t"]))}
    for x in cc:
        s, e = rth[x.entry_time.date()]
        assert b["c"][e] < b["o"][s] and b["t"][e] < x.entry_time


def test_causal_future_bars_do_not_change_earlier_trades():
    b = globex_bars()
    full, _ = _run(b, "A")
    cut = {k: v[: len(v) * 2 // 3] for k, v in b.items()}
    part, _ = _run(cut, "A")
    sig = lambda ts: [(x.entry_time, x.exit_time, round(x.net, 6)) for x in ts]
    assert sig(part) == sig(full)[: len(part)]


def test_parse_and_dispatch_leave_frozen_items_alone():
    assert ext2.parse_x("X:ON:A") == {"kind": "overnight", "variant": "A"}
    assert ext2.parse_x("X:ORBB30:10:T")["nt"] is True
    b = globex_bars()
    r = ext2.run_x(b, EX, None, ext2.parse_x("X:ON:C"))
    assert len(r["trades"]) == len(_run(b, "C")[0])
