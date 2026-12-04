"""EV-1 event study (amd/ev.py): calendar, reaction sign, entry / exit bars and gross, controls, export format.
Synthetic bars only."""
import datetime as dt

import pandas as pd

from amd import ev
from tests.test_unified import trend_bars, ET


def bars_from(rows):
    t = [pd.Timestamp(x[0], tz=ET) for x in rows]
    return {"t": t, "o": [x[1] for x in rows], "c": [x[2] for x in rows], "h": [max(x[1], x[2]) for x in rows],
            "l": [min(x[1], x[2]) for x in rows], "v": [1.0] * len(rows)}


def day_bars(d, f):
    """Bars 08:00..15:59 of date d, open = f(minute), close = f(minute + 1)."""
    rows, t = [], dt.datetime.combine(d, dt.time(8, 0))
    while t.hour * 60 + t.minute <= ev.EV_LAST:
        m = t.hour * 60 + t.minute
        rows.append((t, f(m), f(m + 1)))
        t += dt.timedelta(minutes=1)
    return rows


def test_calendar_types_and_window():
    c = ev.ev_calendar()
    w = [x for x in c if dt.datetime(2019, 5, 7) <= x[0] < dt.datetime(2025, 9, 1)]
    kinds = {t for _, t in w}
    assert kinds == {"C", "E", "F", "M"}
    assert all((t.hour, t.minute) in ((8, 30), (14, 0)) for t, k in w if k in ("C", "E", "M"))
    assert len(w) == len({t for t, _ in w})


def test_trade_continuation_gross_and_horizons():
    d = dt.date(2024, 3, 12)
    f = lambda m: 100.0 + 0.25 * max(0, m - (8 * 60 + 30))          # flat before 08:30, then +1 tick per minute
    b = bars_from(day_bars(d, f))
    T = ev._naive_bars(b["t"])
    side, g = ev.ev_trade(T, b["o"], b["c"], 0, len(T), dt.datetime(2024, 3, 12, 8, 30))
    assert side == 1
    assert g["H30"] == 30 * 0.25 * 2.0                                  # open 08:35 -> open 09:05
    assert g["H120"] == 120 * 0.25 * 2.0
    assert g["EOD"] == (f(ev.EV_LAST + 1) - f(8 * 60 + 35)) * 2.0       # 15:59 close
    b2 = bars_from(day_bars(d, lambda m: 200.0 - 0.25 * max(0, m - 840)))  # 14:00 event, falling
    T2 = ev._naive_bars(b2["t"])
    side, g = ev.ev_trade(T2, b2["o"], b2["c"], 0, len(T2), dt.datetime(2024, 3, 12, 14, 0))
    assert side == -1 and g["H30"] == 30 * 0.25 * 2.0
    assert g["H120"] == g["EOD"]                                        # capped at the 15:59 close


def test_missing_bars_and_flat_reaction():
    d = dt.date(2024, 3, 12)
    rows = [r for r in day_bars(d, lambda m: 100.0 + 0.25 * m) if r[0].time() != dt.time(8, 34)]
    b = bars_from(rows)
    T = ev._naive_bars(b["t"])
    assert ev.ev_trade(T, b["o"], b["c"], 0, len(T), dt.datetime(2024, 3, 12, 8, 30)) is None
    b = bars_from(day_bars(d, lambda m: 100.0))
    T = ev._naive_bars(b["t"])
    assert ev.ev_trade(T, b["o"], b["c"], 0, len(T), dt.datetime(2024, 3, 12, 8, 30)) == (0, None)


def test_job_rows_and_controls_on_random_walk():
    b = trend_bars(start="2024-02-25 18:00", days=40, seed=3)
    j = ev.EVJob("EV:EV1")
    seg = {"start": b["t"][0], "end": b["t"][-1], "symbol": "MNQH24"}
    j.segment(b, seg, b["t"][0], b["t"][-1], None, None)
    r = j.result(None)
    assert r["n"] > 0 and r["n"] + r["diag"]["flat_r0"] + r["diag"]["missing_bars"] == r["diag"]["events_in_window"]
    rows = r["rows"].split(";")
    assert all(len(x.split(",")) == 6 and x.split(",")[0] in "CEFM" and x.split(",")[2] in ("1", "-1") for x in rows)
    assert set(k.split("|")[0] for k in r["ctl"]) == {"0830", "1400"}
    assert all(v[0] > 0 for v in r["ctl"].values())


def test_unknown_job_refused():
    try:
        ev.EVJob("EV:X")
    except ValueError:
        return
    assert False


def test_evaluator_round_trip_on_random_walk():
    from research.ev1_eval import verdict, events
    b = trend_bars(start="2022-09-25 18:00", days=120, seed=4)
    j = ev.EVJob("EV:EV1")
    j.segment(b, {"start": b["t"][0], "end": b["t"][-1], "symbol": "X"}, b["t"][0], b["t"][-1], None, None)
    r = j.result(None)
    evs = events(r)
    assert [(t, ty, s) for t, ty, s, _ in evs] == [(t, ty, s) for t, ty, s, _ in sorted(j.rows)]
    v = verdict(r)
    assert v["n_events"] == r["n"] and v["verdict"].startswith("FAILED")
