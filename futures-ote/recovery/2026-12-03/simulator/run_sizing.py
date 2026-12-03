"""NB-1 contract-size study across Miami V2 / Builder / Rapid EOD (25K). Paper research only.
Inputs: results/dumps/NB.json (NB-1 @B), results/dumps/NBN.json (NB-1 @B with the MFFU T1 news rule) — lists of dump parts.
Output: results/sizing_study.json and results/sizing_study.md
"""
import json, sys
sys.path.insert(0, "/home/claude/work")
import acctsim as A

# every NB-1 net is gross (multiple of $0.50) minus $1.48 commission, so it ends in .02 or .52 and the dump's rounding to
# $0.10 cuts exactly $0.02 from every trade: restore it (verified against the frozen totals below)
tr = [(d, round(n + 0.02, 2), m) for d, n, m in A.load(json.load(open("/home/claude/work/results/dumps/NB.json")))]
trn = [(d, round(n + 0.02, 2), m) for d, n, m in A.load(json.load(open("/home/claude/work/results/dumps/NBN.json")))]
nets = [n for _, n, _ in tr]
cum = peak = dd = 0.0
for n in nets:
    cum += n; peak = max(peak, cum); dd = max(dd, peak - cum)
# ---- reproduction check against the frozen NB-1 result (XT-3 / XT-7: +$54.51/week, 1,193 trades, net $17,988.86) ----
REF = dict(wk=54.51, n=1193, net=17988.86, years={2019: -235.76, 2020: 1869.14, 2021: 979.72, 2022: 4454.28, 2023: 3041.22, 2024: 4393.16, 2025: 3487.1})
yr = {}
for d, n, _ in tr:
    yr[d.year] = yr.get(d.year, 0.0) + n
check = dict(n=len(tr), net=round(sum(nets), 2), years={y: round(v, 2) for y, v in sorted(yr.items())})
diffs = []
if len(tr) != REF["n"]:
    diffs.append(f"trade count {len(tr)} vs {REF['n']}")
if abs(check["net"] - REF["net"]) > 1.0:
    diffs.append(f"total net {check['net']} vs {REF['net']}")
for y, v in REF["years"].items():
    if abs(check["years"].get(y, 0.0) - v) > 1.0:
        diffs.append(f"{y}: {check['years'].get(y)} vs {v}")
check["reproduces"] = not diffs
check["diffs"] = diffs
print("REPRODUCTION CHECK", json.dumps(check))
base = dict(wk=A.weekly(tr), worst_loss=min(nets), worst_mae=max(m for _, _, m in tr), dd=round(dd, 2), n=len(tr))
basen = dict(wk=A.weekly(trn), n=len(trn))

POL = [(f"F{k}", A.fixed(k)) for k in (1, 2, 3, 4, 5, 6, 8, 10)]
POL += [(f"{m}-{f}{'' if km == 0 else '+min1'}", A.dynamic(f, 20, km, m)) for m in ("W", "Q95", "Q99", "VOL")
        for f in (0.25, 0.5, 0.75, 1.0) for km in (0, 1)]
# scenarios: base costs, higher costs (per contract per round trip: @S +$2.52, @X +$5.52 vs @B), and an adverse-history
# case without NB-1's single best trade (2025-04-09, +$3,629)
def shift(t, c):
    return [(d, n - c, m + c) for d, n, m in t]
best_i = max(range(len(tr)), key=lambda i: tr[i][1])
best_d = tr[best_i][0]
SCEN = {"base": (tr, trn), "costS": (shift(tr, 2.52), shift(trn, 2.52)), "costX": (shift(tr, 5.52), shift(trn, 5.52)),
        "no_best_trade": ([x for i, x in enumerate(tr) if i != best_i], [x for x in trn if not (x[0] == best_d and x[1] == tr[best_i][1])])}
CONF0 = [("Miami V2", False, 0), ("Builder", False, 0), ("Builder", True, 0), ("Rapid EOD", False, 1), ("Rapid EOD", True, 1)]
rows = []
for scen, (te, tn) in SCEN.items():
  CONF = [(nm, sx, tn if f else te) for nm, sx, f in CONF0]
  tr_s = te
  for name, strict, funded_tr in CONF:
    for lab, pol in POL:
        r = A.sized_study(tr_s, funded_tr, name, pol, strict=strict)
        r["scen"] = scen
        k = int(lab[1:]) if lab.startswith("F") else None
        r.update(cfg=lab, strict=strict, max_loss_trade=round(k * -base["worst_loss"], 2) if k else None,
                 max_adverse_trade=round(k * base["worst_mae"], 2) if k else None,
                 full_period_dd=round(k * base["dd"], 2) if k else None,
                 wk_avg_full=round(k * base["wk"][0], 2) if k else None, wk_med_full=round(k * base["wk"][1], 2) if k else None)
        rows.append(r)
# how each risk estimate evolves (is the all-time worst method stuck after an exceptional event?)
RA = A.risk_all(tr)
evo = {}
for (d, n, m), r in zip(tr, RA):
    if r:
        for k_, v in r.items():
            evo.setdefault(k_, {}).setdefault(d.year, []).append(v)
import statistics as _st
evo = {k_: {y: round(_st.median(v), 1) for y, v in ys.items()} for k_, ys in evo.items()}
json.dump(dict(evo=evo, base=base, base_news=basen, rows=rows), open("/home/claude/work/results/sizing_study.json", "w"), indent=1)

L = ["# NB-1 contract-size study (25K evaluations) — results", "",
     f"Reproduction check vs frozen NB-1 (+$54.51/week, 1,193 trades, net $17,988.86): "
     f"{'REPRODUCED' if check['reproduces'] else 'NOT REPRODUCED: ' + '; '.join(check['diffs'])} (export: {check['n']} trades, net ${check['net']}; "
     f"weekly average over the export's own week grid ${A.weekly(tr)[0]}).", "",
     f"NB-1 @B, 1 MNQ: weekly avg ${base['wk'][0]}, median ${base['wk'][1]}, {base['n']} trades, worst trade ${base['worst_loss']}, "
     f"largest adverse excursion ${base['worst_mae']}, full-period max DD ${base['dd']}. With the MFFU T1 news rule: weekly avg ${basen['wk'][0]}.", ""]
cols = ["cfg", "pass", "breach", "breach_ci95", "open", "skip_pct", "days_to_pass", "wk_avg_in_eval", "wk_med_in_eval", "wk_avg_full", "k_avg", "k_max",
        "max_loss_trade", "max_adverse_trade", "full_period_dd", "eval_dd_max", "surv30", "surv90", "surv180",
        "p_first_payout", "trader_payout_per_attempt", "net_per_attempt_after_fee"]
L += ["## Risk estimate per contract over time (median by year, $)", "", "| method | " + " | ".join(str(y) for y in sorted(evo["W"])) + " |",
      "|---|" + "---|" * len(evo["W"])]
for k_ in ("W", "Q95", "Q99", "VOL"):
    L.append(f"| {k_} | " + " | ".join(str(evo[k_].get(y)) for y in sorted(evo["W"])) + " |")
L.append("")
CONF = [(nm, sx, None) for nm, sx, _ in CONF0]
base_rows = [r for r in rows if r["scen"] == "base"]
for name, strict, _ in CONF:
    L += [f"## {name}{' (strict: intraday excursion also breaches)' if strict else ''}", "",
          "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    sel = [r for r in base_rows if r["plan"] == name and r["strict"] == strict]
    for r in sel:
        L.append("| " + " | ".join(str(r.get(c)) for c in cols) + " |")
    L += ["", "Most profitable configuration within each breach limit (ranked by trader payout per attempt after the fee; "
          "weekly average shown alongside; a configuration qualifies only if the UPPER end of its 95 % breach interval is within "
          "the limit; forced-one-contract variants are excluded as research-only):", ""]
    for th in (5, 10, 15, 20):
        ok = [r for r in sel if r["breach_ci95"][1] is not None and r["breach_ci95"][1] <= th and "+min1" not in r["cfg"]]
        if ok:
            b = max(ok, key=lambda r: r["net_per_attempt_after_fee"])
            w = max(ok, key=lambda r: r["wk_avg_in_eval"])
            L.append(f"- breach ≤ {th}%: best economics **{b['cfg']}** (pass {b['pass']}%, breach {b['breach']}%, "
                     f"{b['days_to_pass']} days, net/attempt ${b['net_per_attempt_after_fee']}); highest weekly in eval "
                     f"**{w['cfg']}** (${w['wk_avg_in_eval']}/week, breach {w['breach']}%)")
        else:
            L.append(f"- breach ≤ {th}%: no configuration qualifies")
    L.append("")
open("/home/claude/work/results/sizing_study.md", "w").write("\n".join(L))
print("\n".join(L[:4]))


# ---- summary selections -------------------------------------------------------------------------------------------
sel = [r for r in base_rows if "+min1" not in r["cfg"]]
ok = lambda r, th: r["breach_ci95"][1] is not None and r["breach_ci95"][1] <= th
tag = lambda r: f"{r['plan']}{' strict' if r['strict'] else ''} {r['cfg']}"
S = ["", "# Summary selections (base costs; forced-one-contract variants excluded; breach judged by the 95 % block-bootstrap upper bound)", ""]
for th in (5, 10, 15, 20):
    c = [r for r in sel if ok(r, th)]
    if c:
        b = max(c, key=lambda r: r["wk_avg_in_eval"])
        S.append(f"- Highest weekly profit with breach upper bound <= {th}%: {tag(b)} — ${b['wk_avg_in_eval']}/week in evaluation, "
                 f"pass {b['pass']}%, breach {b['breach']}% {b['breach_ci95']}, expired {b['open']}%")
    else:
        S.append(f"- Breach upper bound <= {th}%: NO configuration qualifies")
pick = lambda key, c=sel: max(c, key=key)
b = pick(lambda r: r["pass"]); S.append(f"- Highest pass rate: {tag(b)} — pass {b['pass']}%, breach {b['breach']}% {b['breach_ci95']}")
b = pick(lambda r: r["trader_payout_per_attempt"]); S.append(f"- Highest simulated payouts per attempt: {tag(b)} — ${b['trader_payout_per_attempt']} (pass {b['pass']}%, breach {b['breach']}%)")
c = [r for r in sel if r["surv180"] is not None and r["pass"] >= 10]
if c:
    b = pick(lambda r: (r["surv180"], r["trader_payout_per_attempt"]), c); S.append(f"- Best funded survival (180 d, pass >= 10%): {tag(b)} — {b['surv180']}%")
fx = [r for r in sel if r["cfg"].startswith("F") and ok(r, 20)]
if fx:
    b = pick(lambda r: r["net_per_attempt_after_fee"], fx); S.append(f"- Optimal fixed size (breach UB <= 20%, by net payout after fee): {tag(b)}")
else:
    S.append("- Optimal fixed size: none keeps the breach upper bound within 20%")
dy = [r for r in sel if not r["cfg"].startswith("F") and ok(r, 20) and r["pass"] >= 10]
if dy:
    b = pick(lambda r: r["net_per_attempt_after_fee"], dy); S.append(f"- Best dynamic method (breach UB <= 20%, pass >= 10%): {tag(b)}")
plans = {}
for r in sel:
    if ok(r, 20):
        k_ = (r["plan"], r["strict"])
        plans[k_] = max(plans.get(k_, -1e9), r["net_per_attempt_after_fee"])
if plans:
    bp = max(plans, key=plans.get)
    S.append(f"- Best overall plan (best net payout after fee among configs with breach UB <= 20%): {bp[0]}{' strict' if bp[1] else ''} (${round(plans[bp], 2)} per attempt)")
top = sorted([r for r in sel if ok(r, 20)], key=lambda r: -r["net_per_attempt_after_fee"])[:5]
S += ["", "## Five best configurations (breach UB <= 20%, ranked by net simulated payout per attempt after fee)", "",
      "| config | pass | breach [95% CI] | expired | days to pass | wk avg (eval) | wk median | avg contracts | skipped % | surv 90/180 | P(1st payout) | payout/attempt | net after fee |",
      "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
for r in top:
    S.append(f"| {tag(r)} | {r['pass']} | {r['breach']} {r['breach_ci95']} | {r['open']} | {r['days_to_pass']} | {r['wk_avg_in_eval']} | {r['wk_med_in_eval']} | {r['k_avg']} | {r['skip_pct']} | {r['surv90']}/{r['surv180']} | {r['p_first_payout']} | {r['trader_payout_per_attempt']} | {r['net_per_attempt_after_fee']} |")
S += ["", "## The same five under stress", "", "| config | scenario | pass | breach [95% CI] | expired | wk avg | payout/attempt | net after fee |", "|---|---|---|---|---|---|---|---|"]
for r in top:
    for sc in ("costS", "costX", "no_best_trade"):
        q = next((x for x in rows if x["scen"] == sc and x["plan"] == r["plan"] and x["strict"] == r["strict"] and x["cfg"] == r["cfg"]), None)
        if q:
            S.append(f"| {tag(r)} | {sc} | {q['pass']} | {q['breach']} {q['breach_ci95']} | {q['open']} | {q['wk_avg_in_eval']} | {q['trader_payout_per_attempt']} | {q['net_per_attempt_after_fee']} |")
meaningful = [r for r in top if r["net_per_attempt_after_fee"] > 0 and r["pass"] >= 25]
S += ["", "Risk requirement check: " + ("at least one configuration keeps the breach upper bound <= 20% with pass >= 25% and a positive net payout."
      if meaningful else "NO configuration satisfies breach upper bound <= 20% while passing >= 25% of attempts with a positive net payout after fees.")]
# ---- named recommendations ----
def best(c, key):
    return max(c, key=key) if c else None
qual = lambda th, pmin: [r for r in sel if ok(r, th) and r["pass"] >= pmin and r["net_per_attempt_after_fee"] > 0]
R = {"conservative (breach UB <= 5%, pass >= 25%)": best(qual(5, 25), lambda r: r["net_per_attempt_after_fee"]),
     "balanced (breach UB <= 15%, pass >= 40%)": best(qual(15, 40), lambda r: r["net_per_attempt_after_fee"]),
     "highest-profit (breach UB <= 20%)": best(qual(20, 0), lambda r: r["net_per_attempt_after_fee"]),
     "highest-profit (no breach limit, reference only)": best([r for r in sel], lambda r: r["net_per_attempt_after_fee"])}
fx15 = [r for r in sel if r["cfg"].startswith("F") and ok(r, 15) and r["pass"] >= 25]
R["recommended fixed size for paper testing (breach UB <= 15%)"] = best(fx15, lambda r: r["net_per_attempt_after_fee"])
S += ["", "## Named configurations", "",
      "| role | config | pass | breach [95% CI] | expired | days to pass | days start -> 1st payout | wk avg (eval) | month avg (eval) | payouts per funded month (trader) | payout per attempt | fee | net per attempt |",
      "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
for role, r in R.items():
    if r is None:
        S.append(f"| {role} | NONE QUALIFIES | | | | | | | | | | | |")
    else:
        S.append(f"| {role} | {tag(r)} | {r['pass']} | {r['breach']} {r['breach_ci95']} | {r['open']} | {r['days_to_pass']} | {r['days_start_to_first_payout']} | "
                 f"{r['wk_avg_in_eval']} | {round(r['wk_avg_in_eval'] * 4.345, 2)} | {r['payout_per_funded_month']} | {r['trader_payout_per_attempt']} | {A.FEES[r['plan']]} | {r['net_per_attempt_after_fee']} |")
open("/home/claude/work/results/sizing_named.json", "w").write(json.dumps({k: v for k, v in R.items()}, indent=1, default=str))
open("/home/claude/work/results/sizing_study.md", "a").write("\n".join(S) + "\n")
