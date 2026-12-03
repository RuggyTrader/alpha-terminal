// ALPHA TERMINAL — browser port of acctsim.py (stage_sized + sized_study, fixed contracts). SIMULATED only.
// Validated against the Python simulator on NB-1 (see results/sim_audit.json) before use.
window.__AS = (() => {
  const DAY = 864e5;
  const PLANS = {
    "Miami V2": {tgt: 2000, ev_lock: null, f_lock: null, intraday: true, dll: 0, md: 0, cons: 0, split: 0.8, firm: "T", fee: 368},
    "Builder": {tgt: 1500, ev_lock: 100, f_lock: 0, intraday: false, dll: 600, md: 1, cons: 0, split: 0.8, firm: "B", fee: 105},
    "Rapid EOD": {tgt: 1500, ev_lock: 100, f_lock: 100, intraday: false, dll: 0, md: 4, cons: 0.3, split: 0.9, firm: "R", fee: 145},
    "Signature 20K": {tgt: 2000, ev_lock: null, f_lock: null, intraday: true, dll: 0, md: 0, cons: 0, split: 0.8, firm: "S", fee: 280},
  };
  const d2n = s => Date.parse(s + "T00:00:00Z") / DAY;           // day number
  const wk = n => n - ((new Date(n * DAY).getUTCDay() + 6) % 7);  // Monday of the week
  const idle = (firm, prev, day) => firm === "T" ? (wk(day) - wk(prev)) > 7 : (day - prev) > 7;
  // trades: [[dayNumber, net, mae], ...] sorted -> D: [[day, [[net, mae], ...]], ...]
  const byDay = tr => { const m = new Map(); for (const [d, n, a] of tr) { if (!m.has(d)) m.set(d, []); m.get(d).push([n, a]); } return [...m.entries()].sort((a, b) => a[0] - b[0]); };
  function stage(D, i, P, funded, horizon, k, inact) {
    if (i >= D.length) return {status: "open", j: i, pays: [], pnl: 0, days: 0};
    const firm = P.firm; let bal = 0, hi = 0, floor = -1000; const lock = funded ? P.f_lock : P.ev_lock;
    const pays = []; let days = 0, best = 0, cyc = 0, qd = 0, last = 0, prev = null, j = i; const end = D[i][0] + horizon;
    const res = s => ({status: s, j, pays, pnl: bal + pays.reduce((a, x) => a + x[0], 0), days: D[Math.min(j, D.length - 1)][0] - D[i][0] + 1});
    while (j < D.length && D[j][0] < end) {
      const [day, trs] = D[j];
      if (inact === "v1") { if (funded && firm === "B" && prev !== null && day - prev > 7) return res("inactive"); }
      else if (inact === "v2" && idle(firm, prev !== null ? prev : D[i][0] - 1, day)) return res("inactive");
      prev = day; let dn = 0;
      for (const [net, mae] of trs) {
        if (P.dll && dn <= -P.dll) break;
        if ((P.intraday) && bal + dn - k * mae < floor) return res("breach");
        dn += k * net;
      }
      bal += dn; days += 1;
      if (bal < floor) return res("breach");
      if (lock !== null) { hi = Math.max(hi, bal); floor = Math.max(floor, Math.min(hi - 1000, lock)); }
      best = Math.max(best, dn);
      if (!funded) {
        if (bal >= P.tgt && days >= P.md && (!P.cons || best <= P.cons * bal)) return res("pass");
      } else {
        cyc += dn; qd += dn > 0 ? 1 : 0; let amt = 0; const paid = pays.reduce((a, x) => a + x[0], 0);
        if (firm === "T" && bal >= 400) amt = Math.min(bal, 12000 - paid);
        else if (firm === "B" && days >= 2 && qd >= 2 && bal - 1100 >= 250 && bal - (pays.length ? last : 1100) >= 250 && best <= 0.5 * cyc) amt = Math.min(1000, bal - 1100);
        else if (firm === "R" && bal - 1100 >= 500 && (!pays.length || bal - last >= 250)) amt = bal - 1100;
        else if (firm === "S" && bal >= 250) amt = bal;
        if (amt > 0) {
          pays.push([amt, day]); bal -= amt; last = bal; cyc = 0; qd = 0; best = 0;
          const tot = paid + amt;
          if ((firm === "T" && tot >= 12000 - 1e-9) || (firm === "B" && pays.length >= 5) || (firm === "S" && (pays.length >= 5 || tot >= 5000))) return res("live");
        }
      }
      j += 1;
    }
    return res("open");
  }
  // tr / trF: [[dayNumber, net, mae]] for evaluation / funded; mirrors acctsim.sized_study with fixed k
  function study(tr, trF, plan, k = 1, inact = "v2", evalDays = 365, fundDays = 180) {
    const P = PLANS[plan], De = byDay(tr), Df = byDay(trF);
    const t0 = De[0][0], t1 = De[De.length - 1][0];
    const wd = (new Date(t0 * DAY).getUTCDay() + 6) % 7;
    let s = t0 + ((7 - wd) % 7) + 70; const starts = [];
    while (s <= t1 - evalDays) { starts.push(s); s += 7; }
    const ie = day => { const x = De.findIndex(r => r[0] >= day); return x < 0 ? De.length : x; };
    const jf = day => { const x = Df.findIndex(r => r[0] > day); return x < 0 ? Df.length : x; };
    const ev = {pass: 0, breach: 0, open: 0, inactive: 0}, dpass = [], wkp = [], payg = [], fst = {};
    const surv = {30: 0, 90: 0, 180: 0}, sden = {30: 0, 90: 0, 180: 0}; let paid1 = 0, fdays = 0, fpaid = 0; const dfirst = [];
    const lastDay = Df[Df.length - 1][0];
    for (const st of starts) {
      const e = stage(De, ie(st), P, false, evalDays, k, inact); ev[e.status]++;
      wkp.push([e.pnl, Math.max(1, e.days / 7)]);
      if (e.status !== "pass") { payg.push(0); continue; }
      const pday = De[e.j][0]; dpass.push(pday - st);
      const f = stage(Df, jf(pday), P, true, fundDays, k, inact); fst[f.status] = (fst[f.status] || 0) + 1;
      const g = f.pays.reduce((a, x) => a + x[0], 0); payg.push(P.split * g); paid1 += f.pays.length ? 1 : 0;
      fdays += f.days; fpaid += P.split * g; if (f.pays.length) dfirst.push(f.pays[0][1] - st);
      const endDay = (f.status === "breach" || f.status === "inactive") ? Df[Math.min(f.j, Df.length - 1)][0] : null;
      for (const h of [30, 90, 180]) { const dead = endDay !== null && endDay - pday <= h; if (dead || pday + h <= lastDay) { sden[h]++; surv[h] += dead ? 0 : 1; } }
    }
    const n = starts.length, np = Math.max(1, ev.pass), med = v => { if (!v.length) return null; const a = [...v].sort((x, y) => x - y); const m = a.length >> 1; return a.length % 2 ? a[m] : (a[m - 1] + a[m]) / 2; };
    const r1 = x => Math.round(x * 10) / 10, r2 = x => Math.round(x * 100) / 100;
    return {plan, k, inact, starts: n, pass: r1(100 * ev.pass / n), breach: r1(100 * ev.breach / n), inactive: r1(100 * ev.inactive / n), open: r1(100 * ev.open / n),
      days_to_pass: med(dpass), wk_avg_in_eval: r2(wkp.reduce((a, x) => a + x[0], 0) / wkp.reduce((a, x) => a + x[1], 0)),
      surv30: sden[30] ? r1(100 * surv[30] / sden[30]) : null, surv90: sden[90] ? r1(100 * surv[90] / sden[90]) : null, surv180: sden[180] ? r1(100 * surv[180] / sden[180]) : null,
      funded_status: fst, p_first_payout: r1(100 * paid1 / np), trader_payout_per_attempt: r2(payg.reduce((a, b) => a + b, 0) / n),
      net_per_attempt_after_fee: r2(payg.reduce((a, b) => a + b, 0) / n - P.fee), payout_per_funded_month: fdays ? r2(fpaid / Math.max(1, fdays / 30.44)) : 0,
      days_start_to_first_payout: med(dfirst)};
  }
  // dump parts [{d0, t}] -> trades [[dayNumber, net, mae]]
  function decode(parts) { const out = []; for (const p of parts) { let d = d2n(p.d0); p.t.split(";").forEach((row, i) => { const [g, n, m] = row.split(",").map(Number); if (i) d += g; out.push([d, n, m]); }); } return out; }
  // merge strategies into one shared account: same-day trades kept in time-agnostic order (all MAEs counted before nets
  // when `worst` = true: conservative simultaneous-adverse assumption)
  function merge(list, worst = true) {
    const m = new Map();
    for (const tr of list) for (const [d, n, a] of tr) { if (!m.has(d)) m.set(d, [0, 0]); const v = m.get(d); v[0] += n; v[1] += a; }
    return [...m.entries()].sort((a, b) => a[0] - b[0]).map(([d, v]) => [d, v[0], v[1]]);
  }
  function stats(tr) {
    const ds = tr.map(x => x[0]); const t0 = ds[0], t1 = ds[ds.length - 1]; const W = new Map();
    for (let w = wk(t0); w <= wk(t1); w += 7) W.set(w, 0);
    for (const [d, n] of tr) W.set(wk(d), (W.get(wk(d)) || 0) + n);
    const w = [...W.values()], mu = w.reduce((a, b) => a + b, 0) / w.length, sd = Math.sqrt(w.reduce((a, b) => a + (b - mu) ** 2, 0) / w.length);
    let eq = 0, pk = 0, dd = 0, gp = 0, gl = 0; for (const [, n] of tr) { eq += n; pk = Math.max(pk, eq); dd = Math.max(dd, pk - eq); if (n > 0) gp += n; else gl -= n; }
    const days = [...new Set(ds)]; let g7 = 0, mx = 0; for (let i = 1; i < days.length; i++) { const g = days[i] - days[i - 1]; if (g > 7) g7++; mx = Math.max(mx, g); }
    const wkset = new Set(days.map(wk)); const sorted = [...w].sort((a, b) => a - b);
    return {n: tr.length, weeks: w.length, wk_avg: Math.round(mu * 100) / 100, wk_med: sorted[sorted.length >> 1], pf: Math.round(1000 * gp / gl) / 1000,
      sharpe: Math.round(100 * mu / sd * Math.sqrt(52)) / 100, max_dd: Math.round(dd), no_trade_weeks_pct: Math.round(1000 * (w.length - wkset.size) / w.length) / 10, gaps_gt7d: g7, longest_gap_d: mx};
  }
  return {PLANS, study, decode, merge, stats, byDay, d2n};
})();
"ok"
