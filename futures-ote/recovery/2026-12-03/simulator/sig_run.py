"""MFFU Signature 20K vs other plans: NB-1 1 MNQ @B, base. Modes: rules-strict (v2 inactivity, no activity trades) and the
HYPOTHETICAL activity-trade experiment (not approved for paper/live). SIMULATED only."""
import json
import acctsim as A
tr = [(d, round(n + 0.02, 2), m) for d, n, m in A.load(json.load(open("results/dumps/NB.json")))]
keys = ("pass", "breach", "breach_ci95", "open", "days_to_pass", "wk_avg_in_eval", "surv30", "surv90", "surv180",
        "p_first_payout", "funded_status", "trader_payout_per_attempt", "trader_payout_per_pass", "net_per_attempt_after_fee",
        "payout_per_funded_month", "days_start_to_first_payout")
out = {}
for mode in ("no-inactivity (reference)", "v2 strict", "v2 + HYPOTHETICAL activity trades"):
    A.INACT = "v1" if mode.startswith("no") else "v2"
    te = tr
    if "HYPO" in mode:
        te, _ = A.keep_alive_trades(tr, "S")
    r = A.sized_study(te, te, "Signature 20K", A.fixed(1))
    out[mode] = {k: r.get(k) for k in keys}
    print(mode, out[mode])
json.dump(out, open("results/signature20k.json", "w"), indent=1, default=str)
