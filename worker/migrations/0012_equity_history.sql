-- 0012: verified equity history (worker/src/equity.ts; docs/redesign/PHASE3-EQUITY-ARCHITECTURE.md rev. 2).
-- Purely additive: three new tables, no existing table, row, balance, position or setting changes. Workers released
-- before this migration never read them; this Worker treats their absence as "not installed" and does nothing.
-- Numbered 0012 because 0011 is used by the unmerged shadow/phase3 branch (production ends at 0010, verified
-- 2026-12-07); migrations are recorded by file name, so the unused number is harmless.
-- Nothing here is backfilled: rows exist only for minutes the recorder actually observed (source 'CRON').

-- One row per scope per recorded minute. Scope: 'PORTFOLIO' (every funded PAPER wallet, as in the dashboard totals) or
-- one portfolio_wallets.wallet. Broker, mirror, trial, shadow and research balances are never recorded here.
CREATE TABLE IF NOT EXISTS equity_snapshots (
  scope TEXT NOT NULL,
  bucket_min INTEGER NOT NULL,                 -- floor(scheduled time / 60000): one row per minute at most
  observed_at TEXT NOT NULL,                   -- Worker clock when the ledger was read (ISO-8601 UTC)
  epoch INTEGER NOT NULL DEFAULT 1,            -- ledger epoch; a reset (journal shrinks) starts a new one
  currency TEXT NOT NULL DEFAULT 'USD' CHECK (currency = 'USD'),
  status TEXT NOT NULL CHECK (status IN ('OK', 'STALE', 'UNKNOWN_PRICE')),
  equity_micro INTEGER,                        -- NULL when any open position could not be valued; never 0 by default
  unrealized_micro INTEGER,                    -- NULL when unknown
  available_micro INTEGER NOT NULL,
  reserved_micro INTEGER NOT NULL,
  shortfall_micro INTEGER NOT NULL,
  realized_micro INTEGER NOT NULL,
  fees_micro INTEGER NOT NULL,
  ext_cum_micro INTEGER NOT NULL,              -- cumulative external flows (PORTFOLIO: deposits − withdrawals;
                                               --   wallet: its net funding incl. transfers)
  flow_in_micro INTEGER NOT NULL DEFAULT 0,    -- external flows since this scope's previous row
  flow_out_micro INTEGER NOT NULL DEFAULT 0,
  flow_count INTEGER NOT NULL DEFAULT 0,
  nav REAL,                                    -- unit value (1 at inception); NULL when not established
  units REAL,
  ret REAL,                                    -- Modified Dietz return since base (NULL: none claimed)
  ret_flags INTEGER NOT NULL DEFAULT 0,        -- equity_math.ts Q bitmask
  base_bucket_min INTEGER,                     -- last verified point of the current unit series (self when verified)
  base_equity_micro INTEGER,
  base_nav REAL,
  base_journal_id INTEGER,
  peak_nav REAL,                               -- running NAV peak of the unit series (drawdown)
  open_positions INTEGER NOT NULL,
  price_source TEXT NOT NULL,                  -- NONE_NEEDED | kraken:trades | MIXED | NO_POLICY | PROVIDER_FAILED
  price_retrieved_at TEXT,                     -- when the Worker received the prices
  oldest_market_at TEXT,                       -- oldest market trade time among the prices used
  price_age_s INTEGER,                         -- retrieval time − oldest market trade time
  journal_max_id INTEGER NOT NULL,             -- portfolio_entries id read in the same consistent batch
  source TEXT NOT NULL DEFAULT 'CRON' CHECK (source IN ('CRON', 'LEDGER_BACKFILL')),
  worker_version TEXT,
  PRIMARY KEY (scope, bucket_min)
) WITHOUT ROWID;

-- The valuation prices each recorded minute used (audit): market trade time and retrieval time kept apart.
CREATE TABLE IF NOT EXISTS equity_prices (
  bucket_min INTEGER NOT NULL,
  symbol TEXT NOT NULL,
  price REAL,
  source TEXT NOT NULL,
  market_at TEXT,                              -- the trade's own time (Kraken)
  retrieved_at TEXT,                           -- when the Worker received it
  error TEXT,
  PRIMARY KEY (bucket_min, symbol)
) WITHOUT ROWID;

-- Hourly ('H') and UTC-daily ('D') summaries. max_dd_intra is the exact NAV drawdown inside the bucket; with nav_high
-- and nav_low it composes exactly across buckets (equity_math.ts composeDrawdown).
CREATE TABLE IF NOT EXISTS equity_rollups (
  scope TEXT NOT NULL,
  period TEXT NOT NULL CHECK (period IN ('H', 'D')),
  bucket INTEGER NOT NULL,                     -- floor(ms / 3_600_000) or floor(ms / 86_400_000)
  epoch INTEGER NOT NULL,
  currency TEXT NOT NULL DEFAULT 'USD' CHECK (currency = 'USD'),
  eq_open INTEGER, eq_open_t INTEGER, eq_close INTEGER, eq_close_t INTEGER,
  eq_high INTEGER, eq_high_t INTEGER, eq_low INTEGER, eq_low_t INTEGER,
  nav_open REAL, nav_close REAL, nav_high REAL, nav_high_t INTEGER, nav_low REAL, nav_low_t INTEGER,
  max_dd_intra REAL,
  ext_close_micro INTEGER,
  flow_net_micro INTEGER NOT NULL, flow_in_micro INTEGER NOT NULL, flow_out_micro INTEGER NOT NULL, flow_count INTEGER NOT NULL,
  min_expected INTEGER NOT NULL, min_ok INTEGER NOT NULL, min_stale INTEGER NOT NULL, min_unknown INTEGER NOT NULL, min_missing INTEGER NOT NULL,
  quality_flags INTEGER NOT NULL DEFAULT 0,
  computed_at TEXT NOT NULL,
  PRIMARY KEY (scope, period, bucket)
) WITHOUT ROWID;
