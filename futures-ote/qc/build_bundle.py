"""Build the QuantConnect Cloud project files (qc/cloud/) from the canonical sources.

  python qc/build_bundle.py           rebuild qc/cloud/
  python qc/build_bundle.py --check   fail if qc/cloud/ is not exactly what the sources produce (used by tests)

The free tier allows 25 files of 32 KB per project (the project's research.ipynb counts), so packages are flattened:
ote_engine/strategy.py -> ote_strategy.py, mffu/rules.py -> mffu_rules.py, with imports rewritten to match. Nothing in
the strategy or the simulator is changed. at_build.py records the SHA-256 of every other file (main.py verifies them in
the cloud, so a paste error stops the run) and the fingerprint of the deterministic engine self-test computed here.
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(HERE, "cloud")
MAX_FILES = 25          # 25 per project on the free tier (the default research.ipynb was deleted from the cloud project)
MAX_BYTES = 32_000      # 32 KB per file (kept slightly under)
SOURCES = [
    ("qc/main.py", "main.py"), ("qc/at_stream.py", "at_stream.py"), ("qc/at_config.py", "at_config.py"),
    ("ote_engine/indicators.py", "ote_indicators.py"), ("ote_engine/strategy.py", "ote_strategy.py"), ("ote_engine/rolls.py", "ote_rolls.py"),
    ("ote_engine/report.py", "ote_report.py"), ("ote_engine/locked.py", "ote_locked.py"), ("ote_engine/data.py", "ote_data.py"),
    ("ote_engine/replay.py", "ote_replay.py"), ("ote_engine/research.py", "ote_research.py"), ("ote_engine/research_features.py", "ote_research_features.py"),
    ("ote_engine/stdv_lab.py", "ote_stdv_lab.py"),
    ("mffu/rules.py", "mffu_rules.py"), ("mffu/account.py", "mffu_account.py"), ("mffu/calendar.py", "mffu_calendar.py"),
    ("mffu/t1_calendar.py", "mffu_t1_calendar.py"), ("mffu/compliance.py", "mffu_compliance.py"), ("mffu/instruments.py", "mffu_instruments.py"),
    ("mffu/evaluate.py", "mffu_evaluate.py"), ("mffu/experiments.py", "mffu_experiments.py"), ("mffu/dashboard.py", "mffu_dashboard.py"),
    ("mffu/execution.py", "mffu_execution.py"), ("mffu/sources.py", "mffu_sources.py"),
]
# Second QuantConnect project for the independent AMD strategy (amd/): the shared infrastructure without the OTE lab and
# the MFFU dashboard chain (imported lazily, never used by mode=amd), plus the two AMD modules.
AMD_SKIP = {"ote_stdv_lab.py", "mffu_dashboard.py", "mffu_sources.py", "mffu_execution.py"}
SOURCES_AMD = [x for x in SOURCES if x[1] not in AMD_SKIP] + [("amd/core.py", "amd_core.py"), ("amd/model.py", "amd_model.py"),
                                                                ("amd/study.py", "amd_study.py"), ("amd/v2.py", "amd_v2.py")]
PKG = {"ote_engine": "ote", "mffu": "mffu", "amd": "amd"}
PROFILE = "amd" if "--profile=amd" in sys.argv else "ote"
if PROFILE == "amd":
    SOURCES, OUT = SOURCES_AMD, os.path.join(HERE, "cloud_amd")

sys.path[:0] = [HERE, ROOT]
from at_stream import normalized, file_sha, bundle_sha   # noqa: E402  (pure helpers; no QuantConnect needed)


def rewrite(text: str, pkg: str) -> str:
    pre = PKG.get(pkg)
    if pre:
        text = re.sub(r"(?m)^(\s*)from \. import (\w+) as (\w+)", lambda m: f"{m.group(1)}import {pre}_{m.group(2)} as {m.group(3)}", text)
        text = re.sub(r"(?m)^(\s*)from \.(\w+) import ", lambda m: f"{m.group(1)}from {pre}_{m.group(2)} import ", text)
    for p, pre2 in PKG.items():
        text = re.sub(rf"(?m)^(\s*)from {p}\.(\w+) import ", lambda m: f"{m.group(1)}from {pre2}_{m.group(2)} import ", text)
        text = re.sub(rf"(?m)^(\s*)from {p} import (\w+)\b", lambda m: f"{m.group(1)}import {pre2}_{m.group(2)} as {m.group(2)}", text)
    return text


# AMD v1 / AMD event-study code is ARCHIVED (2026-12-02, owner decision): it stays in the repo and in
# archive/AMD_research_archive_2026-12-02.zip, but its top-level definitions are left out of the cloud copy to make room
# for NB-1 research. Set ARCHIVE_AMD_V1 = False to rebuild a bundle that can run AMD v1 / ES / AU jobs again.
ARCHIVE_AMD_V1 = True
AMD_V1_DROP = {"amd/model.py": {"BASE", "CONFIGS", "parse", "run", "_target", "_note", "AmdJob", "_dd_weeks"},
               "amd/study.py": {"HOR", "LVLS", "Acc", "_fwd", "event_study", "merge", "audit", "StudyJob"},
               "amd/v2.py": {"BASE", "NEG", "parse", "tv_cvd", "run", "_beyond", "_stop", "_target", "V2Job"}}


def stripped(path, drop_future=False):
    """Source of a repo module without docstrings (ast round trip; behaviour unchanged). Used only for the cloud copy."""
    import ast
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        tree = ast.parse(f.read())
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.ClassDef, ast.Module)) and n.body and isinstance(n.body[0], ast.Expr) \
                and isinstance(getattr(n.body[0], "value", None), ast.Constant) and isinstance(n.body[0].value.value, str):
            n.body = n.body[1:] or [ast.Pass()]
    if drop_future:
        tree.body = [x for x in tree.body if not (isinstance(x, ast.ImportFrom) and x.module == "__future__")]
    drop = AMD_V1_DROP.get(path, set()) if ARCHIVE_AMD_V1 else set()
    if drop:
        keep = []
        for x in tree.body:
            names = {x.name} if hasattr(x, "name") else {t.id for t in getattr(x, "targets", []) if hasattr(t, "id")}
            if not (names and names <= drop):
                keep.append(x)
        tree.body = keep
    return ast.unparse(tree) + "\n"


def build():
    files = {}
    for src, dst in SOURCES:
        with open(os.path.join(ROOT, src), encoding="utf-8") as f:
            text = rewrite(f.read(), src.split("/")[0])
        left = re.findall(r"(?m)^\s*(?:from \.|from (?:ote_engine|mffu|amd)[ .]|import (?:ote_engine|mffu|amd)\b).*$", text)
        if left:
            raise SystemExit(f"{dst}: unrewritten package import(s): {left}")
        files[dst] = normalized(text)
    if PROFILE == "amd":   # 25-file / 32 KB limits: docstrings stripped in the cloud copies (repo keeps them);
        # amd/ext.py rides in amd_core.py, amd/nbx.py rides in amd_study.py
        hdr = "\n\n# merged from %s\n"
        files["amd_core.py"] = normalized(rewrite(stripped("amd/core.py"), "amd") + hdr % "amd/ext.py" + rewrite(stripped("amd/ext.py", True), "amd"))
        files["amd_study.py"] = normalized(rewrite(stripped("amd/study.py"), "amd") + hdr % "amd/nbx.py" + rewrite(stripped("amd/nbx.py", True), "amd")
                                           + hdr % "amd/ext3.py" + rewrite(stripped("amd/ext3.py", True), "amd")
                                           + hdr % "amd/fc2.py" + rewrite(stripped("amd/fc2.py", True), "amd"))
        files["amd_model.py"] = normalized(rewrite(stripped("amd/model.py"), "amd") + hdr % "amd/plans.py" + rewrite(stripped("amd/plans.py", True), "amd")
                                            + hdr % "amd/unified.py" + rewrite(stripped("amd/unified.py", True), "amd")
                                            + hdr % "amd/xa.py" + rewrite(stripped("amd/xa.py", True), "amd")
                                            + hdr % "amd/fc2b.py" + rewrite(stripped("amd/fc2b.py", True), "amd"))
        # FC-2A (2026-12-04): amd/nbdiag.py (NB-1 diagnosis, done) and amd/pred.py (PRED-1, rejected) are left out of the
        # cloud copy to make room for amd/fc2.py (amd_study.py) and amd/xa.py (amd_model.py); both stay in the repo, and
        # their jobs fail with ImportError in the cloud until re-added. FC-2B/C: amd/nbexit.py (NB-1 exit variants and R1,
        # rejected) likewise leaves the cloud copy for amd/fc2c.py (amd_v2.py); amd/fc2b.py rides in amd_model.py.
        # amd/ext2.py (research batch R2), amd/nbexit.py and amd/fc.py (FC-1) ride in amd_v2.py; amd/pred.py moved to amd_model.py (FC-1)
        # PRED-2 (2026-12-04): the project is at the 25-file limit, so amd/of.py rides in ote_data.py (the small OTE CSV loader,
        # unused in the cloud); main.py imports it as ote_data.
        # EV-1 (2026-12-04): amd/ev.py rides in ote_data.py as well (amd_model.amd_jobs imports EVJob from it).
        files["ote_data.py"] = normalized(files["ote_data.py"] + hdr % "amd/of.py" + rewrite(stripped("amd/of.py", True), "amd")
                                          + hdr % "amd/ev.py" + rewrite(stripped("amd/ev.py", True), "amd"))
        files["amd_v2.py"] = normalized(rewrite(stripped("amd/v2.py"), "amd") + hdr % "amd/ext2.py" + rewrite(stripped("amd/ext2.py", True), "amd")
                                        + hdr % "amd/fc.py" + rewrite(stripped("amd/fc.py", True), "amd")
                                        + hdr % "amd/fc2c.py" + rewrite(stripped("amd/fc2c.py", True), "amd"))
    manifest = {k: file_sha(v) for k, v in files.items()}
    return files, manifest


def selftest_in(dirpath: str) -> str:
    """Run the self-test from the flat bundle alone (proves the rewritten imports work) and return its fingerprint."""
    code = "import sys; sys.path.insert(0, sys.argv[1]); import at_stream; print(at_stream.selftest())"
    r = subprocess.run([sys.executable, "-I", "-B", "-W", "ignore", "-c", code, dirpath], capture_output=True, text=True, cwd=dirpath)
    if r.returncode:
        raise SystemExit("bundle self-test failed:\n" + r.stderr[-3000:])
    return r.stdout.strip().splitlines()[-1]


def at_build_text(manifest, selftest_sha):
    rows = "".join(f'    "{k}": "{manifest[k]}",\n' for k in sorted(manifest))
    return normalized(f'''"""GENERATED by qc/build_bundle.py. Do not edit: rebuild instead.

MANIFEST: SHA-256 of every other project file (line endings and trailing spaces normalized). main.py checks them in the
cloud and stops on any difference. SELFTEST_SHA256: fingerprint of at_stream.selftest() computed by the local engine.
"""
MANIFEST = {{
{rows}}}
BUNDLE_SHA256 = "{bundle_sha(manifest)}"
SELFTEST_SHA256 = "{selftest_sha}"
''')


def main():
    check = "--check" in sys.argv
    files, manifest = build()
    if check:
        for k, v in files.items():
            p = os.path.join(OUT, k)
            if not os.path.exists(p) or open(p, encoding="utf-8").read() != v:
                raise SystemExit(f"{OUT}/{k} is out of date: run python qc/build_bundle.py")
        p = os.path.join(OUT, "at_build.py")
        if not os.path.exists(p):
            raise SystemExit("qc/cloud/at_build.py is missing")
        txt = open(p, encoding="utf-8").read()
        if f'BUNDLE_SHA256 = "{bundle_sha(manifest)}"' not in txt:
            raise SystemExit("qc/cloud/at_build.py is out of date: run python qc/build_bundle.py")
        extra = {k for k in os.listdir(OUT) if os.path.isfile(os.path.join(OUT, k))} - set(files) - {"at_build.py"}
        if extra:
            raise SystemExit(f"unexpected files in qc/cloud: {sorted(extra)}")
        print("qc/cloud is up to date;", len(files) + 1, "files; bundle", bundle_sha(manifest)[:16])
        return
    os.makedirs(OUT, exist_ok=True)
    for k in os.listdir(OUT):
        if k not in files and k != "at_build.py":
            os.remove(os.path.join(OUT, k))
    for k, v in files.items():
        with open(os.path.join(OUT, k), "w", encoding="utf-8", newline="\n") as f:
            f.write(v)
    sha = selftest_in(OUT)
    with open(os.path.join(OUT, "at_build.py"), "w", encoding="utf-8", newline="\n") as f:
        f.write(at_build_text(manifest, sha))
    sizes = {k: os.path.getsize(os.path.join(OUT, k)) for k in os.listdir(OUT) if os.path.isfile(os.path.join(OUT, k))}
    big = {k: n for k, n in sizes.items() if n > MAX_BYTES}
    if len(sizes) > MAX_FILES or big:
        raise SystemExit(f"free-tier limits exceeded: {len(sizes)} files (max {MAX_FILES}); over {MAX_BYTES} bytes: {big}")
    print(f"built {os.path.basename(OUT)}: {len(sizes)} files, largest {max(sizes.values())} bytes, bundle {bundle_sha(manifest)[:16]}, self-test {sha[:16]}")


if __name__ == "__main__":
    main()
