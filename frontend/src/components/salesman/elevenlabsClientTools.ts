/**
 * Compatibility shim — delegates 100% of ElevenLabs client tool logic to shared `SalesmanCore`.
 * Zero duplicated keyword maps or business logic remain here.
 */
import {
  buildCoreClientTools,
  createSalesmanCore,
  inferCategoryFromProductName,
} from "./salesmanCore";

export { inferCategoryFromProductName };

export interface ElevenLabsClientToolDeps {
  getPaused: () => boolean;
  setPaused: (paused: boolean) => void;
  setLockedCategory: (category: string | null) => void;
  onStatusMessage?: (text: string) => void;
  storeSlug?: string;
  storeName?: string;
}

export function buildElevenLabsClientTools(deps: ElevenLabsClientToolDeps) {
  const core = createSalesmanCore({
    mode: "elevenlabs",
    storeSlug: deps.storeSlug || "store",
    storeName: deps.storeName || "Store",
    hooks: {
      onPausedChange: deps.setPaused,
      onCategoryChange: deps.setLockedCategory,
      onStatusMessage: deps.onStatusMessage,
    },
  });
  core.state.paused = deps.getPaused();

  const tools = buildCoreClientTools(core);
  // Keep synchronous getPaused() check respected for external mock callers
  return {
    ...tools,
    show_product: (args: { product_id?: string }) => {
      core.state.paused = deps.getPaused();
      return tools.show_product(args);
    },
    show_category: (args: { category?: string }) => {
      core.state.paused = deps.getPaused();
      return tools.show_category(args);
    },
    open_checkout: () => {
      core.state.paused = deps.getPaused();
      return tools.open_checkout();
    },
    pause_salesman: () => tools.pause_salesman(),
    resume_salesman: () => tools.resume_salesman(),
  };
}
