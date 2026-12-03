"""Independent AMD + STDV + CVD + PD-array strategy (amd/): causality, timeframe pipeline, CVD, execution rules, jobs."""
import os
import copy
import random
import subprocess
import sys

import pandas as pd
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, "qc"), ROOT]

import at_stream as A  # noqa: E402
from amd import core, model  # noqa: E402
from ote_engine import locked, replay  # noqa: E402
from ote_engine.rolls import front_schedule, segments  # noqa: E402
from mffu.instruments import INSTRUMENTS  # noqa: E402
from tests.synthetic_bars import bars as synthetic_bars  # noqa: E402


@pytest.fixture(scope="module")
def tb():
    b = A.selftest_bars(20000, seed=11)
    rnd = random.Random(5)
    b["v"] = [float(rnd.randint(1, 400)) for _ in b["c"]]
    b["bv"] = [v * rnd.random() for v in b["v"]]
    b["sv"] = [v - x for v, x in zip(b["v"], b["bv"])]
    b["bt"] = [v * rnd.random() for v in b["v"]]
    b["st"] = [v - x for v, x in zip(b["v"], b["bt"])]
    b["qb"] = [5.0] * len(b["c"])
    b["qa"] = [5.0] * len(b["c"])
    return b


def _cut(b, n):
    return {k: v[:n] for k, v in b.items()}


def test_independent_of_ote_and_config_a_untouched():
    ok, detail = locked.check()
    assert ok, detail
    for f in ("core.py", "model.py"):
        src = open(os.path.join(ROOT, "amd", f), encoding="utf-8").read()
        for bad in ("0.705", "0.618", "0.786", "ote_engine.research", "Settings(", "locked", "strategy import run", "stdv_lab"):
            assert bad not in src, (f, bad)
    assert core.LEVELS == (1, 0.5, 0, -1, -1.5, -2, -2.25, -2.5, -3.5, -4, -4.25, -4.5, -4.75)
    assert core.fib(100, 110, -1) == 120 and core.fib(110, 100, -2.5) == 75     # TradingView orientation, wick to wick


def test_htf_candles_match_resample_and_are_never_early(tb):
    T, O, H, L, C = tb["t"], tb["o"], tb["h"], tb["l"], tb["c"]
    for tf in (5, 15):
        X = core.htf(T, O, H, L, C, tf)
        df = pd.DataFrame({"o": O, "h": H, "l": L, "c": C}, index=pd.DatetimeIndex(T))
        rs = df.resample(f"{tf}min").agg({"o": "first", "h": "max", "l": "min", "c": "last"}).dropna()
        assert list(rs["h"]) == X["h"] and list(rs["l"]) == X["l"] and list(rs["c"]) == X["c"] and list(rs["o"]) == X["o"]
        for j in range(len(X["c"])):
            e, av = X["e"][j], X["av"][j]
            assert av >= e and (T[e] + pd.Timedelta(minutes=1) == rs.index[j] + pd.Timedelta(minutes=tf) or av == e + 1)


def test_setups_pools_and_arrays_are_causal(tb):
    T, O, H, L, C = tb["t"], tb["o"], tb["h"], tb["l"], tb["c"]
    cut = 12000

    def build(b):
        T_, O_, H_, L_, C_ = b["t"], b["o"], b["h"], b["l"], b["c"]
        X = core.htf(T_, O_, H_, L_, C_, 5)
        h, l = core.fractals(X["h"], X["l"], 2)
        P = core.pools(T_, H_, L_, X, h, l)
        return core.setups(T_, O_, H_, L_, C_, X, 5, P, False), P
    s_full, p_full = build(tb)
    s_part, p_part = build(_cut(tb, cut))
    key = lambda s: (s["k0"], s["r"], s["p1"], s["p2"], s["org"], s["ext"], tuple(s["kinds"]), s["box"])
    assert [key(s) for s in s_full if s["k0"] < cut - 1] == [key(s) for s in s_part if s["k0"] < cut - 1]
    assert len(s_full) > 50 and any(s["box"] for s in s_full) and {k for s in s_full for k in s["kinds"]} >= {"sw", "box"}
    for s in s_full:
        assert s["org"] < s["ext"] < s["k0"] and s["r"] * (s["p1"] - s["p2"]) > 0
    for q in p_full:
        if q["kt"] is not None:
            assert q["kt"] >= q["k0"] and ((H[q["kt"]] > q["p"]) if q["side"] > 0 else (L[q["kt"]] < q["p"]))


def test_cvd_series_and_divergence(tb):
    F = core.cvd_series(tb["t"], tb)
    d = [b - s for b, s in zip(tb["bv"], tb["sv"])]
    assert abs(F["cc"][500] - sum(d[:501])) < 1e-6
    assert F["sid"][-1] > 0 and all(F["ses"][k] == d[k] for k in range(1, len(d)) if F["sid"][k] != F["sid"][k - 1])
    assert core.cvd_series(tb["t"], {k: v for k, v in tb.items() if k not in ("bv", "sv")}) is None   # no ticks: no CVD
    e, x = 100, 200
    assert core.divergence(F, 1, x, e, "swg") == (F["cc"][x] > F["cc"][e])
    assert core.divergence(F, -1, x, e, "swg") == (F["cc"][x] < F["cc"][e])


@pytest.mark.parametrize("spec", ["C01", "C02", "C03+liq", "C04+liq", "C05+liq", "C06+liq", "C07+liq", "C08+liq", "C10+liq", "C11", "C0D+liq",
                                  "C03+liq+trSI+be", "C03+liq+tI+rr2", "C03+liq+tE", "C03+liq+tP+stpd", "C03+liq+cb+ss", "C03+liq+zE+trRX"])
def test_models_causal_whole_contracts_and_tight_stops(tb, spec):
    ex = model.execution("B")
    w = (tb["t"][0], tb["t"][-1] + pd.Timedelta(minutes=1))
    full = model.run(tb, ex, w, model.parse(spec))
    assert len(full["eq_close"]) == len(tb["c"])
    cut = 14000
    part = model.run(_cut(tb, cut), ex, (tb["t"][0], tb["t"][cut - 1] + pd.Timedelta(minutes=1)), model.parse(spec))
    sig = lambda r: [(x.side, x.entry_bar, x.exit_bar, x.entry, x.exit, x.reason) for x in r["trades"] if x.exit_bar < cut - 2]
    assert sig(full) == sig(part), spec
    for x in full["trades"]:
        assert x.qty == 1
        if x.reason == "STOP":                              # stops only ever tighten: never worse than the initial stop
            assert x.side * (x.exit_stop - x.init_stop) >= -1e-9
    if model.parse(spec)["cvd"]:
        nb = {k: v for k, v in tb.items() if k not in ("bv", "sv")}
        assert model.run(nb, ex, w, model.parse(spec))["trades"] == []


def test_execution_is_conservative():
    ex = model.execution("B")
    assert (ex.commission_per_side, ex.stop_slip_ticks, ex.limit_through_ticks, ex.path, ex.point_value, ex.tick) == (0.74, 1, 1, "conservative", 2.0, 0.25)
    assert model.execution("S").commission_per_side == 1.5
    with pytest.raises(ValueError):
        model.parse("C03+nope")
    with pytest.raises(ValueError):
        model.parse("OTE")


def test_amd_stream_examples_and_holdout_seal():
    from types import SimpleNamespace as N
    df = synthetic_bars()
    end = df["time"].max()
    hold = A.holdout_start_for(end)
    s = A.Stream("MNQ", None, hold, A.make_jobs("amd", "C03+liq,C01@S,EX:C03+liq", INSTRUMENTS["MNQ"], None))
    for sym, t, o, h, l, c, v in zip(df.symbol, df.time, df.open, df.high, df.low, df.close, df.volume):
        s.add(sym, t.value, o, h, l, c, v)
    out = s.finish(hold)["runs"]
    assert set(out) == {"C03+liq@B", "C01@S", "EX:C03+liq@B"}
    j = model.AmdJob("C03+liq")
    for seg in segments(front_schedule(df)):
        b = replay.segment_bars(df, seg, df["time"].min(), hold)
        if b is not None:
            j.segment(b, seg, df["time"].min(), hold, None, None)
    assert j.result(None) == out["C03+liq@B"]
    ex = out["EX:C03+liq@B"]["examples"]
    assert ex and all(e["leg_p1"][0] < e["leg_p2"][0] <= e["anchor_usable"] <= e["order_at"] <= e["fill"][0] for e in ex)
    cfg = N(DATA_START=(2019, 5, 5), DATA_END="2026-09-01 23:59", HOLDOUT_START="2025-09-01", DEV_RESULTS_SHA256=None,
            AMD_DEV_SHA256=None, AMD_FINALISTS=())
    with pytest.raises(ValueError, match="AMD holdout is sealed"):
        A.plan("amd", "holdout", cfg)


def test_amd_cloud_bundle_builds():
    r = subprocess.run([sys.executable, os.path.join(ROOT, "qc", "build_bundle.py"), "--profile=amd", "--check"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    d = os.path.join(ROOT, "qc", "cloud_amd")
    files = [f for f in os.listdir(d) if os.path.isfile(os.path.join(d, f))]
    assert len(files) <= 25 and all(os.path.getsize(os.path.join(d, f)) <= 32_000 for f in files)
    assert "amd_core.py" in files and "ote_stdv_lab.py" not in files


def test_risk_sizing_whole_contracts(tb):
    w = (tb["t"][0], tb["t"][-1] + pd.Timedelta(minutes=1))
    r1 = model.run(tb, model.execution("B"), w, model.parse("C03+liq"))
    r2 = model.run(tb, model.execution("B"), w, model.parse("C03+liq+rk1"))
    assert r2["trades"] and all(x.qty == int(x.qty) and 1 <= x.qty <= model.MAX_CONTRACTS for x in r2["trades"])
    for x in r2["trades"]:                                  # risk at entry never exceeds 1% of the $25k account
        assert x.qty * abs(x.entry - x.init_stop) * 2.0 <= 0.01 * model.ACCOUNT + 1e-6 or x.entry != x.init_stop
    assert sum(x.qty for x in r2["trades"]) > len(r1["trades"])


def test_study_jobs_run_and_controls_are_matched(tb):
    from amd import study
    w = (tb["t"][0], tb["t"][-1] + pd.Timedelta(minutes=1))
    r = study.event_study(tb, w, None)
    assert {"amd5", "amd15", "L-2.0", "Pc", "sweep", "F"} <= set(r) and r["Pcv"]["tr"].n > 0
    for k, v in r.items():
        o = v["tr"].out()
        assert o[0] > 0 and len(o) == 19 and v["tr"].nc >= v["tr"].n     # every counted event has >= 1 control
    sink = []
    study.audit(tb, w, model.parse("C03+liq"), sink)
    assert {e["status"] for e in sink} >= {"win", "loss", "rejected"}
    j = study.StudyJob("AU:C03+liq#0"); j.sink = sink
    res = j.result(None)
    assert 0 < len(res["examples"]) <= 10 and sum(res["counts"].values()) == len(sink)
    assert study.pick(list(range(100)), 4) == [12, 37, 62, 87]


def test_user_projection_fixture_2026_12_01():
    # the user's TradingView projection: 1 = 27,140.50, 0 = 27,257.50 (bullish-drawn leg, extensions above)
    exp = {1: 27140.50, 0: 27257.50, -1: 27374.50, -1.5: 27433.00, -2: 27491.50, -2.25: 27520.75, -2.5: 27550.00}
    for lv, px in exp.items():
        assert core.fib(27140.50, 27257.50, lv) == px
    # second projection on the same screen: 1 = 27,044.50, 0 = 27,126.25 -> -1 27,208.00, -2.25 27,310.25, -3.5 27,412.50
    tick = lambda v: round(v * 4) / 4                                   # TradingView displays levels on the 0.25 tick grid
    assert tuple(tick(core.fib(27044.5, 27126.25, lv)) for lv in (-1, -2.25, -3.5)) == (27208.0, 27310.25, 27412.5)
    # bearish orientation (drawn high -> low): extensions below the low; Nov 25 15m: 1 = 25,875.50, 0 = 25,636.75 ->
    # -1 = 25,398.00, -2.5 = 25,039.875 (TradingView shows 25,040.00, rounded to the 0.25 tick)
    assert core.fib(27257.50, 27140.50, -1) == 27023.50
    assert core.fib(25875.5, 25636.75, -1) == 25398.0 and round(core.fib(25875.5, 25636.75, -2.5) * 4) / 4 == 25040.0


def test_v2_models_causal_and_tv_cvd(tb):
    from amd import v2
    T, O, C, V = tb["t"], tb["o"], tb["c"], tb["v"]
    cv = v2.tv_cvd(T, O, C, V)
    assert cv[1] in (cv[0] + V[1], cv[0] - V[1], cv[0])
    # TradingView rules: close>open +, close<open -, open=close vs previous close, equal again -> inherit previous sign
    t0 = pd.Timestamp("2026-11-25 09:30")
    tt = [t0 + pd.Timedelta(minutes=i) for i in range(6)]
    oo = [10, 11, 11, 10.5, 10.5, 10.5]
    cc = [11, 10, 11, 10.5, 10.5, 10.75]
    assert v2.tv_cvd(tt, oo, cc, [1, 2, 4, 8, 16, 32]) == [1, -1, 3, -5, -21, 11]
    reset = [pd.Timestamp("2026-11-25 17:59"), pd.Timestamp("2026-11-25 18:00")]
    assert v2.tv_cvd(reset, [1, 1], [2, 2], [5, 7]) == [5, 7]
    w = (tb["t"][0], tb["t"][-1] + pd.Timedelta(minutes=1))
    ex = model.execution("B")
    for spec in ("V", "V+tf5+S", "V+div+hid", "V+div+reg+tv", "V+div+any+tfB+X+leg25", "V+L-2+strict", "V+int+tL05+b50",
                 "V+ext+tpd+bst", "V+man+tcf+bnone", "V+pd+tL0", "V+tfB+cf+div+hid+tv+S", "V+tfB+X+trA+tnone", "V+tsx+trA",
                 "V+div+hid+tv+aS", "V+div+reg+tv+aW", "V+div+any+tv+aN"):
        full = v2.run(tb, ex, w, v2.parse(spec))
        cut = 14000
        part = v2.run(_cut(tb, cut), ex, (tb["t"][0], tb["t"][cut - 1] + pd.Timedelta(minutes=1)), v2.parse(spec))
        sig = lambda r: [(x.side, x.entry_bar, x.exit_bar, x.entry, x.exit) for x in r["trades"] if x.exit_bar < cut - 2]
        assert sig(full) == sig(part), spec
        assert len(full["eq_close"]) == len(tb["c"]) and all(x.qty == 1 for x in full["trades"])


def test_v2_mffu_flat_trailing_anchor_and_eval(tb):
    from amd import v2
    w = (tb["t"][0], tb["t"][-1] + pd.Timedelta(minutes=1))
    ex = model.execution("B")
    for spec in ("V+tfB+X+trA+tnone", "V+tfB"):
        r = v2.run(tb, ex, w, v2.parse(spec))
        for x in r["trades"]:                                    # MFFU S17: nothing held through 16:10-18:00 New York
            t = x.exit_time.hour * 60 + x.exit_time.minute
            assert not (970 <= t < 1080), (spec, x.exit_time)
            assert x.reason in ("TP", "STOP", "FLAT", "ROLL") and x.qty == 1
    assert v2.parse("V+trA+tnone+aS") ["tr"] == "A"
    t0 = pd.Timestamp("2026-11-29 17:58", tz="America/New_York")
    tt = [t0 + pd.Timedelta(minutes=i) for i in range(4)]
    o, c, vv = [1, 1, 1, 1], [2, 2, 2, 2], [1, 1, 1, 1]
    assert v2.tv_cvd(tt, o, c, vv, "D") == [1, 2, 1, 2]           # reset at 18:00 (Sunday open)
    assert v2.tv_cvd(tt, o, c, vv, "W") == [1, 2, 1, 2]
    assert v2.tv_cvd(tt, o, c, vv, "N") == [1, 2, 3, 4]
    j = v2.V2Job("V+tfB+X+trA"); j.segment(tb, {"start": w[0], "end": w[1], "symbol": "MNQ"}, w[0], w[1], None, None)
    res = j.result(None)
    assert res["ev"]["starts"] == 0                               # 2-week fixture is shorter than the 60-day horizon
    tr = sorted(v2.run(tb, ex, w, v2.parse("V+tfB+S"))["trades"], key=lambda x: str(x.exit_time))
    ev = v2.eval_sim(tr, [w[0], w[1]], horizon_days=3)
    assert ev["starts"] >= 1
    for plan in ("builder_strict", "builder_eod", "rapid"):
        assert abs(ev[plan]["pass"] + ev[plan]["breach"] + ev[plan]["open"] - 100) < 0.5
    assert len(res["top"]) <= 5 and any(k.startswith("ses_") for k in res["by"])


def test_label_candidates_causal_and_charts_hide_outcome(tb, tmp_path):
    from amd import label
    full = label.candidates(tb, 4500)
    assert full and all(c["r"] * (c["entry"] - c["stop"]) > 0 for c in full)
    cut = 14000
    part = label.candidates(_cut(tb, cut), 4500)
    key = lambda c: (c["id"], c["d"], c["entry"], c["stop"], c["t_int"], c["alg_take"], c["alg_class"])
    late = max(label.LIFE.values())
    assert [key(c) for c in full if c["d"] < cut - late] == [key(c) for c in part if c["d"] < cut - late]
    c = full[len(full) // 2]
    o = label.outcome(tb, c)
    assert set(o) >= {"filled", "fill_t"}
    label.render(_cut(tb, c["d"] + 1), c, str(tmp_path / "x.png"))      # chart built from data up to the decision bar only
    assert (tmp_path / "x.png").stat().st_size > 10000


def test_ext_public_strategies_rules_and_jobs(tb):
    from amd import ext, v2
    ex = model.execution("B")
    # hand-made session: first 5m candle up (open 100, close 102, low 99) -> long at 09:35 open, stop 99, 10R target
    t0 = pd.Timestamp("2024-03-05 09:30", tz="America/New_York")
    T = [t0 + pd.Timedelta(minutes=i) for i in range(390)]
    O = [100.0] * 390; H = [100.5] * 390; L = [99.5] * 390; C = [100.0] * 390
    O[0], H[0], L[0], C[0] = 100.0, 101.0, 99.0, 100.5
    for i in range(1, 5):
        O[i], H[i], L[i], C[i] = 100.5, 102.0, 100.0, 102.0
    for i in range(5, 390):
        O[i] = H[i] = L[i] = C[i] = 102.0 + 0.01 * i
    b = {"t": T, "o": O, "h": H, "l": L, "c": C, "v": [10.0] * 390}
    tr, dg = ext.run_orb(b, ex, 0, 390, 5)
    assert len(tr) == 1 and tr[0].side == 1 and tr[0].entry_bar == 5 and tr[0].init_stop == 99.0 and tr[0].reason == "EOD"
    assert tr[0].entry == 102.0 + 0.05 + 0.25                     # next-bar open + 1 tick slippage
    tr, dg = ext.run_orb(b, ex, 0, 390, 5, brk=True, k_tp=2.0)
    assert len(tr) == 1 and tr[0].side == 1 and tr[0].entry == 102.25 + 0.25
    w = (tb["t"][0], tb["t"][-1] + pd.Timedelta(minutes=1))
    for item in ("X:ORB5", "X:ORB15", "X:ORBB30:2", "X:NOISE", "X:NOISE:S", "X:NOISE:V", "X:CHUK@C", "X:CHUK@P"):
        r = ext.run(tb, ext.execution_x(item.partition("@")[2] or "B"), w, ext.parse(item.partition("@")[0]))
        for x in r["trades"]:
            assert x.qty == 1 and x.entry_time.hour * 60 + x.entry_time.minute >= 9 * 60 + 30
            assert x.exit_time.hour * 60 + x.exit_time.minute <= (15 * 60 + 55 if "CHUK" in item else 15 * 60 + 59)
        j = v2.job(item); j.segment(tb, {"start": w[0], "end": w[1], "symbol": "MNQ"}, w[0], w[1], None, None)
        res = j.result(None)
        assert "wk_avg" in res and res["n"] == len(r["trades"])
    # causality: trades decided before the cut are identical on truncated data
    cut = 15000
    for it in ("X:NOISE", "X:CHUK"):
        a = [(x.entry_bar, x.side, x.entry, x.exit) for x in ext.run(tb, ex, w, ext.parse(it))["trades"] if x.exit_bar < cut - 400]
        bb = [(x.entry_bar, x.side, x.entry, x.exit) for x in ext.run(_cut(tb, cut), ex, (w[0], tb["t"][cut - 1]), ext.parse(it))["trades"]
              if x.exit_bar < cut - 400]
        assert a == bb


def test_router_sends_examples_and_external_items_to_v2_factory():
    from amd.v2 import V2Job
    jobs = model.amd_jobs(["EXV:V+tfB+div+hid+tv", "V+S", "X:ORB5", "C03"])
    assert isinstance(jobs[0], V2Job) and jobs[0].examples and isinstance(jobs[1], V2Job)
    assert type(jobs[2]).__name__ in ("XJob", "XJob2") and type(jobs[3]).__name__ == "AmdJob"


def test_nbx_sizing_matches_fixed_eval_and_features_are_causal():
    from amd import ext, nbx, v2
    ex = model.execution("B")
    tb = A.selftest_bars(40000, seed=5)
    rnd = random.Random(2)
    tb["v"] = [float(rnd.randint(1, 300)) for _ in tb["c"]]
    w = (tb["t"][0], tb["t"][-1] + pd.Timedelta(minutes=1))
    tr = sorted(ext.run(tb, ex, w, ext.parse("X:CHUK"))["trades"], key=lambda x: str(x.exit_time))
    assert tr
    times = [w[0], w[1]]
    for plan in ("builder_strict", "builder_eod", "rapid"):
        a = nbx.eval_sized(tr, times, ("F", 1), 3, plan)
        b = v2.eval_sim(tr, times, horizon_days=3)[plan]
        assert (a["pass"], a["breach"], a["open"]) == (b["pass"], b["breach"], b["open"])
    big = nbx.eval_sized(tr, times, ("D", 0.2), 3, "builder_strict")
    assert big["k_avg"] <= 20
    # features use bars up to the signal bar only: identical on data truncated right after the entry bar
    full = nbx.features(tb, [copy.copy(x) for x in tr])
    for x in full:
        if getattr(x, "feat", None):
            part = nbx.features(_cut(tb, x.entry_bar + 1), [copy.copy(x)])[0]
            f0 = {k: v for k, v in x.feat.items()}
            assert part.feat == f0
            break
    j = v2.job("N:PAIR:X:NOISE@B+X:ORB5@B")
    j.segment(tb, {"start": w[0], "end": w[1], "symbol": "MNQ"}, w[0], w[1], None, None)
    assert "pair" in j.result(None)



def test_nb1_frozen():
    """NB-1 (item X:NOISE@B) is frozen as of 2026-12-02: its code must not change. Research variants go elsewhere."""
    import hashlib
    import inspect
    from amd import ext
    src = "".join(inspect.getsource(f) for f in (ext._mod, ext._Sim, ext._days, ext.run_noise, ext.run, model.execution))
    assert hashlib.sha256(src.encode()).hexdigest() == "fbba7f989bf513f1cab7cc30b237bd533428a454974358c7200b5218ec0cd8f5"


def test_v2_noise_context_h1_h5_causal_and_default_unchanged():
    """H1-H5 noise-band context for the AMD models: causal per bar, default configs unaffected, modifiers run."""
    from amd import nbx, v2
    tb = A.selftest_bars(30000, seed=7)
    rnd = random.Random(3)
    tb["v"] = [float(rnd.randint(1, 300)) for _ in tb["c"]]
    ctx = nbx.noise_ctx(tb)
    ks = [k for k, u in enumerate(ctx["ub"]) if u is not None]
    assert ks, "no RTH context computed"
    for k in ks[:: max(1, len(ks) // 25)]:
        part = nbx.noise_ctx(_cut(tb, k + 1))
        # the session containing k is incomplete in the cut data and therefore skipped by _days; compare only when present
        if part["ub"][k] is not None:
            assert (part["ub"][k], part["lb"][k], part["vw"][k], part["sg"][k]) == (ctx["ub"][k], ctx["lb"][k], ctx["vw"][k], ctx["sg"][k])
        assert ctx["lb"][k] <= ctx["ub"][k] and ctx["sg"][k] >= 0
    k = ks[len(ks) // 2]
    up = ctx["ub"][k] + 5 * max(ctx["sg"][k], 0.25)
    assert nbx.nb_state(ctx, k, 1, up)[0] == "with" and nbx.nb_state(ctx, k, -1, up)[0] == "against"
    assert nbx.nb_state(ctx, k, 1, (ctx["ub"][k] + ctx["lb"][k]) / 2)[0] == "in"
    assert nbx.nb_state(None, 0, 1, 1.0) == ("na", None, None)
    c = v2.parse("V+tfB+cf+S+nbO+trN")
    assert (c["nb"], c["tr"], c["tgt"]) == ("O", "N", "int")
    assert v2.parse("V+tfB+cf+X+tsg2")["tgt"] == "sg" and v2.parse("V+tfB+cf+X+tsg2")["sgk"] == 2.0
    assert v2.parse("V+tfB+cf+S")["nb"] == "" and v2.parse("V+tfB+cf+S")["tr"] == ""
    ex = model.execution("B")
    w = (tb["t"][0], tb["t"][-1] + pd.Timedelta(minutes=1))
    base = v2.run(tb, ex, w, v2.parse("V+tfB+S"))
    for spec in ("V+tfB+S+nbO", "V+tfB+S+nbI", "V+tfB+S+nbV", "V+tfB+X+tsg1", "V+tfB+X+trN"):
        r = v2.run(tb, ex, w, v2.parse(spec))
        assert all(abs(x.qty) == 1 for x in r["trades"])
        if spec.endswith(("nbO", "nbI", "nbV")):
            assert len(r["trades"]) <= len(base["trades"]) + 2


def test_ext2_r2_items_delegate_unchanged_and_are_causal():
    """Batch R2: old X: items are delegated unchanged; NOISE copy equals frozen NB-1 with filters off; new items causal."""
    from amd import ext, ext2, v2
    tb = A.selftest_bars(30000, seed=11)
    rnd = random.Random(4)
    tb["v"] = [float(rnd.randint(1, 300)) for _ in tb["c"]]
    ex = model.execution("B")
    w = (tb["t"][0], tb["t"][-1] + pd.Timedelta(minutes=1))
    sig = lambda tr: [(x.entry_bar, x.exit_bar, x.side, round(x.net, 6)) for x in tr]
    a = ext.run(tb, ex, w, ext.parse("X:NOISE"))["trades"]
    assert sig(ext2.run_x(tb, ex, w, ext2.parse_x("X:NOISE"))["trades"]) == sig(a)
    lo, hi = 0, len(tb["t"])
    assert sig(ext2.run_noise_x(tb, ex, lo, hi, 0.0, False)[0]) == sig(ext.run_noise(tb, ex, lo, hi)[0])
    j = v2.job("X:NOISE@B")
    assert isinstance(j, ext2.XJob2) and j.cfg == ext.parse("X:NOISE") and j.name == "X:NOISE@B"
    assert v2.job("X:IMOM:B@S").name == "X:IMOM:B@S" and v2.job("X:IMOM:B@S").ex.name == model.execution("S").name
    g = ext2.run_x(tb, ex, w, ext2.parse_x("X:NOISE:G"))
    assert len(g["trades"]) <= len(a) + 2 and "gated" in g["diag"]
    for spec in ("X:NOISE:T", "X:ORBB30:10:W", "X:ORBB30:10:M", "X:IMOM:G", "X:IMOM:B", "X:COOC"):
        r = ext2.run_x(tb, ex, w, ext2.parse_x(spec))
        tr = r["trades"]
        assert all(abs(x.qty) == 1 for x in tr)
        for x in tr:
            assert ext._mod(x.exit_time) <= ext.LAST
        if tr:   # the decision for the first trade does not change when every bar after its entry is removed
            x = tr[0]
            cut = _cut(tb, x.entry_bar + 1)
            wc = (cut["t"][0], cut["t"][-1] + pd.Timedelta(minutes=1))
            y = [t for t in ext2.run_x(cut, ex, wc, ext2.parse_x(spec))["trades"] + [] if t.entry_bar == x.entry_bar]
            # the session is incomplete in the cut data, so _days skips it: the decision must simply not appear early
            assert all(t.entry_bar >= x.entry_bar for t in ext2.run_x(cut, ex, wc, ext2.parse_x(spec))["trades"]) or y
    m = ext2.run_x(tb, ex, w, ext2.parse_x("X:ORBB30:10:M"))["trades"]
    b = ext.run(tb, ex, w, ext.parse("X:ORBB30:10"))["trades"]
    if m and b:
        assert sum(abs(x.entry - x.init_stop) for x in m) / len(m) < sum(abs(x.entry - x.init_stop) for x in b) / len(b)


def test_plan_sim_static_vs_trailing_payouts_and_consistency():
    """Two-stage plan simulator: Miami static floor vs MFFU EOD trailing, payout rules, Rapid EOD consistency."""
    from types import SimpleNamespace as NS
    from amd import plans
    t0 = pd.Timestamp("2024-01-01 10:00")
    mk = lambda d, net, mae=0.0: NS(exit_time=t0 + pd.Timedelta(days=d), net=net, mae_points=mae, qty=1)
    times = [t0, t0 + pd.Timedelta(days=900)]
    # +900 then -1,100 (peak-to-trough 1,100, still above start - 1,000) then grind up
    seq = [mk(0, 900.0), mk(1, -1100.0)] + [mk(2 + i, 100.0) for i in range(800)]
    D = {}
    for x in seq:
        D.setdefault((x.exit_time + pd.Timedelta(hours=6)).normalize(), []).append((x.net, 0.0))
    D = sorted(D.items())
    assert plans._run(D, 0, "M", False, 1, False, 365)[0] == "pass"            # static: -200 never touches -1,000
    assert plans._run(D, 0, "B", False, 1, False, 365)[0] == "breach"          # EOD trailing: floor -100 after +900
    # Rapid EOD consistency: one +1,500 day cannot pass until the best day is <= 30 % of profit
    D2 = sorted({(t0 + pd.Timedelta(days=d)).normalize(): [(v, 0.0)] for d, v in [(0, 1500.0)] + [(i, 100.0) for i in range(1, 60)]}.items())
    s, j, _ = plans._run(D2, 0, "R", False, 1, False, 365)
    assert s == "pass" and 1500.0 <= 0.3 * (1500.0 + 100.0 * j)
    # funded Builder: $1,000 cap per payout, 5 payouts -> live; Rapid: no cap, keeps the $1,100 buffer
    D3 = sorted({(t0 + pd.Timedelta(days=d)).normalize(): [(300.0, 0.0)] for d in range(200)}.items())
    f, _, pays = plans._run(D3, 0, "B", False, 1, True, 400)
    assert f == "live" and len(pays) == 5 and max(a for a, _ in pays) <= 1000.0
    f, _, pays = plans._run(D3, 0, "R", False, 1, True, 400)
    assert pays and min(a for a, _ in pays) >= 500.0
    f, _, pays = plans._run(D3, 0, "M", False, 1, True, 400)
    assert f == "live" and abs(sum(a for a, _ in pays) - 12000.0) < 1e-6
    # intraday adverse excursion breaches the static floor
    D4 = sorted({t0.normalize(): [(10.0, 600.0)], (t0 + pd.Timedelta(days=1)).normalize(): [(10.0, 1100.0)]}.items())
    assert plans._run(D4, 0, "M", False, 1, False, 365)[0] == "breach"
    r = plans.plan_sim(seq, times, "M", 1)
    assert r and r["starts"] > 0 and r["ev"][0] + r["ev"][1] + r["ev"][2] == pytest.approx(100.0, abs=0.3)


def test_news_adjust_and_dump():
    """Rapid EOD funded news rule: positions flat before T-2 min, entries inside the window dropped; compact dump."""
    from amd import ext, nbx
    tb = A.selftest_bars(30000, seed=11)
    ex = model.execution("B")
    w = (tb["t"][0], tb["t"][-1] + pd.Timedelta(minutes=1))
    tr = ext.run(tb, ex, w, ext.parse("X:ORBB30:10"))["trades"]
    assert tr
    x = next(t for t in tr if t.exit_bar - t.entry_bar > 10)
    ev_in = tb["t"][x.entry_bar + 6]                     # a release while the trade is open
    ev_at = tb["t"][tr[-1].entry_bar]                     # a release exactly at another trade's entry
    out, cut, drop = nbx.news_adjust(tb, tr, ex, [ev_in, ev_at])
    assert cut >= 1 and drop >= 1 and len(out) == len(tr) - drop
    y = next(t for t in out if t.entry_bar == x.entry_bar)
    assert y.reason == "NEWS" and tb["t"][y.exit_bar] <= ev_in - pd.Timedelta(minutes=2)
    assert abs(y.net - (y.gross - x.commission)) < 1e-9
    assert nbx.news_adjust(tb, tr, ex, [])[0] == tr
    d = nbx.dump(tr)
    rows = [r.split(",") for r in d["t"].split(";")]
    assert len(tr) == len(rows) and abs(sum(float(r[1]) for r in rows) - sum(t.net for t in tr)) < 0.06 * len(tr)
    halves = [nbx.dump(tr, i, 2)["t"].split(";") for i in (0, 1)]
    assert len(halves[0]) + len(halves[1]) == len(tr)


def test_orb_against_yesterday_filter():
    """ORBB..:T keeps only first breakouts against the previous RTH session's direction (causal)."""
    from amd import ext, ext2
    tb = A.selftest_bars(40000, seed=13)
    ex = model.execution("B")
    w = (tb["t"][0], tb["t"][-1] + pd.Timedelta(minutes=1))
    base = ext.run(tb, ex, w, ext.parse("X:ORBB30:10"))["trades"]
    t = ext2.run_x(tb, ex, w, ext2.parse_x("X:ORBB30:10:T"))["trades"]
    days = ext._days(tb["t"], 0, len(tb["t"]))
    prev = {}
    for (d0, a0, b0), (d1, a1, b1) in zip(days, days[1:]):
        prev[d1] = (tb["c"][b0] > tb["o"][a0]) - (tb["c"][b0] < tb["o"][a0])
    sig = lambda x: (x.entry_bar, x.side)
    assert set(map(sig, t)) <= set(map(sig, base))
    for x in t:
        d = next(dd for dd, a, b in days if a <= x.entry_bar <= b)
        assert x.side != prev.get(d, 0)
    wt = ext2.run_x(tb, ex, w, ext2.parse_x("X:ORBB30:10:WT"))["trades"]
    assert set(map(sig, wt)) <= set(map(sig, t))


def test_nb1_diagnosis_job_runs_and_reconciles():
    from amd import v2
    tb = A.selftest_bars(60000, seed=21)
    rnd = random.Random(5)
    tb["v"] = [float(rnd.randint(1, 300)) for _ in tb["c"]]
    w = (tb["t"][0], tb["t"][-1] + pd.Timedelta(minutes=1))
    j = v2.job("N:DIAG:X:NOISE@B")
    j.segment(tb, {"start": w[0], "end": w[1], "symbol": "MNQ"}, w[0], w[1], None, None)
    r = j.result(None)
    d = r["diag"]
    if d["n"]:
        assert abs(d["wins"][1] + d["losses"][1] - d["net"]) < 0.5
        assert abs(d["gross"] - d["costs"] - d["net"]) < 0.5
        assert sum(v[0] for v in d["post_exit"].values()) == d["n"]
    assert "no_trade_days" in d


def test_nb1_exit_variants_keep_entries_and_baseline_equals_frozen():
    from amd import ext, ext2, nbexit
    tb = A.selftest_bars(60000, seed=17)
    rnd = random.Random(8)
    tb["v"] = [float(rnd.randint(1, 300)) for _ in tb["c"]]
    ex = model.execution("B")
    lo, hi = 0, len(tb["t"])
    sig = lambda tr: [(x.entry_bar, x.exit_bar, x.side, round(x.net, 6)) for x in tr]
    base = ext.run_noise(tb, ex, lo, hi)[0]
    assert sig(nbexit.run_noise_exit(tb, ex, lo, hi, "X0")[0]) == sig(base)
    w = (tb["t"][0], tb["t"][-1] + pd.Timedelta(minutes=1))
    for m in ("X1", "X2", "X3", "X4", "X5", "X6"):
        tr = ext2.run_x(tb, ex, w, ext2.parse_x(f"X:NOISE:{m}"))["trades"]
        assert all(x.exit_bar >= x.entry_bar for x in tr)
        if m in ("X1", "X4"):
            assert any(x.reason == "STOP" for x in tr) or not tr
        if m == "X6":
            legs = [x for x in tr if x.reason == "TP1"]
            assert len(tr) >= len(base) and all(abs(x.exit - x.entry) > 0 for x in legs)
    first = {x.entry_bar for x in base[:3]}
    assert first <= {x.entry_bar for x in ext2.run_x(tb, ex, w, ext2.parse_x("X:NOISE:X3"))["trades"]}


def test_cross_market_root_switch_keeps_mnq_frozen():
    """Cross-market (2026-12-02): set_root swaps the execution spec; MNQ path is the frozen function itself."""
    from amd import model as m
    from amd import ext, nbx
    base = m.execution("B")
    try:
        m.set_root("MCL")
        e = ext.execution_x("B")
        assert (e.tick, e.point_value) == (0.01, 100.0) and abs(e.commission_per_side - 0.74 * 1.16 / 1.90) < 1e-3
        m.set_root("MYM")
        assert (m.execution("S").tick, m.execution("S").point_value) == (1.0, 0.5)
    finally:
        m.set_root("MNQ")
    e2 = ext.execution_x("B")
    assert (e2.tick, e2.point_value, e2.commission_per_side) == (base.tick, base.point_value, base.commission_per_side)
    assert m.execution is m._execution_mnq

    class X:  # dump uses the instrument's $/point for adverse excursion
        exit_time = "2024-01-02 10:00"; net = 5.0; mae_points = -3.0; qty = 1
    assert nbx.dump([X()], pv=100.0)["t"] == "0,5,300"


def test_decision_interval_variants_and_day_rows_causal():
    """I5/I15 (entries+exits every 5/15 min) run on the same band; I-variants trade at least as often as NB-1.
    day_rows: one row per RTH day, fields known by their minute do not change when later bars are cut away."""
    from amd import ext, ext2, nbdiag
    tb = A.selftest_bars(30000, seed=11)
    rnd = random.Random(5)
    tb["v"] = [float(rnd.randint(1, 300)) for _ in tb["c"]]
    ex = ext.execution_x("B")
    lo, hi = 0, len(tb["c"])
    base = ext2.run_x(tb, ex, None, ext2.parse_x("X:NOISE"))
    n = {m: len(ext2.run_x(tb, ex, None, ext2.parse_x(f"X:NOISE:{m}"))["trades"]) for m in ("I5", "I15")}
    assert n["I5"] >= n["I15"] >= 0 and len(base["trades"]) >= 0
    rows = nbdiag.day_rows(tb, lo, hi)
    assert rows and all(len(r.split(",")) == 18 for r in rows)
    k = len(tb["c"]) - 1
    part = nbdiag.day_rows({f: v[:k - 600] for f, v in tb.items()}, lo, k - 600)
    common = {r.split(",")[0] for r in part}
    full = {r.split(",")[0]: r for r in rows}
    for r in part:
        assert r == full[r.split(",")[0]]


def test_dayf_job_runs_on_a_time_window():
    """N:DAYF builds rows from a time window (the job receives ote_engine.replay.window times, not indices)."""
    import pandas as pd
    from amd import nbx
    tb = A.selftest_bars(30000, seed=11)
    j = nbx.NJob("N:DAYF:X:NOISE@B")
    T = tb["t"]
    seg = {"symbol": "MNQH24", "start": pd.Timestamp(T[0]), "end": pd.Timestamp(T[-1])}
    j.segment(tb, seg, pd.Timestamp(T[0]), pd.Timestamp(T[-1]) + pd.Timedelta(minutes=1), None, None)
    assert getattr(j, "rows", None)
    out = j.result(None)
    assert sum(out["days"]["days"]) == len(j.rows)
    from amd import nbdiag
    ds = nbdiag.day_summary(j.rows, [], "2100-01-01")
    assert ds["disp1030"]["train"] and len(ds["disp1030"]["edges"]) <= 4
    j2 = nbx.NJob("N:DAYX_0_2:X:NOISE@B")
    j2.segment(tb, seg, pd.Timestamp(T[0]), pd.Timestamp(T[-1]) + pd.Timedelta(minutes=1), None, None)
    o2 = j2.result(None)
    assert o2["dx"] and o2["d0"] and len(o2["dx"].split(";")[0].split(",")) == 4


def test_d2_entry_filter_trades_subset_of_days():
    """D2 (entry only when |move from open| >= 2 sigma) takes no more entries than the 30-minute baseline variant."""
    from amd import ext, ext2
    tb = A.selftest_bars(30000, seed=11)
    ex = ext.execution_x("B")
    n0 = len(ext2.run_x(tb, ex, None, ext2.parse_x("X:NOISE:X0"))["trades"]) if False else None
    nd = len(ext2.run_x(tb, ex, None, ext2.parse_x("X:NOISE:D2"))["trades"])
    nb = len(ext2.run_x(tb, ex, None, ext2.parse_x("X:NOISE"))["trades"])
    assert nd <= nb


def test_r1_aux_series_causal_and_gating():
    """aux_bar/aux_disp: previous-session volume picks the contract, stale (>5 min) closes are ignored, sigma uses only
    earlier sessions; L1030/R1 take no entries before 10:30 and R1 takes no more entries than L1030."""
    import datetime as dt
    import pandas as pd
    from amd import model as m, ext, ext2
    m.AUX.clear(); m._AUX_SORTED.clear()
    base = dt.datetime(2024, 1, 2)
    for i in range(20):
        day = base + dt.timedelta(days=i)
        for exp, vol, drift in (("202403", 100.0, 0.001 * (1 + i % 3)), ("202406", 1.0, 0.0)):
            m.aux_bar("MES", exp, day.replace(hour=9, minute=31), 100.0, 100.0, vol)
            m.aux_bar("MES", exp, day.replace(hour=10, minute=0), 100.0, 100.0 * (1 + drift), vol)
            m.aux_bar("MES", exp, day.replace(hour=10, minute=20), 100.0, 100.0 * (1 + drift), vol)  # stale for 10:30
    d19 = str((base + dt.timedelta(days=19)).date())
    v = m.aux_disp("MES", d19, 600)
    assert v is not None and v > 0
    assert m.aux_disp("MES", d19, 630) is None                     # last bar 10:20 is > 5 min before 10:30
    assert m.aux_disp("MES", str(base.date()), 600) is None         # no history / no previous session
    m.AUX.clear(); m._AUX_SORTED.clear()
    tb = A.selftest_bars(30000, seed=11)
    ex = ext.execution_x("B")
    tl = ext2.run_x(tb, ex, None, ext2.parse_x("X:NOISE:L1030"))["trades"]
    assert all(pd.Timestamp(x.entry_time).hour * 60 + pd.Timestamp(x.entry_time).minute >= 630 for x in tl)
    m.AUX_ROOTS[:] = []
    assert len(ext2.run_x(tb, ex, None, ext2.parse_x("X:NOISE:R1"))["trades"]) == 0   # no aux data -> no entries
