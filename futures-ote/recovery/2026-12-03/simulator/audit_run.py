"""Simulator audit (2026-12-03): NB-1 1 MNQ @B, base scenario, under v1 inactivity (reproduction), v2 rule-strict
inactivity (official rules, violation = closure), and v2 + keep-alive activity trades. SIMULATED only."""
import json
import acctsim as A
tr = [(d, round(n + 0.02, 2), m) for d, n, m in A.load(json.load(open("results/dumps/NB.json")))]
trn = [(d, round(n + 0.02, 2), m) for d, n, m in A.load(json.load(open("results/dumps/NBN.json")))]
FIRM = {"Miami V2": "T", "Builder": "B", "Rapid EOD": "R"}
CONF = [("Miami V2", False, tr), ("Builder", False, tr), ("Rapid EOD", False, trn)]
keys = ("pass", "breach", "breach_ci95", "open", "days_to_pass", "wk_avg_in_eval", "surv30", "surv90", "surv180",
        "p_first_payout", "p_first_payout_complete_followup", "passes_complete_followup", "funded_status",
        "trader_payout_per_attempt", "net_per_attempt_after_fee", "payout_per_funded_month", "days_start_to_first_payout")
out = {}
for mode in ("v1", "v2", "v2+keepalive"):
    A.INACT = "v1" if mode == "v1" else "v2"
    for name, strict, tf in CONF:
        te, tff, nk = tr, tf, (0, 0)
        if mode == "v2+keepalive":
            te, n1 = A.keep_alive_trades(tr, FIRM[name])
            tff, n2 = A.keep_alive_trades(tf, FIRM[name])
            nk = (n1, n2)
        r = A.sized_study(te, tff, name, A.fixed(1), strict=strict)
        out[f"{name} | {mode}"] = dict({k: r.get(k) for k in keys}, keepalive_trades=nk)
        print(name, mode, {k: r.get(k) for k in ("pass", "breach", "open", "surv180", "p_first_payout", "p_first_payout_complete_followup", "net_per_attempt_after_fee", "funded_status")}, nk)
json.dump(out, open("results/sim_audit.json", "w"), indent=1, default=str)
