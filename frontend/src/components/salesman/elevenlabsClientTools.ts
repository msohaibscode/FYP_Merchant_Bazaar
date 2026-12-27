/**
 * Client tools exposed to the ElevenLabs Conversational AI agent.
 * Reuses the storefront's exact `salesman:action` & smooth-scroll pipeline:
 *  - show_product(product_id) -> 900-1200ms eased scroll + highlight, full grid intact
 *  - show_category(category)  -> category lock + scroll to first in-stock product (supports 0-category stores)
 *  - open_checkout()          -> opens cart drawer (or navigates if requested)
 *  - pause_salesman()         -> honest paused state, cancels actions, blocks screen movement
 *  - resume_salesman()        -> resumes active interaction
 */

const CATEGORY_KEYWORDS: Array<[string, string[]]> = [
  ["Watches", ["watch", "watches", "ghari", "ghadi", "wristwatch", "timepiece"]],
  ["Headphones", ["headphone", "headphones", "earbud", "earbuds", "earphone", "earphones", "airpods"]],
  ["Rings", ["ring", "rings", "angoothi"]],
  ["Wallets", ["wallet", "wallets", "batwa"]],
  ["Bags", ["bag", "bags", "handbag", "handbags", "tote", "purse", "backpack"]],
  ["Dupattas", ["dupatta", "dupattas", "scarf", "shawl"]],
  ["Shoes", ["shoe", "shoes", "sneaker", "sneakers", "joota", "jootay", "sandal", "sandals"]],
  ["Sunglasses", ["sunglass", "sunglasses", "glasses", "chashma", "goggles"]],
  ["Bottles", ["bottle", "bottles", "flask", "thermos"]],
  ["Kurtas", ["kurta", "kurtas", "kameez"]],
  ["Chains", ["chain", "chains", "necklace", "locket"]],
];

export function inferCategoryFromProductName(text: string): string | null {
  const lower = (text || "").toLowerCase();
  const tokens = new Set(lower.match(/[a-z0-9]+/g) || []);
  for (const [canon, kws] of CATEGORY_KEYWORDS) {
    if (kws.some((k) => tokens.has(k) || (k.length >= 4 && lower.includes(k)))) {
      return canon;
    }
  }
  return null;
}

export interface ElevenLabsClientToolDeps {
  getPaused: () => boolean;
  setPaused: (paused: boolean) => void;
  setLockedCategory: (category: string | null) => void;
  onStatusMessage?: (text: string) => void;
}

export function buildElevenLabsClientTools(deps: ElevenLabsClientToolDeps) {
  const dispatchAction = (detail: Record<string, unknown>) => {
    if (typeof window === "undefined") return;
    window.dispatchEvent(new CustomEvent("salesman:action", { detail }));
  };

  return {
    show_product: ({ product_id }: { product_id?: string }) => {
      console.log("[ElevenLabs][ClientTool] show_product", { product_id, paused: deps.getPaused() });
      if (deps.getPaused()) {
        return JSON.stringify({ ok: false, reason: "paused", message: "Salesman is paused; screen movement blocked." });
      }
      const pid = String(product_id || "").trim();
      if (!pid) {
        return JSON.stringify({ ok: false, reason: "missing_product_id" });
      }
      let prodName = "";
      let prodPrice: number | undefined;
      let prodImage: string | undefined;
      if (typeof document !== "undefined") {
        const card = document.querySelector(`[data-product-id="${pid}"]`) as HTMLElement | null;
        prodName = card?.getAttribute("data-product-name") || "";
        const rawPrice = Number(card?.getAttribute("data-product-price") || "");
        if (Number.isFinite(rawPrice) && rawPrice > 0) prodPrice = rawPrice;
        prodImage = card?.getAttribute("data-product-image") || undefined;
      }
      dispatchAction({
        action: "highlight_product",
        product: { id: pid, name: prodName, ...(prodPrice !== undefined ? { price: prodPrice } : {}), ...(prodImage ? { image_url: prodImage } : {}) },
        deferScroll: false,
      });
      return JSON.stringify({ ok: true, action: "highlight_product", product_id: pid, product_name: prodName || null });
    },

    show_category: ({ category }: { category?: string }) => {
      console.log("[ElevenLabs][ClientTool] show_category", { category, paused: deps.getPaused() });
      if (deps.getPaused()) {
        return JSON.stringify({ ok: false, reason: "paused", message: "Salesman is paused; screen movement blocked." });
      }
      const rawCat = String(category || "").trim();
      const targetCanon = (inferCategoryFromProductName(rawCat) || rawCat).toLowerCase();
      if (!targetCanon) {
        return JSON.stringify({ ok: false, reason: "missing_category" });
      }
      deps.setLockedCategory(inferCategoryFromProductName(rawCat) || rawCat);

      let matched: Array<{ id: string; name: string }> = [];
      if (typeof document !== "undefined") {
        const cards = Array.from(document.querySelectorAll<HTMLElement>("[data-product-id]"));
        matched = cards
          .filter((el) => {
            const stock = Number(el.getAttribute("data-product-stock") ?? "1");
            if (stock <= 0) return false;
            const dbCat = (el.getAttribute("data-product-category") || "").trim().toLowerCase();
            const name = el.getAttribute("data-product-name") || "";
            const inferred = (inferCategoryFromProductName(name) || "").toLowerCase();
            return (
              (dbCat && (dbCat === targetCanon || dbCat.includes(targetCanon) || targetCanon.includes(dbCat))) ||
              inferred === targetCanon
            );
          })
          .map((el) => {
            const rawPrice = Number(el.getAttribute("data-product-price") || "");
            const img = el.getAttribute("data-product-image") || "";
            return {
              id: el.getAttribute("data-product-id") || "",
              name: el.getAttribute("data-product-name") || "",
              ...(Number.isFinite(rawPrice) && rawPrice > 0 ? { price: rawPrice } : {}),
              ...(img ? { image_url: img } : {}),
            };
          })
          .filter((x) => Boolean(x.id));
      }

      if (matched.length > 0) {
        dispatchAction({
          action: "highlight_product",
          product: matched[0],
          products: matched,
          deferScroll: false,
        });
      }
      return JSON.stringify({
        ok: matched.length > 0,
        category: inferCategoryFromProductName(rawCat) || rawCat,
        highlighted_product_id: matched[0]?.id ?? null,
        count: matched.length,
      });
    },

    open_checkout: () => {
      console.log("[ElevenLabs][ClientTool] open_checkout", { paused: deps.getPaused() });
      if (deps.getPaused()) {
        return JSON.stringify({ ok: false, reason: "paused" });
      }
      dispatchAction({ action: "open_cart" });
      return JSON.stringify({ ok: true, action: "open_cart" });
    },

    pause_salesman: () => {
      console.log("[ElevenLabs][ClientTool] pause_salesman");
      deps.setPaused(true);
      if (typeof window !== "undefined") {
        window.dispatchEvent(new CustomEvent("salesman:cancel_actions"));
      }
      deps.onStatusMessage?.("Paused");
      return JSON.stringify({ ok: true, state: "paused" });
    },

    resume_salesman: () => {
      console.log("[ElevenLabs][ClientTool] resume_salesman");
      deps.setPaused(false);
      deps.onStatusMessage?.("Resumed");
      return JSON.stringify({ ok: true, state: "active" });
    },
  };
}
