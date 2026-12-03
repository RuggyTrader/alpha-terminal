"""OTE improvement research (ote_engine/research.py): Configuration A untouched, no look-ahead, cloud == local.

All data here is SYNTHETIC (tests/synthetic_bars.py and at_stream.selftest_bars).
"""
import os
import sys

import pandas as pd
import pytest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "qc"))

import at_stream as A  # noqa: E402
from ote_engine import locked, replay, research  # noqa: E402
from ote_engine.rolls import front_schedule, segments  # noqa: E402
from ote_engine.strategy import Settings, run  # noqa: E402
from mffu.experiments import execution_for  # noqa: E402
from mffu.instruments import MNQ  # noqa: E402
from mffu.calendar import NewsCalendar  # noqa: E402
from tests.synthetic_bars import bars as synthetic_bars  # noqa: E402

EX = execution_for("C2_base", MNQ)


def sig(r):
    return [(x.side, x.entry_bar, x.exit_bar, round(x.entry, 6), round(x.exit, 6), round(x.net, 6), x.reason) for x in r["trades"]]


@pytest.fixture(scope="module")
def bars():
    import random
    b = A.selftest_bars(6000, seed=11)
    rnd = random.Random(5)
    b["v"] = [float(rnd.randint(1, 400)) for _ in b["c"]]      # synthetic volume for the round-3 features
    return b


def test_configuration_a_still_locked_and_variant_a_is_plain():
    ok, detail = locked.check()
    assert ok, detail
    st, ext = research.variant("A")
    assert ext is None and st == Settings()


def test_neutral_ext_changes_nothing(bars):
    base = run(bars, Settings(), EX)
    neutral = run(bars, Settings(), EX, ext=research.Ext())
    assert sig(base) == sig(neutral) and len(base["trades"]) > 20


def test_every_variant_runs_and_filters_only_remove_orders(bars):
    base = run(bars, Settings(), EX)
    for vid in research.IDS:
        st, ext = research.variant(vid)
        r = run(bars, st, EX, ext=ext)
        assert all(x.qty == 1 for x in r["trades"])
        if ext is not None and ext.entry_ratio == 0.705 and not ext.tp_r and st == Settings():
            assert len(r["trades"]) <= len(base["trades"]), vid


@pytest.mark.parametrize("vid", ["CB1", "LS2", "MS1", "DP1", "PD3", "SE1", "EQ1", "RR4", "SD1", "SD3", "SD4", "SD7", "SD8", "OE1", "OE2", "OE3", "OE4", "M2", "M3E", "M4E"])
def test_no_lookahead_truncation_invariance(bars, vid):
    st, ext = research.variant(vid)
    full = run(bars, st, EX, ext=ext)
    cut = 3500
    part = run({k: v[:cut] for k, v in bars.items()}, st, EX, ext=ext)
    done = [s for s in sig(full) if s[2] < cut - 1]
    assert [s for s in sig(part) if s[2] < cut - 1] == done


def test_cloud_research_stream_equals_local_reference():
    df = synthetic_bars()
    end = df["time"].max()
    hold = A.holdout_start_for(end)
    segs = segments(front_schedule(df))
    s = A.Stream("MNQ", None, hold, A.make_jobs("research", "A,CB1,EQ1:C3_conservative", MNQ, NewsCalendar.official("union")))
    for sym, t, o, h, l, c, v in zip(df.symbol, df.time, df.open, df.high, df.low, df.close, df.volume):
        s.add(sym, t.value, o, h, l, c, v)
    out = s.finish(hold)["runs"]
    for vid, sc in (("A", "C2_base"), ("CB1", "C2_base"), ("EQ1", "C3_conservative")):
        st, ext = research.variant(vid)
        res, times = replay.run_period(df, segs, df["time"].min(), hold, st, execution_for(sc, MNQ), ext=ext)
        assert out[f"{vid}__{sc}"] == research.summary(res, times), vid


def test_research_holdout_is_sealed():
    from types import SimpleNamespace as N
    cfg = N(DATA_START=(2019, 5, 5), DATA_END="2026-11-27 16:59", HOLDOUT_START="2025-11-27", DEV_RESULTS_SHA256=None,
            RESEARCH_DEV_SHA256=None, RESEARCH_FINALISTS=None)
    assert A.plan("research", "dev", cfg)["period"] == "dev"
    with pytest.raises(ValueError, match="research holdout is sealed"):
        A.plan("research", "holdout", cfg)
    with pytest.raises(ValueError, match="unknown research job"):
        A.make_jobs("research", "NOPE", MNQ, None)


def test_round3_features_fire_and_are_causal(bars):
    from ote_engine.research import feats
    base = run(bars, Settings(), EX)
    seen = {}
    for vid in ["SD1", "SD3", "SD4", "OE1", "OE2", "OE3", "OE4"]:
        st, ext = research.variant(vid)
        r = run(bars, st, EX, ext=ext)
        seen[vid] = (len(r["trades"]), r["diag"].get("ext_refused_bars", 0))
        assert 0 < len(r["trades"]) <= len(base["trades"]) and seen[vid][1] > 0, (vid, seen[vid])
    full = feats({"C": bars["c"], "H": bars["h"], "L": bars["l"], "V": bars["v"], "t": bars["t"]})
    cut = {k: v[:3000] for k, v in bars.items()}
    part = feats({"C": cut["c"], "H": cut["h"], "L": cut["l"], "V": cut["v"], "t": cut["t"]})
    for key in full:
        assert part[key] == full[key][:3000], key


def test_tick_orderflow_features_fire_are_causal_and_stream_carries_them(bars):
    import random
    rnd = random.Random(9)
    b = dict(bars)
    b["bv"] = [v * rnd.random() for v in b["v"]]
    b["sv"] = [v - x for v, x in zip(b["v"], b["bv"])]
    b["qb"] = [float(rnd.randint(1, 30)) for _ in b["c"]]
    b["qa"] = [float(rnd.randint(1, 30)) for _ in b["c"]]
    base = run(b, Settings(), EX)
    for vid in ["TF1", "TF2", "TF3", "TF4", "TF5", "M3T"]:
        st, ext = research.variant(vid)
        r = run(b, st, EX, ext=ext)
        assert 0 < len(r["trades"]) <= len(base["trades"]) and r["diag"].get("ext_refused_bars", 0) > 0, vid
        cut = 3500
        part = run({k: v[:cut] for k, v in b.items()}, st, EX, ext=ext)
        assert [s for s in sig(part) if s[2] < cut - 1] == [s for s in sig(r) if s[2] < cut - 1], vid
    # without tick fields every TF filter refuses (never silently falls back to candle estimates)
    st, ext = research.variant("TF1")
    assert run(bars, st, EX, ext=ext)["trades"] == []
    # the stream carries the extra per-minute fields through to the engine unchanged
    df = synthetic_bars()
    end = df["time"].max(); hold = A.holdout_start_for(end)
    s = A.Stream("MNQ", None, hold, A.make_jobs("research", "TF1", MNQ, None), extra=("bv", "sv", "uv", "qb", "qa", "nt"))
    for sym, t, o, h, l, c, v in zip(df.symbol, df.time, df.open, df.high, df.low, df.close, df.volume):
        s.add(sym, t.value, o, h, l, c, v, {"bv": v * 0.6, "sv": v * 0.4, "uv": 0.0, "qb": 5.0, "qa": 4.0, "nt": 3.0})
    out = s.finish(hold)["runs"]["TF1__C2_base"]
    assert out["refused"] >= 0 and out["n"] > 0


def _tick_bars(bars, seed=9):
    import random
    rnd = random.Random(seed)
    b = dict(bars)
    b["bv"] = [v * rnd.random() for v in b["v"]]
    b["sv"] = [v - x for v, x in zip(b["v"], b["bv"])]
    b["qb"] = [float(rnd.randint(1, 30)) for _ in b["c"]]
    b["qa"] = [float(rnd.randint(1, 30)) for _ in b["c"]]
    return b


@pytest.mark.parametrize("vid", ["TF7", "TF8", "TF9", "TF10", "TF11", "OFX1", "OFX2", "OFX3", "OFX1R"])
def test_round5_runs_causally_and_needs_tick_fields(bars, vid):
    b = _tick_bars(bars)
    st, ext = research.variant(vid)
    w = (b["t"][0], b["t"][-1] + pd.Timedelta(minutes=1))
    from ote_engine.replay import run_segment, PeriodAccumulator
    seg = {"symbol": "MNQH24", "start": w[0], "end": w[1]}
    acc = PeriodAccumulator()
    r = run_segment(b, seg, w[0], w[1], st, EX, None, acc, ext=ext)
    assert len(r["trades"]) > 0 or (vid == "TF11" and r["diag"].get("ext_refused_bars", 0) > 0), vid   # synthetic walk: 1.5-ATR bodies are rare
    assert all(x.qty == 1 for x in r["trades"])
    cut = 3500
    bc = {k: v[:cut] for k, v in b.items()}
    wc = (bc["t"][0], bc["t"][-1] + pd.Timedelta(minutes=1))
    r2 = run_segment(bc, {"symbol": "MNQH24", "start": wc[0], "end": wc[1]}, wc[0], wc[1], st, EX, None, PeriodAccumulator(), ext=ext)
    done = lambda rr: [s for s in sig(rr) if s[2] < cut - 2]
    assert done(r2) == done(r), vid
    nb = run_segment(bars, seg, w[0], w[1], st, EX, None, PeriodAccumulator(), ext=ext)   # no tick fields: no trades
    assert nb["trades"] == [], vid
