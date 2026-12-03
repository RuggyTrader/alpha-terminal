"""STDV + CVD + PD-array lab (ote_engine/stdv_lab.py): exact levels, TradingView orientation, causality, cloud == local."""
import os
import random
import sys

import pandas as pd
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(os.path.dirname(HERE), "qc"), os.path.dirname(HERE)]

import at_stream as A  # noqa: E402
from ote_engine import stdv_lab as S, locked, replay  # noqa: E402
from ote_engine.rolls import front_schedule, segments  # noqa: E402
from mffu.experiments import execution_for  # noqa: E402
from mffu.instruments import INSTRUMENTS  # noqa: E402
from tests.synthetic_bars import bars as synthetic_bars  # noqa: E402

MNQ = INSTRUMENTS["MNQ"]
EX = execution_for("C2_base", MNQ)


@pytest.fixture(scope="module")
def tb():
    b = A.selftest_bars(12000, seed=11)
    rnd = random.Random(5)
    b["v"] = [float(rnd.randint(1, 400)) for _ in b["c"]]
    b["bv"] = [v * rnd.random() for v in b["v"]]
    b["sv"] = [v - x for v, x in zip(b["v"], b["bv"])]
    b["qb"] = [5.0] * len(b["c"])
    b["qa"] = [5.0] * len(b["c"])
    return b


def test_exact_user_levels_and_tradingview_orientation():
    assert S.LEVELS == (1, 0.5, 0, -1, -1.5, -2, -2.25, -2.5, -3.5, -4, -4.25, -4.5, -4.75)
    assert not set(S.CONTROL) & set(S.LEVELS)
    # drawn low (p1=100) -> high (p2=110): 1 at the first point, 0 at the second, -1 one leg ABOVE the high
    assert S.fib(100, 110, 1) == 100 and S.fib(100, 110, 0) == 110 and S.fib(100, 110, 0.5) == 105
    assert S.fib(100, 110, -1) == 120 and S.fib(100, 110, -2.5) == 135 and S.fib(100, 110, -4.75) == 157.5
    # drawn high -> low: extensions go below the low
    assert S.fib(110, 100, -2) == 80
    assert dict((z[0], z[1:]) for z in S.ZONES)["P"] == (-2, -2.5)


def test_configuration_a_untouched():
    ok, detail = locked.check()
    assert ok, detail


def _cut(b, n):
    return {k: v[:n] for k, v in b.items()}


def test_anchors_and_pd_arrays_are_causal(tb):
    T, O, H, L, C, Aa, PH, PL, MN, SD = S._ctx(tb)
    full = S.anchors(T, O, H, L, C, Aa, PH, PL, S.FAMS, MN)
    cut = 7000
    T2, O2, H2, L2, C2, A2, PH2, PL2, MN2, SD2 = S._ctx(_cut(tb, cut))
    part = S.anchors(T2, O2, H2, L2, C2, A2, PH2, PL2, S.FAMS, MN2)
    assert {k: v for k, v in full.items() if k < cut - 1} == {k: v for k, v in part.items() if k < cut - 1}
    fams = {a["fam"] for v in full.values() for a in v}
    assert {"SW", "SWP", "MSS", "CONS", "OR", "ASIA", "CBDR", "PDR"} <= fams
    for k, v in full.items():
        for a in v:
            assert a["e"] <= k                    # the anchor's end bar is never after the bar that establishes it
    p1, p2 = S.PDT(O, H, L, C, Aa, PH, PL), S.PDT(O2, H2, L2, C2, A2, PH2, PL2)
    for k in range(cut - 1):
        p1.step(k); p2.step(k)
    sig = lambda p: [(z["kind"], z["pol"], z["lo"], z["hi"], z["k"], z["dead"]) for z in p.arr]
    assert sig(p1) == sig(p2) and {z["kind"] for z in p1.arr} >= {"F", "I", "O", "R"}


def test_study_counts_and_truncation(tb):
    w = (tb["t"][0], tb["t"][-1] + pd.Timedelta(minutes=1))
    r = S.study(tb, w, S.FAMS, tb["t"][6000])
    sw = r["SW"]["tr"]
    assert sum(v[0] for v in sw["lv"].values()) > 100 and "P" in sw["zn"]
    for z, v in sw["zn"].items():
        assert v[1] + v[2] <= v[0] and v[3] + v[4] <= v[0]
    assert any(v[6 + 3 * S.FLAGS.index("cv")] for v in sw["zn"].values() if len(v) > 6)   # tick flags present with tick fields
    # events up to the cut do not depend on later bars except for their outcome labels: event counts are identical
    cut = 9000
    wc = (tb["t"][0], tb["t"][cut - S.HZ - 2])
    a1 = S.study(tb, wc, ("SW",), None)
    a2 = S.study(_cut(tb, cut), wc, ("SW",), None)
    assert a1 == a2


@pytest.mark.parametrize("mid", list(S.MODELS))
def test_models_run_causally(tb, mid):
    w = (tb["t"][0], tb["t"][-1] + pd.Timedelta(minutes=1))
    sig = lambda r: [(x.side, x.entry_bar, x.exit_bar, x.entry, x.exit, round(x.net, 6)) for x in r["trades"]]
    full = S.model_run(tb, None, EX, w, dict(model=mid, fam="SW"))
    assert all(x.qty == 1 for x in full["trades"])
    cut = 8000
    part = S.model_run(_cut(tb, cut), None, EX, (tb["t"][0], tb["t"][cut - 1] + pd.Timedelta(minutes=1)), dict(model=mid, fam="SW"))
    done = lambda r: [s for s in sig(r) if s[2] < cut - 2]
    assert done(part) == done(full), mid
    if S.MODELS[mid].get("cvd"):
        nb = {k: v for k, v in tb.items() if k not in ("bv", "sv", "qb", "qa")}
        assert S.model_run(nb, None, EX, w, dict(model=mid, fam="SW"))["trades"] == []   # no genuine tick fields: no trades


def test_cloud_lab_stream_equals_local_reference():
    df = synthetic_bars()
    end = df["time"].max()
    hold = A.holdout_start_for(end)
    segs = segments(front_schedule(df))
    s = A.Stream("MNQ", None, hold, A.make_jobs("lab", "A,STUDY=SW+OR,L6,L2@SWP:C3_conservative", MNQ, None))
    for sym, t, o, h, l, c, v in zip(df.symbol, df.time, df.open, df.high, df.low, df.close, df.volume):
        s.add(sym, t.value, o, h, l, c, v)
    out = s.finish(hold)["runs"]
    assert set(out) == {"A__C2_base", "STUDY=SW+OR", "L6__C2_base", "L2@SWP__C3_conservative"}
    j = S.ModelJob("L6", MNQ)
    for seg in segs:
        b = replay.segment_bars(df, seg, df["time"].min(), hold)
        if b is not None:
            j.segment(b, seg, df["time"].min(), hold, None, None)
    assert j.result(None) == out["L6__C2_base"]
    assert out["STUDY=SW+OR"]["study"]["SW"]["va"]["lv"]
    with pytest.raises(ValueError):
        A.make_jobs("lab", "NOPE", MNQ, None)


def test_lab_holdout_is_sealed():
    from types import SimpleNamespace as N
    cfg = N(DATA_START=(2019, 5, 5), DATA_END="2026-09-01 23:59", HOLDOUT_START="2025-09-01", DEV_RESULTS_SHA256=None,
            RESEARCH_DEV_SHA256=None, RESEARCH_FINALISTS=None, LAB_DEV_SHA256=None, LAB_FINALISTS=())
    assert A.plan("lab", "dev", cfg)["period"] == "dev"
    with pytest.raises(ValueError, match="lab holdout is sealed"):
        A.plan("lab", "holdout", cfg)
