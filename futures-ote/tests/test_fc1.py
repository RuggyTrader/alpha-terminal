"""FC-1 predictive opportunity study on SYNTHETIC Globex-schedule bars (no market data)."""
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
from amd import ext, ext2, fc, model, unified  # noqa: E402
from test_unified import trend_bars, key  # noqa: E402

EX = model.execution("B")


def segs(b, cut_days=(20, 120, 200)):
    days = ext._days(b["t"], 0, len(b["t"]))
    return [days[i][1] for i in cut_days] + [len(b["t"])]


def run_all(b, mdl, cuts):
    tr, dg = [], {}
    for a, z in zip(cuts, cuts[1:]):
        t1, d1 = fc.run_fc(b, EX, a, z, mdl)
        tr += t1
        for k_, v_ in d1.items():
            dg[k_] = dg.get(k_, 0) + v_
    return tr, dg


@pytest.fixture(scope="module")
def bars():
    return trend_bars(start="2022-06-05 18:00", days=330, seed=5)


def test_features_are_causal(bars):
    days = ext._days(bars["t"], 0, len(bars["t"]))
    d, a, b = days[40]
    rec = [{"d": dd, "rng": 10.0 + i % 3, "lv": -9.0, "orv": 100.0, "c": 18000.0, "ret": 1.0, "nb": 0.0, "ot": 5.0, "cl": 0.5}
           for i, (dd, _, _) in enumerate(days[:40])]
    x = fc.features(bars, a, days[39][2], rec)
    fut = {k: list(v) for k, v in bars.items()}
    for j in range(a + 30, len(fut["t"])):              # everything from the 10:00 bar on is changed
        fut["o"][j] += 50; fut["h"][j] += 80; fut["l"][j] -= 80; fut["c"][j] -= 30; fut["v"][j] *= 3
    assert fc.features(fut, a, days[39][2], rec) == x
    assert len(x) == 16


def test_labels_ranges(bars):
    days = ext._days(bars["t"], 0, len(bars["t"]))
    seen = set()
    for d, a, b in days[25:120]:
        y = fc.labels(bars, a, b, EX, 20.0, 10.0, -5.0, True, True)
        assert 0 <= y["TRD"] <= 1
        assert y["MOVE"] >= -(2 * EX.commission_per_side + 2 * EX.stop_slip_ticks * EX.tick * EX.point_value)
        assert y["NONE"] == 0 and y["NBP"] == 1 and y["OTP"] == 0
        for c in ("PER", "BRK"):
            assert y[c] in (0, 1, None)
            seen.add((c, y[c]))
    assert ("BRK", 0) in seen and ("BRK", 1) in seen


@pytest.mark.parametrize("mdl", fc.MODELS)
def test_walk_forward_and_exact_auc(monkeypatch, bars, mdl):
    monkeypatch.setattr(fc, "MIN_TRAIN", 60)
    fc.STORE.clear()
    seen = []
    real = fc._fit

    def spy(m, lab, X, Y, hist):
        seen.append(len(Y))
        return real(m, lab, X, Y, hist)
    monkeypatch.setattr(fc, "_fit", spy)
    cuts = segs(bars)
    tr, dg = run_all(bars, mdl, cuts)
    st = fc.STORE[f"{mdl}|{EX.name}"]
    first_seg_days = sum(1 for d in st["D"] if d < bars["t"][cuts[1]].date())
    assert dg["oos_days"] == len(st["D"]) - first_seg_days      # nothing predicted in the first segment
    assert seen and max(seen) <= len(st["D"]) - (len(st["D"]) - sum(1 for d in st["D"] if d < bars["t"][cuts[2]].date()))
    for lab in fc.CLF:
        if f"{lab}_n" not in dg:
            continue
        pairs = st["oos"][lab]
        P = [p for p, y in pairs if y]; N = [p for p, y in pairs if not y]
        brute = sum(1.0 if p > q else 0.5 if p == q else 0.0 for p in P for q in N)
        assert abs(dg[f"{lab}_U"] - brute) < 1e-6
        auc, se = fc.exact_auc(dg[f"{lab}_n"], dg[f"{lab}_pos"], dg[f"{lab}_U"])
        assert auc is None or (0 <= auc <= 1 and se > 0)
    for lab in ("RNG", "NB", "OT"):
        assert dg[f"{lab}_n"] > 0 and dg[f"{lab}_sseb"] > 0
    assert dg["sel_NB"] + dg["sel_OT"] + dg["sel_none"] == dg["oos_days"]


def test_selector_trades_are_the_chosen_module_trades(monkeypatch, bars):
    monkeypatch.setattr(fc, "MIN_TRAIN", 60)
    fc.STORE.clear(); unified.STORE.clear()
    cuts = segs(bars)
    tr, dg = run_all(bars, "LIN", cuts)
    assert tr and dg["sel_NB"] and dg["sel_OT"]
    ref = {}
    for m in ("NB", "OT"):
        ref[m] = []
        for a, z in zip(cuts, cuts[1:]):
            ref[m] += unified.run_unified(bars, EX, a, z, m)[0]
    by_day = {}
    for x in tr:
        by_day.setdefault(x.entry_time.date(), []).append(x)
    for d, xs in by_day.items():
        own = {x.meta.get("own") for x in xs}
        assert len(own) == 1
        m = own.pop()
        assert key(xs) == key([y for y in ref[m] if y.entry_time.date() == d])


def test_dispatch():
    assert ext2.parse_x("X:FC:GBM") == {"kind": "fc", "model": "GBM"}
    with pytest.raises(ValueError):
        ext2.parse_x("X:FC:XGB")
