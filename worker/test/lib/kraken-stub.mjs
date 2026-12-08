// Local stand-in for Kraken's public Ticker endpoint, for Worker tests (127.0.0.1 only; the Worker accepts a loopback
// KRAKEN_API_BASE). It makes tests independent of Kraken's availability: on 2026-11-09 the live API returned HTTP 503 /
// "EService:Internal error", which failed tests that had nothing to do with market data.
//
// Quotes:
//   SOLUSD  a REAL recorded Kraken SOLUSD 5m close from the committed engine fixture (default: the last candle).
//   others  labelled TEST quotes (the repository holds no recorded data for them). Tests that use them assert rules
//           that hold at any realistic price (e.g. 1 BTC is above the $5,000 order limit), never a market value.
// A test can change a quote with set(symbol, price) or make the endpoint fail with fail(true). /0/public/Trades returns
// the quote as the last trade, traded tradeAge(s) seconds ago (default 1); requests.trades counts those calls.

import http from "node:http";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const SOL = JSON.parse(readFileSync(join(HERE, "..", "..", "..", "engine", "test", "fixtures", "SOLUSD-5m-kraken.json"), "utf8")).candles;

/** Kraken pair (as the Worker requests it) → result key (as Kraken returns it). Same as worker/src/instruments.ts. */
const KEYS = { SOLUSD: "SOLUSD", XBTUSD: "XXBTZUSD", ETHUSD: "XETHZUSD", HYPEUSD: "HYPEUSD", KAITOUSD: "KAITOUSD" };

export const TEST_QUOTES = Object.freeze({ XBTUSD: 100000, ETHUSD: 3500, HYPEUSD: 40, KAITOUSD: 1.5 }); // TEST values, not market data

/** TEST OHLC for XBTUSD (TEST values, not market data): a steady uptrend of daily candles ending yesterday and flat
 *  intraday candles, so the forward-trial job has something to process. Rows as Kraken returns them. */
function testOhlc(interval, nowMs) {
  const step = interval * 60_000, end = Math.floor(nowMs / step) * step, rows = [];
  for (let t = end - 720 * step; t <= end; t += step) {
    const days = (t - end) / 86_400_000, p = 100000 * Math.pow(1.002, days);
    rows.push([t / 1000, String(p), String(p * 1.01), String(p * 0.99), String(p * 1.0005), String(p), "1.0", 10]);
  }
  return rows;
}

export async function startKrakenStub({ sol = SOL.at(-1).c } = {}) {
  const quotes = { SOLUSD: sol, ...TEST_QUOTES };
  let failing = false, tradeAgeS = 1;
  const requests = { trades: 0 };
  const server = http.createServer((req, res) => {
    const url = new URL(req.url, "http://127.0.0.1");
    if (req.method === "GET" && url.pathname === "/0/public/OHLC") {
      if (failing) { res.writeHead(503, { "Content-Type": "application/json" }).end("{}"); return; }
      const interval = Number(url.searchParams.get("interval") ?? 1);
      res.writeHead(200, { "Content-Type": "application/json" }).end(JSON.stringify({ error: [], result: { XXBTZUSD: testOhlc(interval, Date.now()), last: Math.floor(Date.now() / 1000) } }));
      return;
    }
    if (req.method === "GET" && url.pathname === "/0/public/Trades") { // last trade (equity valuation); TEST trade time = now − tradeAgeS
      requests.trades += 1;
      if (failing) { res.writeHead(503, { "Content-Type": "application/json" }).end("{}"); return; }
      const pair = url.searchParams.get("pair") ?? "", t = (Date.now() - tradeAgeS * 1000) / 1000;
      const result = KEYS[pair] && quotes[pair] > 0 ? { [KEYS[pair]]: [[String(quotes[pair]), "0.1", t, "b", "m", "", 1]], last: String(Math.round(t * 1e9)) } : {};
      res.writeHead(200, { "Content-Type": "application/json" }).end(JSON.stringify({ error: [], result }));
      return;
    }
    if (req.method !== "GET" || url.pathname !== "/0/public/Ticker") { res.writeHead(404).end(); return; }
    if (failing) { res.writeHead(503, { "Content-Type": "application/json" }).end("{}"); return; }
    const result = {};
    for (const pair of (url.searchParams.get("pair") ?? "").split(",")) if (KEYS[pair] && quotes[pair] > 0) result[KEYS[pair]] = { c: [String(quotes[pair]), "1.0"] };
    res.writeHead(200, { "Content-Type": "application/json" }).end(JSON.stringify({ error: [], result }));
  });
  await new Promise((r) => server.listen(0, "127.0.0.1", r));
  server.unref();
  return {
    base: `http://127.0.0.1:${server.address().port}`,
    set: (pair, price) => { quotes[pair] = price; },
    fail: (on) => { failing = on; },
    tradeAge: (s) => { tradeAgeS = s; },
    requests,
    close: () => new Promise((r) => server.close(r)),
  };
}
