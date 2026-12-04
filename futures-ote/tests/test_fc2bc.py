"""FC-2B forecast target and FC-2C calibrated no-trade on SYNTHETIC Globex-schedule bars (no market data)."""
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
from amd import ext, ext2, fc2b, fc2c, model, unified  # noqa: E402
from test_unified import trend_bars, key  # noqa: E402

EX = model.execution("B")


@pytest.fixture(scope="module")
def bars():
    return trend_bars(start="2022-06-05 18:00", days=420, seed=5)


def segs(b, cut_days=(20, 150, 230)):
    days = ext._days(b["t"], 0, len(b["t"]))
    return [days[i][1] for i in cut_days] + [len(b["t"])]


def run_all(fn, b, var, cuts):
    tr, dg = [], {}
    for a, z in zip(cuts, cuts[1:]):
        t1, d1 = fn(b, EX, a, z, var)
        tr += t1
        for k_, v_ in d1.items():
            dg[k_] = dg.get(k_, 0) + v_
    return tr, dg


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    fc2c.STORE3.clear()
    unified.STORE.clear()
    monkeypatch.setattr(fc2c, "MIN_TRAIN3", 80)


def test_fc2b_parity_with_frozen_orb_t(bars):
    cuts = segs(bars)
    tr, dg = run_all(fc2b.run_fc2b, bars, "OT", cuts)
    ref = []
    for a, z in zip(cuts, cuts[1:]):
        ref += ext2.run_orb_x(bars, EX, a, z, m=30, k_tp=10.0, no_trend=True)[0]
    assert tr and key(tr) == key(ref)
    assert dg["pred_days"] > 0 and abs(dg["pd_s"]) < 1e-6 and dg["tgt_f"] == 0


def test_fc2b_forecast_target_changes_only_exits(bars):
    cuts = segs(bars)
    ref, _ = run_all(fc2b.run_fc2b, bars, "OT", cuts)
    fc2c.STORE3.clear()
    tr, dg = run_all(fc2b.run_fc2b, bars, "OTF", cuts)
    assert dg["tgt_f"] > 0
    assert [(x.entry_bar, x.side, x.entry, x.init_stop) for x in tr] == [(x.entry_bar, x.side, x.entry, x.init_stop) for x in ref]
    tps = sum(1 for x in tr if x.reason == "TP")              # tp_hit counts forecast days only
    assert dg["tp_hit"] <= tps and tps > sum(1 for x in ref if x.reason == "TP")
    assert dg["pd_s"] == pytest.approx(sum(x.net for x in tr) - sum(x.net for x in ref), abs=0.05)


def test_fc2c_base_is_nb1_and_skips_are_ineligible_days(bars):
    cuts = segs(bars)
    tr, dg = run_all(fc2c.run_fc2c, bars, "BASE", cuts)
    ref = []
    for a, z in zip(cuts, cuts[1:]):
        ref += unified.run_unified(bars, EX, a, z, "NB")[0]
    assert tr and key(tr) == key(ref)
    assert dg["skip"] == 0 and dg["pred_days"] > 0 and dg["n"] == dg["pred_days"]
    assert 0 <= dg["skip_ca"] <= dg["pred_days"]
    by_day = {}
    for x in ref:
        by_day.setdefault(x.entry_time.date(), []).append(x)
    for var in ("CA", "RAND", "VOL"):
        fc2c.STORE3.clear()
        t2, d2 = run_all(fc2c.run_fc2c, bars, var, cuts)
        days2 = {x.entry_time.date() for x in t2}
        assert days2 <= set(by_day)                       # skipping only removes NB-1 days, never adds trades
        for d in days2:
            assert key([x for x in t2 if x.entry_time.date() == d]) == key(by_day[d])
        lost = sum(sum(x.net for x in v) for d, v in by_day.items() if d not in days2 and d >= bars["t"][cuts[1]].date())
        assert d2.get("nbd_s", 0.0) == pytest.approx(-lost, abs=0.05)
        assert d2["skip_ca"] == dg["skip_ca"]             # the CA decision is the same model in every variant
        assert d2["wk_act"] <= d2["wk_seg"]


def test_calib_threshold_and_rate():
    import random
    rnd = random.Random(3)
    X = [[rnd.gauss(0, 1) for _ in range(16)] for _ in range(400)]
    Y = [1 if x[0] + rnd.gauss(0, 1) > 0 else 0 for x in X]
    NB = [(-20.0 if y else 30.0) for y in Y]
    f = fc2c.calib(X, Y, NB)
    assert f["ps"] == pytest.approx(30 / 50) and 0 <= f["q"] <= 1
    assert f["f"]([3.0] + [0] * 15) > f["f"]([-3.0] + [0] * 15)
    assert fc2c.calib(X, [1] * 400, NB) is None


def test_dispatch():
    assert ext2.parse_x("X:FC2C:CA") == {"kind": "fc2c", "model": "CA"}
    assert ext2.parse_x("X:FC2B:OTF") == {"kind": "fc2b", "model": "OTF"}
    with pytest.raises(ValueError):
        ext2.parse_x("X:FC2C:XX")
