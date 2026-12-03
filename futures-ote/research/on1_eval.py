"""ON-1 verdict (pre-registered: research/prereg/ON-1-OVERNIGHT-DRIFT.md @ 41c4238). Applies the frozen selection and
acceptance to the QuantConnect run summaries saved by the import step. Standard library only.

  python3 -m research.on1_eval results/on1/dev_B.json results/on1/dev_S.json [--hold results/on1/hold_B.json]
      [--portfolio results/on1/portfolio.json]
"""
from __future__ import annotations

import argparse
import json
import sys

VARIANTS = ("A", "B", "C")


def select(dev_b: dict):
    """Highest TRAIN weekly average at cost B among variants with >= 100 train trades (validation not used)."""
    rows = []
    for v in VARIANTS:
        r = dev_b.get(f"X:ON:{v}@B")
        if r and r["split"]["train"]["n"] >= 100:
            rows.append((r["split"]["train"]["wk_avg"], v))
    return max(rows)[1] if rows else None


def verdict(dev_b: dict, dev_s: dict, hold_b: dict = None, portfolio: dict = None) -> dict:
    v = select(dev_b)
    out = {"selected": v, "selection_rule": "highest train weekly average @B, >= 100 train trades"}
    if v is None:
        out["verdict"] = "FAILED: no variant with >= 100 train trades"
        return out
    r, s = dev_b[f"X:ON:{v}@B"], dev_s.get(f"X:ON:{v}@S")
    ret_dd = 52 * r["wk_avg"] / r["ddr"] if r["ddr"] else None
    crit = {
        "c1_both_halves_positive": r["split"]["train"]["wk_avg"] > 0 and r["split"]["val"]["wk_avg"] > 0,
        "c2_full_t_ge_3": (r["wk_t"] or 0) >= 3.0,
        "c3_stress_positive": bool(s) and s["wk_avg"] > 0,
        "c4_ret_dd_ge_1": ret_dd is not None and ret_dd >= 1.0,
    }
    out["ret_dd"] = round(ret_dd, 2) if ret_dd is not None else None
    if hold_b is not None:
        h = hold_b.get(f"X:ON:{v}@B")
        crit["c5_holdout_positive"] = bool(h) and h["wk_avg"] > 0
    if portfolio is not None:
        crit["c6_corr_le_030"] = portfolio["daily_corr_with_nb1"] <= 0.30
        crit["c6_portfolio_ret_dd"] = portfolio["combined_ret_dd"] >= portfolio["nb1_ret_dd"]
    out["criteria"] = crit
    failed = [k for k, ok in crit.items() if not ok]
    pending = [k for k, cond in (("c5_holdout_positive", hold_b is None), ("c6_portfolio", portfolio is None)) if cond]
    if failed:
        out["verdict"] = "FAILED: " + ", ".join(failed)
    elif pending:
        out["verdict"] = "PENDING: " + ", ".join(pending)
    else:
        out["verdict"] = "PORTFOLIO CANDIDATE (needs prospective paper testing)"
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="research.on1_eval")
    ap.add_argument("dev_b"); ap.add_argument("dev_s"); ap.add_argument("--hold"); ap.add_argument("--portfolio")
    a = ap.parse_args(argv)
    ld = lambda p: json.load(open(p))["runs"] if p else None
    res = verdict(ld(a.dev_b), ld(a.dev_s), ld(a.hold), json.load(open(a.portfolio)) if a.portfolio else None)
    print(json.dumps(res, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
