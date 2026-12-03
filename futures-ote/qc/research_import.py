"""Decode ALPHA TERMINAL research payloads (ATQC2 plain-text log lines) from QuantConnect logs into a results table.

  python qc/research_import.py <log text file> [...]      -> results/qc/research/<period>/<payload id>.json + table on stdout

Checks: checksum, bundle == committed qc/cloud bundle, Configuration A hash, self-test, no orders, execution DISABLED.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, ROOT]
import at_stream as A  # noqa: E402
from ote_engine import locked  # noqa: E402

OUT = os.path.join(ROOT, "results", "qc", "research")


def committed(profile="cloud"):
    ns = {}
    exec(open(os.path.join(HERE, profile, "at_build.py"), encoding="utf-8").read(), ns)
    return ns["BUNDLE_SHA256"], ns["SELFTEST_SHA256"]


def main(paths):
    bundle, selftest = committed()
    rows = []
    for p in paths:
        for pid, pl in A.decode_lines(open(p, encoding="utf-8").read()).items():
            errs = []
            bundle, selftest = committed("cloud_amd" if pl.get("mode") == "amd" else "cloud")
            if pl.get("bundle_sha256") != bundle: errs.append("bundle differs")
            if pl.get("selftest_sha256") != selftest: errs.append("self-test differs")
            if pl.get("config_a_sha256") != locked.CONFIG_A_SHA256: errs.append("Configuration A differs")
            if pl.get("orders_placed"): errs.append("orders placed")
            if pl.get("external_execution") != "DISABLED": errs.append("execution not disabled")
            if pl.get("sources", {}).get("status") == "MISMATCH": errs.append("source mismatch")
            d = os.path.join(OUT if pl.get("mode") != "amd" else os.path.join(ROOT, "results", "qc", "amd"), pl.get("period", "unknown"))
            os.makedirs(d, exist_ok=True)
            json.dump(pl, open(os.path.join(d, f"{pid}.json"), "w"), indent=1, sort_keys=True)
            for name, r in pl.get("runs", {}).items():
                rows.append((pl.get("period"), name, r, errs))
    for per, name, r, errs in rows:
        if "examples" in r:
            print(f"{per:8s} {name:22s} EXAMPLES {len(r['examples'])} of {r.get('n_trades')} trades")
            continue
        if "study" in r:
            print(f"{per:8s} {name:22s} STUDY families={sorted(r['study'])} {'INVALID: ' + ', '.join(errs) if errs else ''}")
            continue
        print(f"{per:8s} {name:22s} n={r['n']:6d} net={r['net']:10.2f} wk={r['wk_avg']:8.2f} med={r['wk_med']:8.2f} pf={r['pf']} "
              f"ddi={r['ddi']} t={r['wk_t']} win={r['win']} {'INVALID: ' + ', '.join(errs) if errs else ''}")


if __name__ == "__main__":
    main(sys.argv[1:])
