"""PRED-1 mechanics on SYNTHETIC Globex-schedule bars (no market data): causal features, label definition, strict
walk-forward (a segment is never in its own training set), AUC from bins, and dispatch."""
import os
import random
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
from amd import ext2, model, pred  # noqa: E402
from test_on1 import globex_bars  # noqa: E402

pytest.importorskip("sklearn")
EX = model.execution("B")


def bars_v(days=40, seed=3):
    b = globex_bars(days=days, seed=seed)
    rnd = random.Random(seed)
    b["v"] = [float(rnd.randint(1, 50)) for _ in b["c"]]
    return b


def test_features_are_causal_and_labels_defined():
    b = bars_v()
    n = len(b["t"])
    rows = pred.samples(b, 0, n)
    assert rows, "expected samples after 10 warm-up sessions"
    for d, k, x, y, en, e, fr in rows:
        assert en == k + 1 and e <= k + pred.H and len(x) == 15
        assert y == (1 if b["c"][e] > b["o"][en] else 0)
    k0 = rows[len(rows) // 2][1]
    cut = {kk: v[:k0 + 1] for kk, v in b.items()}
    # features of checkpoints at or before k0 do not change when everything after k0 is removed or altered
    b2 = {kk: list(v) for kk, v in b.items()}
    for j in range(k0 + 1, n):
        b2["c"][j] = b2["c"][j] * 1.5; b2["h"][j] = b2["h"][j] * 1.5; b2["v"][j] = 9999.0
    r1 = {r[1]: r[2] for r in rows if r[1] <= k0}
    r2 = {r[1]: r[2] for r in pred.samples(b2, 0, n) if r[1] <= k0}
    assert r1 == r2


def test_walk_forward_never_trains_on_the_segment_it_predicts():
    pred.PSTORE.clear()
    b = bars_v(days=120, seed=9)
    n = len(b["t"])
    cuts = [0, n // 3, 2 * n // 3, n]
    preds = 0
    for a, z in zip(cuts, cuts[1:]):
        before = {kk: list(v["d"]) for kk, v in pred.PSTORE.items()}
        tr, dg = pred.run_pred(b, EX, a, z, "LOGIT")
        seg_days = {r[0] for r in pred.samples(b, a, z)}
        for kk, days in before.items():
            assert not (set(days) & seg_days), "training data must precede the segment"
        preds += dg["oos_n"]
    assert sum(len(v["y"]) for v in pred.PSTORE.values()) > 0


def test_auc_from_bins():
    d = {f"b{i:02d}n": 0 for i in range(pred.NBINS)} | {f"b{i:02d}p": 0 for i in range(pred.NBINS)}
    d["b02n"], d["b02p"] = 100, 0
    d["b17n"], d["b17p"] = 100, 100
    auc, se = pred.auc_from_bins(d)
    assert abs(auc - 1.0) < 1e-12
    d2 = {f"b{i:02d}n": 0 for i in range(pred.NBINS)} | {f"b{i:02d}p": 0 for i in range(pred.NBINS)}
    d2["b10n"], d2["b10p"] = 200, 100
    assert abs(pred.auc_from_bins(d2)[0] - 0.5) < 1e-12


def test_dispatch():
    assert ext2.parse_x("X:PRED:GBM") == {"kind": "pred", "model": "GBM"}
    pred.PSTORE.clear()
    b = bars_v()
    r = ext2.run_x(b, EX, None, ext2.parse_x("X:PRED:BASE"))
    assert "oos_n" in r["diag"]


@pytest.mark.parametrize("m", ["BASE", "MOM", "LOGIT", "GBM"])
def test_prediction_path_runs_and_trades_one_at_a_time(monkeypatch, m):
    monkeypatch.setattr(pred, "MIN_TRAIN", 100)
    pred.PSTORE.clear()
    b = bars_v(days=120, seed=9)
    n = len(b["t"]); cuts = [0, n // 3, 2 * n // 3, n]
    tot, trades = 0, []
    for a, z in zip(cuts, cuts[1:]):
        tr, dg = pred.run_pred(b, EX, a, z, m)
        tot += dg["oos_n"]; trades += tr
        assert sum(dg[f"b{i:02d}n"] for i in range(pred.NBINS)) == dg["oos_n"]
    assert tot > 0
    trades.sort(key=lambda x: x.entry_bar)
    assert all(t2.entry_bar > t1.exit_bar for t1, t2 in zip(trades, trades[1:])), "one position at a time"
