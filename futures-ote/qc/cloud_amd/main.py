# region imports
from AlgorithmImports import *
# endregion
"""ALPHA TERMINAL MFFU research backtest (SIMULATED). QuantConnect Cloud, free tier. Places NO orders.

Parameters (Project panel -> Parameters):
  mode    coverage | full | mffu | research
  period  dev | holdout              (ignored for coverage)
  jobs    full: S0_none,S1_optimistic,S2_base,S3_conservative (comma list)
          mffu: pre-registered config ids, e.g. builder-50k   (see QUANTCONNECT.md for the backtest plan)
          research: pre-registered OTE variant ids, optionally id:scenario, e.g. A,EQ1,LS1:C3_conservative (see RESEARCH.md)
  data    minute (default) | tick: tick = exchange trade + quote ticks aggregated into 1-minute bars with order flow
          (trades classified buy/sell by the QUOTE RULE against the prevailing exchange bid/ask, tick test when the
          trade prints inside the spread; this is an inference of the aggressor, not an exchange aggressor flag)
  amd     mode=amd (separate project, qc/cloud_amd): independent AMD strategy (amd/), jobs = config[+modifiers][@B|S|X], EX:config
  lab     mode=lab: STDV + CVD + PD-array lab (ote_engine/stdv_lab.py), jobs = STUDY[=SW+SWP..], model ids [@family][:scenario], A
  window  research / lab (and tick) only: YYYY-MM-DD:YYYY-MM-DD sample inside the development period

The locked OTE strategy (Configuration A) and the MFFU account simulator run on each MNQ contract's own raw minute
bars inside this backtest. Only summary results are logged (compressed, checksummed ATQC1 lines); no market data.
External execution is DISABLED: no brokerage, no orders, no live trading.
"""
import calendar as _calendar
import datetime as _dt

import pandas as pd

import at_build
import at_config
import at_stream
import ote_locked
from mffu_calendar import NewsCalendar
from mffu_instruments import INSTRUMENTS


class AlphaTerminalMffuResearch(QCAlgorithm):

    def initialize(self):
        self._mode = (self.get_parameter("mode") or "coverage").strip()
        self._period = (self.get_parameter("period") or "dev").strip()
        self._jobs_spec = (self.get_parameter("jobs") or "").strip()
        self._root = (self.get_parameter("root") or at_config.ROOT).strip().upper()   # cross-market research (amd mode only)
        if self._root != at_config.ROOT:
            if self._mode != "amd" or self._period != "dev":
                raise Exception("root other than MNQ is only for mode=amd, period=dev research")
            import amd_model
            amd_model.set_root(self._root)
        self._aux = [r.strip().upper() for r in (self.get_parameter("aux") or "").split(",") if r.strip() and r.strip() != "-"]
        if self._aux:
            if self._mode != "amd" or self._period != "dev":
                raise Exception("aux roots are only for mode=amd, period=dev research")
            import amd_model
            amd_model.AUX_ROOTS[:] = self._aux
        self._xa = [r.strip().upper() for r in (self.get_parameter("xa") or "").split(",") if r.strip() and r.strip() != "-"]
        if self._xa:                                                            # FC-2A cross-asset information (amd/xa.py)
            if self._mode != "amd" or self._period != "dev":
                raise Exception("xa roots are only for mode=amd, period=dev research")
            import amd_model
            amd_model.xa_reset()
            amd_model.XA_ROOTS[:] = self._xa
        if self._jobs_spec in ("-", "none"):                                     # the IDE needs a value; coverage takes no jobs
            self._jobs_spec = ""
        self._plan = at_stream.plan(self._mode, self._period, at_config)       # raises if unsealed or not pre-registered
        if self._mode == "research" and self._period == "holdout":
            ids = {x.strip().partition(":")[0] for x in self._jobs_spec.split(",") if x.strip()}
            if not ids or not ids <= set(at_config.RESEARCH_FINALISTS) | {"A"}:
                raise Exception("REFUSED: only the pre-registered finalists (and Configuration A) may run on the research holdout")
        if self._mode in ("lab", "amd") and self._period == "holdout":
            ids = {(x.strip().partition("@")[0] if self._mode == "amd" else x.strip().partition(":")[0])   # amd: full job id
                   for x in self._jobs_spec.split(",") if x.strip()}
            fin = at_config.LAB_FINALISTS if self._mode == "lab" else at_config.AMD_FINALISTS
            if not ids or not ids <= set(fin) | ({"A"} if self._mode == "lab" else set()):
                raise Exception("REFUSED: only the pre-registered lab finalists (and Configuration A) may run on the holdout")

        self._sources = at_stream.verify_sources(at_build.MANIFEST)
        if self._sources["status"] == "MISMATCH":
            raise Exception("Project files differ from the committed bundle: " + ", ".join(self._sources["mismatched"]))
        ok, detail = ote_locked.check()
        if not ok:
            raise Exception("Configuration A is not locked: " + detail)
        self._selftest = at_stream.selftest()
        if self._selftest != at_build.SELFTEST_SHA256:
            raise Exception("Engine self-test differs from the local engine (environment mismatch); results would not be comparable")

        self._data = (self.get_parameter("data") or "minute").strip()
        self._of = None
        p2 = (self.get_parameter("pred2") or "").strip()
        if p2 not in ("", "-"):                                                 # PRED-2 order-flow study (amd/of.py)
            if self._mode != "amd" or self._period != "dev" or p2 not in ("COV", "INFO") or self._data != "minute":
                raise Exception("pred2 is COV or INFO, for mode=amd, period=dev research only")
            import time as _time
            import ote_data as _ofm                                             # cloud bundle: amd/of.py rides in ote_data.py
            self._of = _ofm.OFStudy(p2, (self.get_parameter("pw") or "ALL").strip())
            self._jobs_spec, self._wall0 = f"X:PRED2:{p2}@B", _time.time()
        self._extra = ()
        win = (self.get_parameter("window") or "").strip()
        if self._data == "tick" and win in ("", "-"):
            raise Exception("data=tick needs a development-period window")
        if win not in ("", "-"):
            if self._mode not in ("research", "lab", "amd"):
                raise Exception("window is only for research / lab / amd runs")
            lo, hi = at_stream.sample_window(win, at_config)
            w0 = lo - at_stream.WARMUP - pd.Timedelta(days=3)
            self._plan = dict(self._plan, start=(w0.year, w0.month, w0.day), end=(hi.year, hi.month, hi.day), lo=lo, hi=hi, period="dev-sample")
        if self._data == "tick":
            self._extra = ("bv", "sv", "uv", "qb", "qa", "nt", "bt", "st", "zq")
        self.set_start_date(*self._plan["start"])
        if self._plan["end"]:
            self.set_end_date(*self._plan["end"])
        self.set_cash(100000)                                                   # unused: nothing is ever traded
        self.universe_settings.fill_forward = False                             # genuine bars only
        ext = self._of is None                                                  # PRED-2: regular trading hours only
        self.universe_settings.extended_market_hours = ext                      # full Globex session
        res = Resolution.TICK if self._data == "tick" or self._of is not None else Resolution.MINUTE
        self.universe_settings.resolution = Resolution.TICK if self._of is not None else Resolution.MINUTE
        grp, attr = {"MNQ": ("Indices", "MICRO_NASDAQ_100_E_MINI"), "MES": ("Indices", "MICRO_SP_500_E_MINI"),
                     "M2K": ("Indices", "MICRO_RUSSELL_2000_E_MINI"), "MYM": ("Indices", "MICRO_DOW_30_E_MINI"),
                     "MGC": ("Metals", "MICRO_GOLD"), "MCL": ("Energies", "MICRO_CRUDE_OIL_WTI")}[self._root]
        fut = self.add_future(getattr(getattr(Futures, grp), attr), res, fill_forward=False, extended_market_hours=ext,
                              data_normalization_mode=DataNormalizationMode.RAW, data_mapping_mode=DataMappingMode.OPEN_INTEREST,
                              contract_depth_offset=0)
        if self._of is not None:                                                # PRED-2: the front contract, sample weeks only
            fut.set_filter(self._of_filter)
        else:
            fut.set_filter(0, 200)                                              # front and next contracts (individual, unadjusted)
        for r in self._aux:                                                     # cross-market research: auxiliary roots (R1)
            g2, a2 = {"MNQ": ("Indices", "MICRO_NASDAQ_100_E_MINI"), "MES": ("Indices", "MICRO_SP_500_E_MINI"),
                      "M2K": ("Indices", "MICRO_RUSSELL_2000_E_MINI"), "MYM": ("Indices", "MICRO_DOW_30_E_MINI")}[r]
            fa = self.add_future(getattr(getattr(Futures, g2), a2), Resolution.MINUTE, fill_forward=False, extended_market_hours=True,
                                 data_normalization_mode=DataNormalizationMode.RAW, data_mapping_mode=DataMappingMode.OPEN_INTEREST,
                                 contract_depth_offset=0)
            fa.set_filter(0, 200)

        XAM = {"ES": ("Indices", "SP_500_E_MINI"), "RTY": ("Indices", "RUSSELL_2000_E_MINI"), "YM": ("Indices", "DOW_30_E_MINI"),
               "ZN": ("Financials", "Y_10_TREASURY_NOTE"), "VX": ("Indices", "VIX"), "6E": ("Currencies", "EUR"),
               "GC": ("Metals", "GOLD"), "CL": ("Energies", "CRUDE_OIL_WTI"), "DX": ("Currencies", "USD")}
        self._xa_sym = {}
        for r in self._xa:                                                      # unavailable roots are reported, never faked
            try:
                if r == "VIX":
                    sec = self.add_index("VIX", Resolution.MINUTE, fill_forward=False)
                    self._xa_sym[sec.symbol] = "VIX"
                    continue
                g3, a3 = XAM[r]
                fx = self.add_future(getattr(getattr(Futures, g3), a3), Resolution.MINUTE, fill_forward=False, extended_market_hours=True,
                                     data_normalization_mode=DataNormalizationMode.RAW, data_mapping_mode=DataMappingMode.OPEN_INTEREST,
                                     contract_depth_offset=0)
                fx.set_filter(0, 120)
                self._xa_sym[fx.symbol.id.symbol.upper()] = r
            except Exception:
                amd_model.XA_META["missing"].append(r)

        self._news = NewsCalendar.official(at_config.NEWS_VARIANT)
        jobs = [] if self._mode == "coverage" or self._of is not None else at_stream.make_jobs(self._mode, self._jobs_spec, INSTRUMENTS[self._root], self._news)
        self._stream = at_stream.Stream(self._root, self._plan["lo"], self._plan["hi"], jobs, extra=self._extra,
                                        tick=INSTRUMENTS[self._root].tick)
        self._ff = 0
        self._tb = {}            # tick mode: symbol -> open minute bucket
        self._q = {}             # tick mode: symbol -> [bid, ask, bid_size, ask_size, last_trade_px, last_side, last_tick_side, quote_time]
        self._min = None
        self._ticks = [0, 0, 0]  # trades, quotes, suspicious skipped

    def _of_filter(self, u):
        """PRED-2: tick data is loaded only for the pre-registered sample weeks (plus the weekend before), front month."""
        d = u.local_time.date()
        if any(a - _dt.timedelta(days=3) <= d <= b for a, b in self._of.weeks):
            return u.front_month()
        return u.expiration(4000, 4001)                                         # no contract: nothing is loaded

    def _on_of(self, data: Slice):
        t = self.time
        d, s = t.date(), t.hour * 3600 + t.minute * 60 + t.second
        of = self._of
        for symbol, ticks in data.ticks.items():
            if symbol.security_type != SecurityType.FUTURE or symbol.is_canonical():
                continue
            for tk in ticks:
                if tk.suspicious:
                    continue
                if tk.tick_type == TickType.QUOTE:
                    of.quote(d, s, float(tk.bid_price), float(tk.bid_size), float(tk.ask_price), float(tk.ask_size))
                elif tk.tick_type == TickType.TRADE and tk.quantity > 0:
                    of.trade(d, s, float(tk.last_price), float(tk.quantity))

    def on_data(self, data: Slice):
        if self._of is not None:
            return self._on_of(data)
        if self._data == "tick":
            return self._on_ticks(data)
        t_ns = (_calendar.timegm(self.utc_time.timetuple()) - 60) * 1_000_000_000   # minute bar start (UTC)
        for symbol, bar in data.bars.items():
            if self._xa and symbol.security_type == SecurityType.INDEX and symbol in self._xa_sym:
                if not bar.is_fill_forward:                                     # FC-2A: cash index (bar END time, New York)
                    import amd_model
                    amd_model.xa_bar("VIX", "IDX", self.time, float(bar.open), float(bar.high), float(bar.low), float(bar.close), 0.0)
                continue
            if symbol.security_type != SecurityType.FUTURE or symbol.is_canonical():
                continue                                                        # individual contracts only
            if bar.is_fill_forward:
                self._ff += 1
                continue
            if self._xa and symbol.id.symbol.upper() in self._xa_sym and symbol.id.symbol.upper() != self._root:
                import amd_model                                                # FC-2A: futures contract bars (bar END time, New York)
                e = symbol.id.date
                amd_model.xa_bar(self._xa_sym[symbol.id.symbol.upper()], f"{e.year}{e.month:02d}{e.day:02d}", self.time, float(bar.open),
                                 float(bar.high), float(bar.low), float(bar.close), float(bar.volume))
                continue
            e = symbol.id.date                                                  # contract expiry (3rd Friday of the contract month)
            if self._aux and symbol.id.symbol.upper() != self._root:
                if symbol.id.symbol.upper() in self._aux:                       # bar END time in New York time (self.time)
                    import amd_model
                    amd_model.aux_bar(symbol.id.symbol.upper(), f"{e.year}{e.month:02d}", self.time, float(bar.open),
                                      float(bar.close), float(bar.volume))
                continue
            self._stream.add(at_stream.contract_name(self._root, e.year, e.month), t_ns, float(bar.open), float(bar.high),
                             float(bar.low), float(bar.close), float(bar.volume))

    def _flush(self):
        for sym in sorted(self._tb):
            b = self._tb[sym]
            self._stream.add(sym, self._min, b["o"], b["h"], b["l"], b["c"], b["v"], b)
        self._tb = {}

    def _on_ticks(self, data: Slice):
        """Aggregate exchange ticks into 1-minute bars (start-time stamped, like the minute path) with order flow:
        bv / sv = volume of trades at-or-above the ask / at-or-below the bid (quote rule); inside the spread the tick test
        decides (uptick buy, downtick sell, else the previous side); uv = volume with no quote yet; qb / qa = top-of-book
        bid / ask size at the minute's last quote; nt = trade count. Classification sensitivity: bt / st = the same volume
        classified by the tick test alone; zq = volume classified against a quote older than 2 seconds (stale)."""
        m_ns = (_calendar.timegm(self.utc_time.timetuple()) // 60) * 60 * 1_000_000_000
        if self._min is not None and m_ns != self._min and self._tb:
            self._flush()
        self._min = m_ns
        for symbol, ticks in data.ticks.items():
            if symbol.security_type != SecurityType.FUTURE or symbol.is_canonical():
                continue
            e = symbol.id.date
            name = at_stream.contract_name(self._root, e.year, e.month)
            q = self._q.get(name)
            if q is None:
                q = self._q[name] = [0.0, 0.0, 0.0, 0.0, 0.0, 0, 0, None]
            for tk in ticks:
                if tk.suspicious:
                    self._ticks[2] += 1
                    continue
                if tk.tick_type == TickType.QUOTE:
                    self._ticks[1] += 1
                    if tk.bid_price > 0:
                        q[0], q[2] = float(tk.bid_price), float(tk.bid_size)
                    if tk.ask_price > 0:
                        q[1], q[3] = float(tk.ask_price), float(tk.ask_size)
                    q[7] = tk.time
                    b = self._tb.get(name)
                    if b is not None:
                        b["qb"], b["qa"] = q[2], q[3]
                    continue
                if tk.tick_type != TickType.TRADE or tk.quantity <= 0:
                    continue
                self._ticks[0] += 1
                px, qty = float(tk.last_price), float(tk.quantity)
                if q[0] > 0 and q[1] > 0 and px >= q[1]:
                    side = 1
                elif q[0] > 0 and q[1] > 0 and px <= q[0]:
                    side = -1
                elif q[0] > 0 and q[1] > 0:
                    side = 1 if px > q[4] else (-1 if px < q[4] else q[5])
                else:
                    side = 0
                ts = 1 if px > q[4] else (-1 if px < q[4] else q[6])
                q[4], q[5], q[6] = px, side if side else q[5], ts
                b = self._tb.get(name)
                if b is None:
                    b = self._tb[name] = {"o": px, "h": px, "l": px, "c": px, "v": 0.0, "bv": 0.0, "sv": 0.0, "uv": 0.0, "qb": q[2], "qa": q[3], "nt": 0.0,
                                          "bt": 0.0, "st": 0.0, "zq": 0.0}
                b["h"] = max(b["h"], px); b["l"] = min(b["l"], px); b["c"] = px; b["v"] += qty; b["nt"] += 1
                b["bv" if side > 0 else ("sv" if side < 0 else "uv")] += qty
                if ts:
                    b["bt" if ts > 0 else "st"] += qty
                if side and q[7] is not None and (tk.time - q[7]).total_seconds() > 2:
                    b["zq"] += qty

    def on_end_of_algorithm(self):
        if self._data == "tick" and self._tb:
            self._flush()
        if self._of is not None:
            import time as _time
            r = self._of.finish()
            r["wall_s"] = round(_time.time() - self._wall0, 1)
            result = {"runs": {self._jobs_spec: r}, "featured_account": None}
        else:
            result = self._stream.finish(self._plan["hold_start"]) if self._stream.jobs else {"runs": {}, "featured_account": None}
        orders = len(list(self.transactions.get_orders()))
        if self._data == "tick":
            self.set_runtime_statistic("ticks", f"{self._ticks[0]} trades / {self._ticks[1]} quotes / {self._ticks[2]} suspicious")
        payload = at_stream.build_payload(mode=self._mode, period=self._period, jobs_spec=self._jobs_spec, p=self._plan, stream=self._stream,
                                          result=result, bundle=at_build.BUNDLE_SHA256, sources=self._sources, selftest_sha=self._selftest,
                                          config_a_sha=ote_locked.CONFIG_A_SHA256, news_source=self._news.source, ff_skipped=self._ff,
                                          orders=orders, cfg=at_config)
        if self._of is not None:
            payload["data"] = ("QuantConnect US Futures (AlgoSeek) MNQ tick trades and level-1 quotes (best bid / ask price and size), "
                               "front contract, regular hours, PRED-2 sample weeks only; summary statistics only")
        if self._data == "tick" or self._plan.get("period") == "dev-sample":   # samples: keep the log small (no per-year / split / span)
            for r in payload["runs"].values():
                for key in ("years", "split", "span"):
                    r.pop(key, None)
        lines = at_stream.encode(payload)
        if not at_stream.fits(lines) and self._mode in ("coverage", "full"):
            lines = at_stream.encode(at_stream.compact(payload))
        if not at_stream.fits(lines) and self._mode in ("research", "lab", "amd"):          # last resort before TOO_LARGE: drop exit details
            for r in payload["runs"].values():
                for key in ("exits", "diag", "by"):
                    r.pop(key, None)
            payload["exits_dropped"] = True
            lines = at_stream.encode(payload)
        pid = lines[0].split()[1]
        self.set_runtime_statistic("ATQC payload", pid)
        if orders:
            self.set_runtime_statistic("ATQC status", "INVALID: orders were placed")
        if not at_stream.fits(lines):
            self.set_runtime_statistic("ATQC status", "TOO LARGE: split the jobs")
            self.log(f"{at_stream.PREFIX} {pid} TOO_LARGE chars={sum(len(x) + 1 for x in lines)} jobs={self._jobs_spec}")
            return
        for line in lines:
            self.log(line)
        self.set_runtime_statistic("ATQC status", "OK" if not orders else "INVALID")
