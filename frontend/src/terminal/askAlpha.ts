// "Ask ALPHA about this trade": any card or proof page opens the assistant with that exact trade as context (its
// normalized TradeView), so the owner never has to describe which trade they mean.
import type { TradeView } from "./tradeStory";

export interface AskRequest { trade: TradeView; question?: string }
export const ASK_EVENT = "alpha:ask";
export function askAlpha(req: AskRequest) {
  if (typeof window !== "undefined") window.dispatchEvent(new CustomEvent<AskRequest>(ASK_EVENT, { detail: req }));
}

/** Opens the ALPHA Assistant without a trade in context (the ALPHA tab's "Ask ALPHA" button). */
export const OPEN_ASSISTANT_EVENT = "alpha:open-assistant";
export function openAssistant() {
  if (typeof window !== "undefined") window.dispatchEvent(new Event(OPEN_ASSISTANT_EVENT));
}
