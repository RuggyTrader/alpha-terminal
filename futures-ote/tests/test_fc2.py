"""FC-2A cross-asset store and study on SYNTHETIC Globex-schedule bars (no market data)."""
import datetime as dt
import math
import os
import sys

import pandas as pd
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
from amd import ext, ext2, fc2, model, xa  # noqa: E402
from test_unified import trend_bars  # noqa: E402

EX = model.execution("B")
ONE = pd.Timedelta(minutes=1)


def feed(root, b, expiry="202412", shift=0.0, scale=1.0):
    for k, t in enumerate(b["t"]):
        f = lambda p: p * scale + shift
        xa.xa_bar(root, expiry, t + ONE, f(b["o"][k]), f(b["h"][k]), f(b["l"][k]), f(b["c"][k]), b["v"][k])


@pytest.fixture(autouse=True)
def clean():
    xa.xa_reset()
    xa.XA_ROOTS[:] = ["ES", "RTY", "ZN"]
    fc2.STORE2.clear()
    yield
    xa.xa_reset()


def t(day, hh, mm):
    return dt.datetime(2024, 3, day, hh, mm)


def test_store_checkpoints_stale_and_roll():
    # day 4: contract A heavy; day 5: A and B, B heavy; day 6: A and B -> day 6 uses B (largest volume on day 5)
    for d, rows in ((4, [("A", 100.0)]), (5, [("A", 10.0), ("B", 500.0)]), (6, [("A", 10.0), ("B", 10.0)])):
        for e, v in rows:
            base = 100.0 if e == "A" else 200.0
            for mm in range(571, 961):
                if d == 6 and 593 <= mm <= 600:          # 09:53 .. 10:00 missing on day 6: the 10:00 close is stale
                    continue
                px = base + d + mm / 1000.0
                xa.xa_bar("ES", e, t(d, mm // 60, mm % 60), px, px + 0.5, px - 0.5, px, v)
    assert xa._front("ES", "2024-03-05")[0] == "A"
    assert xa._front("ES", "2024-03-06")[0] == "B"
    r5 = xa.XA["ES"]["2024-03-05"]["A"]
    assert r5["o"] == pytest.approx(100 + 5 + 0.571) and 600 in r5["c"] and 960 in r5["c"]
    assert r5["h"] == pytest.approx(100 + 5 + 0.6 + 0.5)
    assert xa._raw("ES", "2024-03-06") is None             # stale 10:00 close -> no record, never an older price
    on, orr, loc, prd = xa._raw("ES", "2024-03-05")
    assert on == pytest.approx(math.log((105.571) / (104.96)))  # same contract's previous 16:00 close
    assert prd == pytest.approx(math.log(104.96 / 104.571))
    assert xa._raw("ES", "2024-03-04") is None              # no previous session: no roll choice


def test_features_are_causal():
    b = trend_bars(start="2022-06-05 18:00", days=80, seed=7)
    feed("ES", b)
    days = ext._days(b["t"], 0, len(b["t"]))
    d, a, z = days[50]
    ref = [xa.xa_root(r, str(d)) for r in ("ES",)]
    assert None not in ref[0][:2]
    xa.xa_reset(); xa.XA_ROOTS[:] = ["ES"]
    fut = {k: list(v) for k, v in b.items()}
    for j in range(a + 30, len(fut["t"])):                  # everything from the 10:00 bar on changes
        fut["o"][j] += 40; fut["h"][j] += 90; fut["l"][j] -= 90; fut["c"][j] -= 25
    feed("ES", fut)
    assert [xa.xa_root(r, str(d)) for r in ("ES",)] == ref


@pytest.fixture(scope="module")
def bars():
    return trend_bars(start="2022-06-05 18:00", days=330, seed=5)


def segs(b, cut_days=(20, 120, 200)):
    days = ext._days(b["t"], 0, len(b["t"]))
    return [days[i][1] for i in cut_days] + [len(b["t"])]


def run_all(b, mdl, cuts):
    tr, dg = [], {}
    for a, z in zip(cuts, cuts[1:]):
        t1, d1 = fc2.run_fc2(b, EX, a, z, mdl)
        tr += t1
        for k_, v_ in d1.items():
            dg[k_] = dg.get(k_, 0) + v_
    return tr, dg


@pytest.mark.parametrize("mdl", ("LIN", "GBM"))
def test_walk_forward_paired_and_trades(monkeypatch, bars, mdl):
    monkeypatch.setattr(fc2, "MIN_TRAIN", 60)
    feed("ES", trend_bars(start="2022-06-05 18:00", days=330, seed=11))
    feed("RTY", trend_bars(start="2022-06-05 18:00", days=330, seed=12), scale=0.1)
    seen = []
    real = fc2._fit2

    def spy(m, clf, X, Y):
        seen.append((len(X), len(X[0])))
        return real(m, clf, X, Y)
    monkeypatch.setattr(fc2, "_fit2", spy)
    cuts = segs(bars)
    tr, dg = run_all(bars, mdl, cuts)
    st = fc2.STORE2[f"{mdl}|{EX.name}"]
    first = sum(1 for d in st["D"] if d < bars["t"][cuts[1]].date())
    assert dg["oos_days"] == len(st["D"]) - first           # nothing predicted in the first segment
    assert {w for n, w in seen} == {16, 41}                 # M = FC-1 features, X = M + 25 cross-asset
    assert all(n <= len(st["D"]) for n, w in seen)
    for lab in ("RNG", "RET", "R30"):
        assert dg[f"{lab}_n"] > 0
        assert dg[f"{lab}_sd"] == pytest.approx(dg[f"{lab}_Msse"] - dg[f"{lab}_Xsse"], abs=1e-3)
    for lab in fc2.CLF2:
        if f"{lab}_n" in dg:
            assert dg[f"{lab}_sd"] == pytest.approx(dg[f"{lab}_Mll"] - dg[f"{lab}_Xll"], abs=1e-3)
    assert len(tr) == dg.get("tx_n", 0)
    assert sum(x.net for x in tr) == pytest.approx(dg.get("tx_s", 0.0), abs=0.05)
    for x in tr:
        assert ext._mod(x.entry_time) == 600 and x.reason == "EOD"
    assert dg["tl_n"] == dg["oos_days"]
    assert 0 < dg["cov_ES_ok"] <= dg["cov_days"] and dg.get("cov_ZN_raw") == 0


def test_cov_probe_and_dispatch(bars):
    feed("ES", trend_bars(start="2022-06-05 18:00", days=330, seed=11))
    xa.XA_META["missing"].append("DX")
    tr, dg = fc2.run_fc2(bars, EX, segs(bars)[1], len(bars["t"]), "COV")
    assert tr == [] and dg["cov_ES_raw"] > 0 and dg["miss_DX"] == 1 and dg["cov_RTY_raw"] == 0
    assert ext2.parse_x("X:FC2:GBM") == {"kind": "fc2", "model": "GBM"}
    with pytest.raises(ValueError):
        ext2.parse_x("X:FC2:BASE")
