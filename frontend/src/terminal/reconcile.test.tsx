// Integration of the ALPHA redesign (010c7ce) with the production lineage (4e26fe3): the production-only pages and
// links keep working inside the redesigned navigation.
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { legacyTradesTarget } from "./alpha/TradesV2";
import { readMotion } from "./alpha/motionPref";
import { NAV, activeIndex } from "./AppShell";
import { initialFeedState } from "./poller";
import { idleSignOut } from "./signOut";
import { DashboardContext } from "./store";
import { TerminalRoutes } from "./Terminal";

const render = (path: string) => renderToStaticMarkup(
  <MemoryRouter initialEntries={[path]}>
    <DashboardContext.Provider value={{ state: initialFeedState, refresh: () => {}, signOut: idleSignOut, doSignOut: () => {}, dismissSignOut: () => {}, reconnected: false }}>
      <TerminalRoutes />
    </DashboardContext.Provider>
  </MemoryRouter>,
);

afterEach(() => { vi.unstubAllGlobals(); });

describe("branch reconciliation", () => {
  it("links from the production Trades hub open the page that now holds the view, with their filters", () => {
    const t = (q: string) => legacyTradesTarget(new URLSearchParams(q));
    expect(t("view=performance&bot=ALPHA-02")).toBe("/performance?bot=ALPHA-02");
    expect(t("view=activity")).toBe("/activity");
    expect(t("view=records&bot=ALPHA-01")).toBe("/trades/records?bot=ALPHA-01");
    expect(t("bot=ALPHA-03")).toBe("/trades/records?bot=ALPHA-03"); // Bots page and trade-proof back links
    expect(t("signal=abc")).toBe("/trades/records?signal=abc");
    expect(t("view=completed")).toBeNull();
    expect(t("view=open")).toBeNull();
    expect(t("asset=crypto")).toBeNull(); // the redesign's own filter stays on Trades
    expect(t("")).toBeNull();
  });

  it("keeps the production research trial and S3 shadow page under the ALPHA tab", () => {
    const html = render("/research/trial");
    expect(html).toContain("Research · ");
    expect(html).toContain("BTC daily trend forward trial");
    expect(NAV[activeIndex("/research/trial")].to).toBe("/alpha");
  });

  it("keeps the redesign's five destinations and the MFFU research route", () => {
    expect(NAV.map((n) => n.label)).toEqual(["Home", "Trades", "ALPHA", "Results", "Settings"]);
    expect(render("/research/mffu")).toContain("MFFU");
  });

  it("carries a 'Reduced' animation choice from the production Settings over to the one Motion setting", () => {
    const store = new Map<string, string>([["at-motion", "reduced"]]);
    vi.stubGlobal("localStorage", { getItem: (k: string) => store.get(k) ?? null, setItem: (k: string, v: string) => { store.set(k, v); }, removeItem: (k: string) => { store.delete(k); } });
    expect(readMotion()).toBe("reduce");
    store.set("alpha.motion.v1", "system"); // an explicit choice in the redesign wins
    expect(readMotion()).toBe("system");
    store.clear();
    expect(readMotion()).toBe("system");
  });
});
