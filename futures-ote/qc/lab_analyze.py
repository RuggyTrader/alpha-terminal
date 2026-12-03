"""Tables for the STDV + CVD + PD-array lab (LAB.md) from decoded payload JSON files (qc/research_import.py output).

  python qc/lab_analyze.py results/qc/research/dev/<pid>.json [...] > report.md

Study: reversal rate r1/(r1+c1) per level and zone, two-proportion z-test against the pooled CONTROL levels of the same
family and period, Holm-adjusted across all tested cells. Models: the reporting fields of LAB.md section 4.
"""
import json
import math
import sys

CONTROL = {"0.75", "0.25", "-0.5", "-0.75", "-1.25", "-1.75", "-2.75", "-3.0", "-3.25", "-3.75", "-5.0", "-5.5"}
EXT_CTRL = {"-0.5", "-0.75", "-1.25", "-1.75", "-2.75", "-3.0", "-3.25", "-3.75", "-5.0", "-5.5"}
REF_ACCOUNT = 50_000.0   # reference capital for weekly % returns (MFFU 50k size); P&L itself is 1 MNQ contract


def p_two(z):
    return math.erfc(abs(z) / math.sqrt(2))


def ztest(a, n, b, m):
    if n == 0 or m == 0:
        return None, None
    p1, p2, pp = a / n, b / m, (a + b) / (n + m)
    se = math.sqrt(pp * (1 - pp) * (1 / n + 1 / m))
    if se == 0:
        return None, None
    z = (p1 - p2) / se
    return z, p_two(z)


def holm(ps):
    idx = sorted(range(len(ps)), key=lambda i: ps[i])
    out, run = [None] * len(ps), 0.0
    for r, i in enumerate(idx):
        run = max(run, min(1.0, (len(ps) - r) * ps[i]))
        out[i] = run
    return out


def study_tables(st, flags):
    lines, cells = [], []
    for fam in sorted(st):
        for per in ("tr", "va"):
            S = st[fam].get(per)
            if not S:
                continue
            lv = S["lv"]
            ca = sum(lv[k][1] for k in lv if k in EXT_CTRL)
            cn = sum(lv[k][1] + lv[k][2] for k in lv if k in EXT_CTRL)
            for k, v in lv.items():
                n, r1, c1 = v[0], v[1], v[2]
                if k in CONTROL or float(k) >= 0 or r1 + c1 == 0:
                    continue
                z, p = ztest(r1, r1 + c1, ca, cn)
                cells.append([fam, per, k, n, r1 / (r1 + c1), ca / cn if cn else None, z, p, v[3] / n if n else None])
    ps = holm([c[7] if c[7] is not None else 1.0 for c in cells])
    lines.append("| family | period | level | touches | reversal rate (1 ATR) | control rate | z | p (Holm) | reach next level |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for c, ph in zip(cells, ps):
        f = lambda x, d=3: "-" if x is None else f"{x:.{d}f}"
        lines.append(f"| {c[0]} | {c[1]} | {c[2]} | {c[3]} | {f(c[4])} | {f(c[5])} | {f(c[6], 2)} | {f(ph, 4)} | {f(c[8])} |")
    # zones with condition flags
    lines.append("")
    lines.append("| family | period | zone | touches | rev rate | rev rate 2 ATR | " + " | ".join(f"{g} n / rate" for g in flags) + " |")
    lines.append("|---|---|---|---|---|---|" + "---|" * len(flags))
    for fam in sorted(st):
        for per in ("tr", "va"):
            S = st[fam].get(per)
            if not S:
                continue
            for z in ("E", "P", "I", "D", "X1", "X2", "X3"):
                v = S["zn"].get(z)
                if not v:
                    continue
                rr = lambda a, b: "-" if a + b == 0 else f"{a / (a + b):.3f}"
                row = f"| {fam} | {per} | {z} | {v[0]} | {rr(v[1], v[2])} | {rr(v[3], v[4])} |"
                for i in range(len(flags)):
                    if len(v) > 6:
                        n, a, b = v[6 + 3 * i: 9 + 3 * i]
                        row += f" {n} / {rr(a, b)} |"
                    else:
                        row += " - |"
                lines.append(row)
    return lines


def model_line(name, r):
    f = lambda x, d=2: "-" if x is None else f"{x:.{d}f}"
    n = r.get("n") or 0
    gexp = r["gross"] / n if n else None
    wkp = (r["wk_avg"] / REF_ACCOUNT * 100) if r.get("wk_avg") is not None else None
    tr, va = (r.get("split") or {}).get("train", {}), (r.get("split") or {}).get("val", {})
    return (f"| {name} | {n} | {f(r['net'])} | {f(r['wk_avg'])} | {f(wkp, 3)} | {f(r['wk_med'])} | {f(r.get('bw'))} / {f(r.get('ww'))} | "
            f"{r['wk_pos']}/{r['weeks']} | {f(r['pf'])} | {f(r['ddi'])} | {f(r['win'])} | {f(r.get('tpw'))} | {f(r.get('aw'))} / {f(r.get('al'))} | "
            f"{f(gexp)} | {f(r.get('avg'))} | {f(r['comm'])} | {f(r.get('slip'))} | {f(r.get('wk_t'))} | "
            f"{f(tr.get('wk_avg'))} ({tr.get('n', '-')}) | {f(va.get('wk_avg'))} ({va.get('n', '-')}) | {json.dumps(r.get('years', {}))} |")


def main(paths):
    out = []
    head = ("| job | trades | net $ | avg/wk $ | avg/wk % of 50k | median/wk $ | best / worst wk | weeks + | PF | max DD $ | win % | trades/wk | "
            "avg win / loss | gross exp/trade | net exp/trade | commission | slippage | weekly t | train avg/wk (n) | val avg/wk (n) | by year |")
    models, extra = [], []
    for p in paths:
        pl = json.load(open(p))
        out.append(f"\n### payload {p.rsplit('/', 1)[-1]}  period={pl.get('period')} window={pl.get('window')} bars={pl.get('bars_used')}\n")
        for name, r in pl["runs"].items():
            if "study" in r:
                out += study_tables(r["study"], r["flags"])
            elif "examples" in r:
                out.append(f"\n#### {name}: {len(r['examples'])} annotated examples of {r.get('n_trades')} trades (prices in index points, times New York)\n")
                for i, e in enumerate(r["examples"], 1):
                    out.append(f"{i}. {json.dumps(e)}")
            else:
                models.append(model_line(name, r))
                if r.get("by"):
                    extra.append(f"\n{name} breakdown (trades, net $): " + "; ".join(
                        f"{g}: " + ", ".join(f"{k} {v[0]}/{v[1]}" for k, v in sorted(d.items())) for g, d in sorted(r["by"].items())))
                    extra.append(f"{name} avg realized R {r.get('rr_real')}, diag {json.dumps(r.get('diag'))}")
    if models:
        out += ["", head, "|" + "---|" * 21] + models + extra
    print("\n".join(out))


if __name__ == "__main__":
    main(sys.argv[1:])
