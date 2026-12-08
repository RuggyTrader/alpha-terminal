// Pure PAPER wallet valuation, shared by the dashboard (walletSummary, marks from the dashboard's own refresh) and the
// equity recorder (marks from its own verified, time-stamped price observations). Integer micro-dollars throughout.
// Equity = book (available + reserved) − shortfall + unrealized P&L. If ANY open position of a scope has no price, that
// scope's unrealized P&L and equity are null (unknown): unrealized P&L is never assumed to be zero.

export interface WalletBalances {
  wallet: string;
  available_micro: number;
  reserved_micro: number;
  realized_pnl_micro: number;
  net_funding_micro: number;
  fees_micro?: number | null;
  shortfall_micro?: number | null;
}
export interface OpenLeg { wallet: string; symbol?: string; qty: number; avg_entry_price: number; multiplier: number }
export interface Valued {
  available: number; reserved: number; realized: number; fees: number; shortfall: number; net_funding: number;
  unrealized: number | null; equity: number | null; open_positions: number;
}

const toMicro = (usd: number) => Math.round(usd * 1_000_000);

export function valueWallets<L extends OpenLeg>(wallets: WalletBalances[], legs: L[], mark: (leg: L) => number | null | undefined) {
  const out = wallets.map((w) => {
    const mine = legs.filter((l) => l.wallet === w.wallet);
    const marks = mine.map((l) => mark(l));
    const known = marks.every((m) => m !== null && m !== undefined && Number.isFinite(m));
    const upl = known ? mine.reduce((s, l, i) => s + ((marks[i] as number) - l.avg_entry_price) * l.qty * l.multiplier, 0) : null;
    const available = Number(w.available_micro), reserved = Number(w.reserved_micro), shortfall = Number(w.shortfall_micro ?? 0);
    const unrealized = upl === null ? null : toMicro(upl);
    const v: Valued & { wallet: string } = {
      wallet: w.wallet, available, reserved, realized: Number(w.realized_pnl_micro), fees: Number(w.fees_micro ?? 0), shortfall,
      net_funding: Number(w.net_funding_micro), unrealized, equity: unrealized === null ? null : available + reserved - shortfall + unrealized,
      open_positions: mine.length,
    };
    return v;
  });
  const sum = (k: keyof Omit<Valued, "unrealized" | "equity">) => out.reduce((s, w) => s + w[k], 0);
  const allKnown = out.every((w) => w.unrealized !== null);
  const unrealized = allKnown ? out.reduce((s, w) => s + (w.unrealized as number), 0) : null;
  // Positions whose wallet is not a funded wallet cannot be attributed: the portfolio total is then unknown, too.
  const orphan = legs.some((l) => !wallets.some((w) => w.wallet === l.wallet));
  const book = sum("available") + sum("reserved");
  const totals: Valued = {
    available: sum("available"), reserved: sum("reserved"), realized: sum("realized"), fees: sum("fees"), shortfall: sum("shortfall"),
    net_funding: sum("net_funding"), unrealized: orphan ? null : unrealized,
    equity: orphan || unrealized === null ? null : book - sum("shortfall") + unrealized, open_positions: legs.length,
  };
  return { wallets: out, totals };
}
