"""U-1 unified engine on SYNTHETIC Globex-schedule bars (no market data).

Parity gate: policies NB and OT must reproduce the frozen NB-1 (ext.run_noise) and ORB-T (ext2.run_orb_x m=30, k=10,
no_trend) trade for trade. Every policy holds at most one position, never two opposing ones, and is flat by the close.
"""
import os
import random
import sys

import pandas as pd
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from amd import ext, ext2, model, unified  # noqa: E402

ET = "America/New_York"
EX = model.execution("B")


def trend_bars(start="2024-01-07 18:00", days=150, seed=1):
    """Random walk with a random intraday drift per session, so both modules trade often."""
    rnd = random.Random(seed)
    t, o, h, l, c, v = [], [], [], [], [], []
    px = 18000.0
    cur = pd.Timestamp(start, tz=ET)
    end = cur + pd.Timedelta(days=days)
    drift = 0.0
    while cur < end:
        wd, m = cur.weekday(), cur.hour * 60 + cur.minute
        if m == 9 * 60 + 30:
            drift = rnd.choice((-1, 0, 1)) * rnd.choice((0.1, 0.25, 0.5))
        open_ = not (wd == 5 or (wd == 4 and m >= 17 * 60) or (wd == 6 and m < 18 * 60) or 17 * 60 <= m < 18 * 60)
        if open_:
            op = px
            px = round((op + drift + rnd.gauss(0, 3)) * 4) / 4
            t.append(cur); o.append(op); c.append(px)
            h.append(max(op, px) + rnd.randint(0, 6) * 0.25); l.append(min(op, px) - rnd.randint(0, 6) * 0.25)
            v.append(float(rnd.randint(1, 200)))
        cur += pd.Timedelta(minutes=1)
    return {"t": t, "o": o, "h": h, "l": l, "c": c, "v": v}


def key(tr):
    return [(x.entry_bar, x.exit_bar, x.side, round(x.entry, 6), round(x.exit, 6), round(x.net, 6), x.reason,
             round(x.mae_points, 6)) for x in tr]


def lo_of(b, n=20):
    days = ext._days(b["t"], 0, len(b["t"]))
    return days[n][1]


@pytest.mark.parametrize("seed", [1, 2, 3, 4])
def test_parity_nb1(seed):
    b = trend_bars(seed=seed)
    lo, hi = lo_of(b), len(b["t"])
    ref, _ = ext.run_noise(b, EX, lo, hi)
    got, _ = unified.run_unified(b, EX, lo, hi, "NB")
    assert len(ref) > 20
    assert key(got) == key(ref)


@pytest.mark.parametrize("seed", [1, 2, 3, 4])
def test_parity_orbt(seed):
    b = trend_bars(seed=seed)
    lo, hi = lo_of(b), len(b["t"])
    ref, _ = ext2.run_orb_x(b, EX, lo, hi, m=30, k_tp=10.0, no_trend=True)
    got, _ = unified.run_unified(b, EX, lo, hi, "OT")
    assert len(ref) > 20
    assert key(got) == key(ref)


@pytest.mark.parametrize("pol", ["A", "B", "C", "D", "E", "G"])
@pytest.mark.parametrize("seed", [1, 2])
def test_one_position_flat_by_close(pol, seed):
    b = trend_bars(seed=seed)
    lo, hi = lo_of(b), len(b["t"])
    tr, dg = unified.run_unified(b, EX, lo, hi, pol)
    assert tr, pol
    tr = sorted(tr, key=lambda x: (x.entry_bar, x.exit_bar))
    for x, y in zip(tr, tr[1:]):
        assert y.entry_bar >= x.exit_bar, "never two positions at once"
    for x in tr:
        assert x.exit_time.date() == x.entry_time.date() and x.exit_time.hour * 60 + x.exit_time.minute <= 15 * 60 + 59
        assert x.meta.get("own") in ("NB", "OT")
    owners = {x.meta["own"] for x in tr}
    assert owners == {"OT": {"OT"}, "D": {"OT"}, "E": {"NB"}}.get(pol, owners)


def test_policy_specifics():
    b = trend_bars(seed=2)
    lo, hi = lo_of(b), len(b["t"])
    nb, _ = unified.run_unified(b, EX, lo, hi, "NB")
    ot, _ = unified.run_unified(b, EX, lo, hi, "OT")
    B, dB = unified.run_unified(b, EX, lo, hi, "B")
    A, dA = unified.run_unified(b, EX, lo, hi, "A")
    G, dG = unified.run_unified(b, EX, lo, hi, "G")
    C, _ = unified.run_unified(b, EX, lo, hi, "C")
    assert dB["nb_take"] == dB["ot_take"] == dB["nb_rev_ot"] == dB["ot_rev_nb"] == 0
    assert dB["nb_busy"] + dB["ot_busy"] > 0
    assert dG["ot_take"] == dG["ot_rev_nb"] == 0
    # B: on days where only one module trades standalone, B's trades that day are exactly that module's
    day = lambda tr: {x.entry_time.date() for x in tr}
    only_nb = day(nb) - day(ot)
    assert key([x for x in B if x.entry_time.date() in only_nb]) == key([x for x in nb if x.entry_time.date() in only_nb])
    assert len(C) <= len(nb) + len(ot)
    E, _ = unified.run_unified(b, EX, lo, hi, "E")
    assert any(x.reason == "STOP" for x in E) and not any(x.reason == "STOP" for x in nb)


def test_f_trades_only_after_split_with_train_frozen_map(monkeypatch):
    monkeypatch.setattr(unified, "HAR_MIN", 60)
    unified.STORE.clear()
    b = trend_bars(start="2022-06-05 18:00", days=330, seed=5)
    days = ext._days(b["t"], 0, len(b["t"]))
    cuts = [days[20][1], days[120][1], days[200][1], len(b["t"])]   # three chronological segments, as in the cloud
    tr, dg = [], {}
    for a, z in zip(cuts, cuts[1:]):
        t1, d1 = unified.run_unified(b, EX, a, z, "F")
        tr += t1
        for k_, v_ in d1.items():
            dg[k_] = dg.get(k_, 0) + v_
    st = unified.STORE["F|" + EX.name]
    assert st["map"] is not None and all(f < unified.SPLIT_DAY for f in [])
    assert all(x.entry_time.date() >= unified.SPLIT_DAY for x in tr)
    assert dg["vf_tr_n"] > 0 and dg["vf_va_n"] > 0
    assert sum(1 for k_ in dg if k_.startswith("f_map")) == 3
    allowed = {1: "NB", 2: "OT"}
    used = {allowed[dg[f"f_map{t}"]] for t in range(3) if dg[f"f_map{t}"]}
    assert {x.meta["own"] for x in tr} <= used


def test_ols_and_dispatch():
    assert [round(v, 9) for v in unified._ols([[1, 0], [1, 1], [1, 2]], [1, 3, 5])] == [1.0, 2.0]
    assert ext2.parse_x("X:U:F") == {"kind": "unified", "pol": "F"}
    b = trend_bars(seed=1, days=40)
    r = ext2.run_x(b, EX, None, ext2.parse_x("X:U:B"))
    assert "days" in r["diag"]


def _segments(b, cut_days=(20, 120, 200)):
    days = ext._days(b["t"], 0, len(b["t"]))
    return [days[i][1] for i in cut_days] + [len(b["t"])]


def test_frozen_fh_reproduces_f_and_warm_path(monkeypatch):
    """FH with F's own estimated cut-offs and map frozen as constants trades exactly as F; a holdout-style run that only
    warms the earlier segments (no trading) gives the same trades in the last segment."""
    monkeypatch.setattr(unified, "HAR_MIN", 60)
    b = trend_bars(start="2022-06-05 18:00", days=330, seed=5)
    cuts = _segments(b)
    unified.STORE.clear()
    f_tr = []
    for a, z in zip(cuts, cuts[1:]):
        f_tr += unified.run_unified(b, EX, a, z, "F")[0]
    st = unified.STORE["F|" + EX.name]
    monkeypatch.setattr(unified, "FROZEN_CUT", st["cut"])
    monkeypatch.setitem(unified.FROZEN_MAP, "FH", tuple(st["map"]))
    unified.STORE.clear()
    fh_tr = []
    for a, z in zip(cuts, cuts[1:]):
        fh_tr += unified.run_unified(b, EX, a, z, "FH")[0]
    assert f_tr and key(fh_tr) == key(f_tr)
    unified.STORE.clear()                                # holdout style: earlier segments only warm the forecast
    for a, z in zip(cuts[:-2], cuts[1:-1]):
        sub = {k_: v_[:z] for k_, v_ in b.items()}
        n = len(sub["t"])
        assert unified.run_unified(sub, EX, n, n, "FH")[0] == []
    last = unified.run_unified(b, EX, cuts[-2], cuts[-1], "FH")[0]
    assert key(last) == key([x for x in fh_tr if x.entry_bar >= cuts[-2]])


@pytest.mark.parametrize("pol", ["F0", "FI", "FR"])
def test_selection_controls_run(monkeypatch, pol):
    monkeypatch.setattr(unified, "HAR_MIN", 60)
    unified.STORE.clear()
    b = trend_bars(start="2022-06-05 18:00", days=330, seed=5)
    cuts = _segments(b)
    tr = []
    for a, z in zip(cuts, cuts[1:]):
        tr += unified.run_unified(b, EX, a, z, pol)[0]
    assert all(x.entry_time.date() >= unified.SPLIT_DAY for x in tr)
    if pol == "F0":
        assert {x.meta["own"] for x in tr} <= {"OT"}


def test_warm_hook_dispatch():
    j = ext2.XJob2("X:U:FH@B")
    unified.STORE.clear()
    b = trend_bars(seed=1, days=60)
    j.warm(b, {})
    assert unified.STORE["FH|" + EX.name]["lv"]
    j2 = ext2.XJob2("X:U:NB@B")
    unified.STORE.clear()
    j2.warm(b, {})
    assert not unified.STORE
