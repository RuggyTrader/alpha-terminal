"""Builds the QuantConnect research notebook for the discretionary labelling study (round 1) and the flat-import copies
of the modules it needs, into qc/cloud_label/. Market data never leaves QuantConnect: the notebook loads MNQ minute bars
with QuantBook, draws the decision-time charts there, and stores only the labeller's answers, the setup descriptions and
the outcome statistics in the QuantConnect Object Store."""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "qc", "cloud_label")
ROUND = int(sys.argv[1]) if len(sys.argv) > 1 else 1

INTRO = f"""# ALPHA TERMINAL — setup labelling, round {ROUND} (20 setups)
SIMULATED research. **How to use:** click **Run All** (it takes a few minutes: it loads MNQ 1-minute data for 20 objectively
sampled weeks between 2019 and 2025 and draws each setup). Under every chart, choose **Take / Skip**, **Long / Short**,
**Scalp / Extended** and optionally type why. Then press **Save my answers** at the bottom.

Each chart stops at the **decision moment**: price has just reached STDV −2 of a 5m or 15m manipulation leg, and the
proposed order is a limit at −2.5. Everything after that moment is hidden. Panels: 15m structure, 5m AMD with your STDV
levels (1 … −4.75, wick to wick, other active projections dashed), 1m entry context with PD arrays (FVG, IFVG, OB, RB) and
the proposed entry / structural stop / internal and external targets, and CVD (TradingView-style estimate, 18:00 reset).

Setups were sampled with a fixed random seed, not by outcome: some are winners, some losers, some the algorithm itself
would skip. The algorithm's own decision is hidden so it cannot influence yours. Outcomes are revealed only in the last
cell, after you save."""

SETUP = r'''from AlgorithmImports import *
import json, random, io, base64
import pandas as pd
from IPython.display import display, Image, HTML
import ipywidgets as W
import amd_label as LB

ROUND = %d
ET = "America/New_York"
qb = QuantBook()
fut = qb.add_future(Futures.Indices.MICRO_NASDAQ_100_E_MINI, Resolution.MINUTE, extended_market_hours=True,
                    data_normalization_mode=DataNormalizationMode.RAW, data_mapping_mode=DataMappingMode.OPEN_INTEREST,
                    contract_depth_offset=0)

def load(start, end):
    """MNQ front-contract 1-minute bars [start, end) as the strategy uses them (bar START time, New York). None if a roll
    falls inside the window (raw prices would jump)."""
    df = qb.history(fut.symbol, start, end, Resolution.MINUTE, extended_market_hours=True,
                    data_mapping_mode=DataMappingMode.OPEN_INTEREST, data_normalization_mode=DataNormalizationMode.RAW,
                    contract_depth_offset=0)
    if df is None or len(df) < 2000:
        return None
    if df.index.nlevels > 2 and df.index.get_level_values(0).nunique() > 1:
        return None
    t = pd.DatetimeIndex(df.index.get_level_values(-1)) - pd.Timedelta(minutes=1)
    try:
        t = t.tz_localize(ET, ambiguous="infer", nonexistent="shift_forward")
    except Exception:
        t = t.tz_localize(ET, ambiguous="NaT", nonexistent="shift_forward")
    df = df.assign(_t=t).dropna(subset=["_t"]).sort_values("_t")
    return {"t": list(df["_t"]), "o": df["open"].astype(float).tolist(), "h": df["high"].astype(float).tolist(),
            "l": df["low"].astype(float).tolist(), "c": df["close"].astype(float).tolist(), "v": df["volume"].astype(float).tolist()}
print("ready")''' % ROUND

SAMPLE = r'''# Objective sample: 3 weeks per year 2019-2025 (fixed seed), one candidate per week, alternating the algorithm's own
# take / skip stratum so both appear; weeks with a contract roll are replaced by the next week drawn for that year.
rnd_seed = 20261202 + ROUND
mondays = pd.date_range("2019-06-03", "2025-08-18", freq="W-MON")
by_year = {}
for m in mondays:
    by_year.setdefault(m.year, []).append(m)
order = {y: LB.sample({y: w}, 99, rnd_seed + y) for y, w in by_year.items()}
setups, bars_of = [], {}
i = 0
for y in sorted(order):
    got = 0
    for m in order[y]:
        if got == 3 or len(setups) == 20:
            break
        b = load(m - pd.Timedelta(days=4), m + pd.Timedelta(days=5))
        if b is None:
            continue
        lo = next(k for k, t in enumerate(b["t"]) if t.tz_localize(None) >= m - pd.Timedelta(hours=6))
        cands = LB.candidates(b, lo)
        c = LB.pick(cands, want_take=(i %% 5 < 3), seed=rnd_seed + i)
        if c is None:
            continue
        c["n"] = len(setups) + 1
        setups.append(c); bars_of[c["n"]] = b
        got += 1; i += 1
print(len(setups), "setups sampled")'''.replace("%%", "%")

SHOW = r'''# Decision-time charts (nothing after the decision bar is drawn) with an answer form under each.
forms = {}
for c in setups:
    b = bars_of[c["n"]]
    cut = {k: v[:c["d"] + 1] for k, v in b.items()}
    path = f"/tmp/setup_{c['n']}.png"
    LB.render(cut, c, path, title=f"Setup {c['n']} of {len(setups)}  —  {c['t']} New York ({c['session']})  —  {c['tf']}m leg")
    display(Image(filename=path))
    f = {"take": W.ToggleButtons(options=["?", "Take", "Skip"], description="Decision"),
         "dir": W.ToggleButtons(options=["?", "Long", "Short"], description="Direction"),
         "cls": W.ToggleButtons(options=["?", "Scalp", "Extended", "n/a"], description="Type"),
         "why": W.Textarea(placeholder="Optional: why (e.g. wrong leg, no real accumulation, CVD not convincing, would wait for -3.5 ...)",
                           layout=W.Layout(width="95%", height="60px"))}
    forms[c["n"]] = f
    display(W.VBox([W.HTML(f"<b>Setup {c['n']}</b>"), f["take"], f["dir"], f["cls"], f["why"], W.HTML("<hr>")]))'''

SAVE = r'''# Save answers (only your answers and the setup descriptions are stored; no market data).
out = W.Output()
def _save(_):
    ans = {n: {"take": f["take"].value, "dir": f["dir"].value, "cls": f["cls"].value, "why": f["why"].value} for n, f in forms.items()}
    qb.object_store.save(f"alpha_amd_labels_r{ROUND}", json.dumps(ans))
    qb.object_store.save(f"alpha_amd_setups_r{ROUND}", json.dumps(setups, default=str))
    with out:
        out.clear_output()
        missing = [n for n, a in ans.items() if a["take"] == "?"]
        print(f"Saved {len(ans)} answers." + (f" Not answered yet: {missing}" if missing else " All answered — thank you."))
        print("Copy of your answers (you can also paste this to Claude):")
        print(" | ".join(f"{n}:{a['take'][0]}{a['dir'][0]}{a['cls'][0]}" + (f"({a['why']})" if a['why'] else "") for n, a in ans.items()))
btn = W.Button(description="Save my answers", button_style="success")
btn.on_click(_save)
display(btn, out)'''

REVEAL = r'''# OUTCOMES — run this only AFTER saving your answers. It shows what happened after each decision.
REVEAL = False   # set to True and run this cell after you have saved
if REVEAL:
    res = {c["n"]: LB.outcome(bars_of[c["n"]], c) for c in setups}
    qb.object_store.save(f"alpha_amd_outcomes_r{ROUND}", json.dumps(res, default=str))
    rows = [dict(setup=n, algorithm=("take" if c["alg_take"] else "skip") + " / " + c["alg_class"], **res[n]) for n, c in ((c["n"], c) for c in setups)]
    display(pd.DataFrame(rows).set_index("setup"))'''


def nb():
    cells = [{"cell_type": "markdown", "metadata": {}, "source": INTRO}]
    for src in (SETUP, SAMPLE, SHOW, SAVE, REVEAL):
        cells.append({"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [], "source": src})
    return {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                                         "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}


def flat(src: str) -> str:
    src = re.sub(r"from \.core import", "from amd_core import", src)
    src = re.sub(r"from \.v2 import", "from amd_v2 import", src)
    return src.replace("from ote_engine.indicators import", "from ote_indicators import")


def main():
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "research.ipynb"), "w") as f:
        json.dump(nb(), f, indent=1)
    with open(os.path.join(ROOT, "amd", "label.py")) as f:
        lab = flat(f.read())
    with open(os.path.join(OUT, "amd_label.py"), "w") as f:
        f.write(lab)
    for name in ("amd_core.py", "amd_v2.py", "ote_indicators.py"):
        with open(os.path.join(ROOT, "qc", "cloud_amd", name)) as f, open(os.path.join(OUT, name), "w") as g:
            g.write(f.read())
    with open(os.path.join(OUT, "main.py"), "w") as f:
        f.write('from AlgorithmImports import *\n\n\nclass LabelStudy(QCAlgorithm):\n    """Placeholder: the labelling study runs in research.ipynb. '
                'No orders, no live trading."""\n\n    def initialize(self):\n        self.set_start_date(2024, 1, 2)\n        self.set_end_date(2024, 1, 3)\n')
    for fn in sorted(os.listdir(OUT)):
        print(fn, os.path.getsize(os.path.join(OUT, fn)))


if __name__ == "__main__":
    main()
