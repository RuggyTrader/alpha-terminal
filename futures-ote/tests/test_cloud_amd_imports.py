"""The merged QuantConnect files (qc/cloud_amd) import in the cloud's order and run FC-2 jobs through their cloud
fallback imports (no AlgorithmImports needed for the amd_* modules). Synthetic bars only."""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CODE = r'''
import sys
sys.path[:0] = [".", sys.argv[1]]
import amd_model, amd_v2, amd_study
from test_unified import trend_bars
import amd_core
b = trend_bars(start="2022-06-05 18:00", days=120, seed=5)
ex = amd_model.execution("B")
amd_v2.MIN_TRAIN3 = 30
days = amd_core._days(b["t"], 0, len(b["t"]))
lo = days[40][1]
t1, d1 = amd_v2.run_fc2c(b, ex, lo, len(b["t"]), "BASE")
t2, d2 = amd_model.run_fc2b(b, ex, lo, len(b["t"]), "OT")
t3, d3 = amd_study.run_fc2(b, ex, lo, len(b["t"]), "COV")
print("OK", len(t1) > 0, len(t2) > 0, d3["cov_days"] > 0)
'''


def test_cloud_amd_modules_import_and_run():
    r = subprocess.run([sys.executable, "-c", CODE, os.path.join(ROOT, "tests")], cwd=os.path.join(ROOT, "qc", "cloud_amd"),
                       capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr[-2000:]
    assert r.stdout.strip().endswith("OK True True True")


CODE_OF = r'''
import sys, datetime as dt
sys.path[:0] = [".", sys.argv[1]]
import ote_data
s = ote_data.OFStudy("COV", "FIRST1")
d = ote_data.of_weeks()[0][0]
for i in range(0, ote_data.NSEC, 2):
    s.quote(d, ote_data.RTH0 + i, 100.0 + (i // 600) * 0.25, 5, 100.25 + (i // 600) * 0.25, 5)
    s.trade(d, ote_data.RTH0 + i + 1, 100.25 + (i // 600) * 0.25, 1)
r = s.finish()
print("OK", r["counts"]["days"], r["c10"]["n"] > 0)
'''


def test_cloud_pred2_module_runs_from_ote_data():
    r = subprocess.run([sys.executable, "-c", CODE_OF, os.path.join(ROOT, "tests")], cwd=os.path.join(ROOT, "qc", "cloud_amd"),
                       capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr[-2000:]
    assert r.stdout.strip().endswith("OK 1 True")


CODE_EV = r'''
import sys
sys.path[:0] = [".", sys.argv[1]]
import amd_model
from test_unified import trend_bars
b = trend_bars(start="2024-02-25 18:00", days=40, seed=3)
j = amd_model.amd_jobs(["EV:EV1"])[0]
j.segment(b, {"start": b["t"][0], "end": b["t"][-1], "symbol": "MNQH24"}, b["t"][0], b["t"][-1], None, None)
r = j.result(None)
print("OK", type(j).__module__, r["n"] > 0)
'''


def test_cloud_ev1_job_runs_from_ote_data():
    r = subprocess.run([sys.executable, "-c", CODE_EV, os.path.join(ROOT, "tests")], cwd=os.path.join(ROOT, "qc", "cloud_amd"),
                       capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr[-2000:]
    assert r.stdout.strip().endswith("OK ote_data True")
