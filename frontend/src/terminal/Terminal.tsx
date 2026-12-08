import { MarketPage } from "./alpha/Markets";
import { PortfolioPage, StrategyPage } from "./pages/Portfolio";
import type { ReactNode } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "./AppShell";
import { ActivityPage } from "./pages/Activity";
import { EnginePage } from "./pages/Engine";
import { SettingsPage } from "./pages/Settings";
import { TradesPage } from "./pages/Trades";
import { PerformancePage } from "./pages/Performance";
import { ResearchTrialPage } from "./pages/ResearchTrial";
import { TradeProofPage } from "./pages/TradeProof";
import { DashboardProvider } from "./store";
import { MirrorPage, MirrorTradePage } from "./pages/Mirror";
import { BotsPage } from "./pages/Bots";
import { BotChartPage } from "./pages/BotChart";
import { BotTradeProofPage } from "./pages/BotTradeProof";
import { MffuPage } from "./pages/Mffu";
import { HomeV2Page } from "./alpha/HomeV2";
import { TradesV2Page } from "./alpha/TradesV2";
import { AlphaHubPage } from "./alpha/AlphaHub";
import { ResultsV2Page } from "./alpha/ResultsV2";

/** Page routes, shared by the app and tests (tests supply their own router). */
export function TerminalRoutes(): ReactNode {
  return (
    <AppShell>
      <Routes>
        <Route path="/" element={<HomeV2Page />} />
        <Route path="/trades" element={<TradesV2Page />} />
        <Route path="/trades/records" element={<TradesPage />} />
        <Route path="/alpha" element={<AlphaHubPage />} />
        <Route path="/markets/:asset" element={<MarketPage />} />
        <Route path="/results" element={<ResultsV2Page />} />
        <Route path="/trades/:id" element={<TradeProofPage />} />
        <Route path="/performance" element={<PerformancePage />} />
        <Route path="/engine" element={<EnginePage />} />
        <Route path="/mirror" element={<MirrorPage />} />
        <Route path="/research" element={<MirrorPage />} />
        <Route path="/research/mffu" element={<MffuPage />} />
        <Route path="/research/trial" element={<ResearchTrialPage />} />
        <Route path="/bots" element={<BotsPage />} />
        <Route path="/bots/:id/chart" element={<BotChartPage />} />
        <Route path="/bots/trade/:id" element={<BotTradeProofPage />} />
        <Route path="/mirror/trade/:id" element={<MirrorTradePage />} />
        <Route path="/portfolio" element={<PortfolioPage />} />
        <Route path="/portfolio/:symbol" element={<StrategyPage />} />
        <Route path="/activity" element={<ActivityPage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AppShell>
  );
}

export function Terminal({ onSignedOut, onExpired }: { onSignedOut: () => void; onExpired: () => void }) {
  return (
    <BrowserRouter>
      <DashboardProvider onSignedOut={onSignedOut} onExpired={onExpired}>
        <TerminalRoutes />
      </DashboardProvider>
    </BrowserRouter>
  );
}
