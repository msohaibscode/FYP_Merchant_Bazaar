/**
 * SalesmanCore — Shared Frontend Contract, Persona Resolver, Event Bus & Tool Layer
 * ===================================================================================
 * Zero React dependencies so it can be consumed by UI adapters AND unit-tested offline.
 *
 * Canonical 11-event contract shared by both voice adapters ('pipeline' & 'elevenlabs'):
 *   greeting | name_captured | show_product | show_category | book | checkout |
 *   pause | resume | manual_mode | order_review | order_placed
 */

export type VoiceAdapterMode = "pipeline" | "elevenlabs";
export type SalesmanGender = "male" | "female";

export type SalesmanCoreEventType =
  | "greeting"
  | "name_captured"
  | "show_product"
  | "show_category"
  | "book"
  | "checkout"
  | "pause"
  | "resume"
  | "manual_mode"
  | "order_review"
  | "order_placed";

export const CORE_EVENT_TYPES: readonly SalesmanCoreEventType[] = [
  "greeting",
  "name_captured",
  "show_product",
  "show_category",
  "book",
  "checkout",
  "pause",
  "resume",
  "manual_mode",
  "order_review",
  "order_placed",
];

export const DEFAULT_SALESMAN_NAME = "Asad";

export interface ResolvedSalesmanPersona {
  name: string;
  gender: SalesmanGender;
  urduVoice: string;
  englishVoice: string;
  personaPromptNote: string;
}

const GENDER_PERSONA_MAP: Record<SalesmanGender, Omit<ResolvedSalesmanPersona, "name">> = {
  male: {
    gender: "male",
    urduVoice: "ur-PK-AsadNeural",
    englishVoice: "en-US-AndrewNeural",
    personaPromptNote:
      "Speak warmly as a respectful male shop salesman using masculine Urdu verbs (kar sakta hoon, dikha deta hoon).",
  },
  female: {
    gender: "female",
    urduVoice: "ur-PK-UzmaNeural",
    englishVoice: "en-US-AvaNeural",
    personaPromptNote:
      "Speak warmly as a respectful female shop saleswoman using feminine Urdu verbs (kar sakti hoon, dikha deti hoon).",
  },
};

export function normalizeGender(raw?: string | null): SalesmanGender {
  return (raw || "").trim().toLowerCase() === "female" ? "female" : "male";
}

export function formatCoreSalesmanName(raw?: string | null, fallback = DEFAULT_SALESMAN_NAME): string {
  const txt = (raw || fallback).trim() || fallback;
  return txt
    .split(/\s+/)
    .filter(Boolean)
    .map((w) => (/^[a-zA-Z]/.test(w) ? w.charAt(0).toUpperCase() + w.slice(1) : w))
    .join(" ");
}

const MANUAL_SHOPPING_PATTERNS: RegExp[] = [
  /\bmanual\s*shopping(?:\s+karni\s+hai)?\b/i,
  /\bmanual\s*mode\b/i,
  /\b(?:main\s+)?khud\s+(?:dekh\s*(?:loonga|lunga|loongi|lungi|leta\s+hoon|leti\s+hoon)|shop(?:ping)?\s*(?:kar\s*(?:loonga|lunga|karni))?)\b/i,
  /\b(?:self\s*shop|browse\s*(?:manually|on\s*my\s*own)|no\s*salesman|close\s*(?:assistant|salesman))\b/i,
  /(?:مینوئل\s*شاپنگ|خود\s*شاپنگ|خود\s*دیکھ\s*لوں|آپ\s*کی\s*ضرورت\s*نہیں)/,
];

/**
 * Shared intent check across BOTH adapters: detects explicit manual-shopping
 * phrases ("manual shopping karni hai", "khud shopping", etc.) in Roman Urdu, English, and Urdu script.
 */
export function isManualShoppingCommand(text: string): boolean {
  const clean = (text || "").trim();
  if (!clean) return false;
  return MANUAL_SHOPPING_PATTERNS.some((re) => re.test(clean));
}

const INVALID_SAVED_NAMES = new Set([
  "guest", "user", "customer", "anonymous", "anon", "unknown", "none", "null", "undefined",
  "test", "tester", "admin", "sir", "madam", "maam", "bhai", "sahab", "saab",
  "manual", "shopping", "skip", "ok", "okay", "yes", "no",
  "hi", "hello", "hey", "salam", "aoa", "assalam", "assalamualaikum", "assalamoalaikum",
  "alaikum", "wa", "walaikum", "walekumsalam", "walaikumsalam", "ji", "haan", "han", "hanji", "jee",
  "ahamd", "asad", "ayesha", "uzma", "salman", "sohaibstore",
]);

/**
 * Validates that a persisted customer name in localStorage is a real human name
 * (not stale test garbage like 'guest', 'null', 'sir', 'manual', digits, etc.).
 */
export function isValidSavedCustomerName(raw?: string | null): boolean {
  const clean = (raw || "").trim();
  if (clean.length < 2 || clean.length > 60) return false;
  if (/\d/.test(clean)) return false;
  if (isManualShoppingCommand(clean)) return false;
  const words = clean.split(/\s+/).filter(Boolean);
  if (words.length === 0 || words.length > 3) return false;
  if (words.some((w) => INVALID_SAVED_NAMES.has(w.toLowerCase()))) return false;
  return true;
}

/**
 * Allows clean explicit welcome state reset for testing via `?welcome=reset` or `?reset_welcome=1`
 * without affecting normal visitors. Clears storage keys and strips the query flag once.
 */
export function consumeWelcomeResetParam(subdomain: string): boolean {
  if (typeof window === "undefined" || !subdomain) return false;
  try {
    const url = new URL(window.location.href);
    const wParam = (url.searchParams.get("welcome") || "").trim().toLowerCase();
    const rwParam = (url.searchParams.get("reset_welcome") || "").trim().toLowerCase();
    if (wParam !== "reset" && rwParam !== "1" && rwParam !== "true") {
      return false;
    }
    try { localStorage.removeItem(`mb_customer_name_${subdomain}`); } catch {}
    try { sessionStorage.removeItem(`mb_welcome_done_${subdomain}`); } catch {}
    try { sessionStorage.removeItem(`mb_welcome_greeted_${subdomain}`); } catch {}
    try { sessionStorage.removeItem(`mb_manual_mode_${subdomain}`); } catch {}
    try { sessionStorage.removeItem(`mb_agent_disabled_${subdomain}`); } catch {}
    url.searchParams.delete("welcome");
    url.searchParams.delete("reset_welcome");
    window.history.replaceState({}, "", url.pathname + (url.search ? url.search : "") + url.hash);
    return true;
  } catch {
    return false;
  }
}

export function resolveFrontendPersona(
  gender?: string | null,
  salesmanName?: string | null,
): ResolvedSalesmanPersona {
  const normGender = normalizeGender(gender);
  const cfg = GENDER_PERSONA_MAP[normGender];
  return {
    name: formatCoreSalesmanName(salesmanName, DEFAULT_SALESMAN_NAME),
    gender: normGender,
    urduVoice: cfg.urduVoice,
    englishVoice: cfg.englishVoice,
    personaPromptNote: cfg.personaPromptNote,
  };
}

// ── Single Category Keyword Inference (no duplication across adapters) ────────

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

export interface SalesmanCoreEvent {
  type: SalesmanCoreEventType;
  mode: VoiceAdapterMode;
  storeSlug: string;
  payload: Record<string, unknown>;
  ts: string;
}

export interface SalesmanCoreState {
  mode: VoiceAdapterMode;
  storeSlug: string;
  storeName: string;
  salesmanName: string;
  salesmanGender: SalesmanGender;
  customerName: string | null;
  lockedCategory: string | null;
  paused: boolean;
  manualMode: boolean;
  lastOrderId: string | null;
  events: SalesmanCoreEvent[];
}

export interface SalesmanCoreHooks {
  onPausedChange?: (paused: boolean) => void;
  onManualModeChange?: (manual: boolean) => void;
  onCategoryChange?: (category: string | null) => void;
  onCustomerNameChange?: (name: string) => void;
  onStatusMessage?: (text: string) => void;
  dispatchScreenAction?: (detail: Record<string, unknown>) => void;
  cancelScreenActions?: () => void;
}

export function createSalesmanCore(config: {
  mode: VoiceAdapterMode;
  storeSlug: string;
  storeName: string;
  salesmanName?: string | null;
  salesmanGender?: string | null;
  customerName?: string | null;
  hooks?: SalesmanCoreHooks;
}) {
  const persona = resolveFrontendPersona(config.salesmanGender, config.salesmanName);
  const state: SalesmanCoreState = {
    mode: config.mode,
    storeSlug: (config.storeSlug || "").toLowerCase().trim(),
    storeName: config.storeName,
    salesmanName: persona.name,
    salesmanGender: persona.gender,
    customerName: config.customerName?.trim() || null,
    lockedCategory: null,
    paused: false,
    manualMode: false,
    lastOrderId: null,
    events: [],
  };

  const hooks: SalesmanCoreHooks = config.hooks || {};

  const defaultDispatchScreen = (detail: Record<string, unknown>) => {
    if (typeof window === "undefined") return;
    window.dispatchEvent(new CustomEvent("salesman:action", { detail }));
  };

  const defaultCancelScreen = () => {
    if (typeof window === "undefined") return;
    window.dispatchEvent(new CustomEvent("salesman:cancel_actions"));
  };

  const dispatchAction = hooks.dispatchScreenAction || defaultDispatchScreen;
  const cancelActions = hooks.cancelScreenActions || defaultCancelScreen;

  const syncWindowSnapshot = () => {
    if (typeof window === "undefined") return;
    (window as any).__mbSalesmanCore = {
      mode: state.mode,
      storeSlug: state.storeSlug,
      salesmanName: state.salesmanName,
      salesmanGender: state.salesmanGender,
      customerName: state.customerName,
      lockedCategory: state.lockedCategory,
      paused: state.paused,
      manualMode: state.manualMode,
      lastOrderId: state.lastOrderId,
      events: state.events.map((e) => ({ type: e.type, payload: e.payload, mode: e.mode })),
    };
  };

  const emit = (type: SalesmanCoreEventType, payload: Record<string, unknown> = {}): SalesmanCoreEvent => {
    const evt: SalesmanCoreEvent = {
      type,
      mode: state.mode,
      storeSlug: state.storeSlug,
      payload,
      ts: new Date().toISOString(),
    };
    state.events = [...state.events.slice(-49), evt];
    console.log(`[SalesmanCore][${state.mode}] ${type}`, payload);

    switch (type) {
      case "name_captured": {
        const name = String(payload.customer_name || payload.name || "").trim();
        if (name) {
          state.customerName = name;
          if (typeof window !== "undefined" && state.storeSlug) {
            try {
              localStorage.setItem(`mb_customer_name_${state.storeSlug}`, name);
            } catch {}
          }
          hooks.onCustomerNameChange?.(name);
        }
        break;
      }
      case "pause": {
        state.paused = true;
        hooks.onPausedChange?.(true);
        cancelActions();
        hooks.onStatusMessage?.("Paused");
        break;
      }
      case "resume": {
        state.paused = false;
        state.manualMode = false;
        hooks.onPausedChange?.(false);
        hooks.onManualModeChange?.(false);
        hooks.onStatusMessage?.("Resumed");
        break;
      }
      case "manual_mode": {
        const next = payload.enabled !== undefined ? Boolean(payload.enabled) : true;
        state.manualMode = next;
        if (next) {
          cancelActions();
        }
        hooks.onManualModeChange?.(next);
        hooks.onStatusMessage?.(next ? "Manual Mode" : "Resumed");
        break;
      }
      case "show_category": {
        const cat = payload.category ? String(payload.category) : null;
        state.lockedCategory = cat;
        hooks.onCategoryChange?.(cat);
        break;
      }
      case "order_placed": {
        if (payload.order_id) {
          state.lastOrderId = String(payload.order_id);
        }
        break;
      }
      default:
        break;
    }

    syncWindowSnapshot();
    if (typeof window !== "undefined") {
      try {
        window.dispatchEvent(new CustomEvent("salesman:core_event", { detail: evt }));
      } catch {}
    }
    return evt;
  };

  syncWindowSnapshot();

  return {
    state,
    persona,
    emit,
    dispatchScreenAction: dispatchAction,
    cancelScreenActions: cancelActions,
    isMovementBlocked: () => state.paused || state.manualMode,
  };
}

export type SalesmanCoreInstance = ReturnType<typeof createSalesmanCore>;

/**
 * Shared client tool layer consumed by ElevenLabsRealtimeExperience and scripted parity tests.
 * Keeps DOM lookup, category filtering, pause/manual-mode gating, and SalesmanCore event emission
 * in ONE place with zero business duplication.
 */
export function buildCoreClientTools(core: SalesmanCoreInstance) {
  const blockedResponse = (toolName: string) => {
    const reason = core.state.manualMode ? "manual_mode" : "paused";
    const message = core.state.manualMode
      ? "Manual mode is active; screen movement blocked."
      : "Salesman is paused; screen movement blocked.";
    console.log(`[ElevenLabs][ClientTool] ${toolName} blocked`, { reason });
    return JSON.stringify({ ok: false, reason, message });
  };

  return {
    show_product: ({ product_id }: { product_id?: string }) => {
      console.log("[ElevenLabs][ClientTool] show_product", {
        product_id,
        paused: core.state.paused,
        manualMode: core.state.manualMode,
      });
      if (core.isMovementBlocked()) return blockedResponse("show_product");

      const pid = String(product_id || "").trim();
      if (!pid) return JSON.stringify({ ok: false, reason: "missing_product_id" });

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

      const prodPayload = {
        id: pid,
        name: prodName,
        ...(prodPrice !== undefined ? { price: prodPrice } : {}),
        ...(prodImage ? { image_url: prodImage } : {}),
      };
      core.emit("show_product", { product_id: pid, product_name: prodName || null, price: prodPrice ?? null });
      core.dispatchScreenAction({
        action: "highlight_product",
        product: prodPayload,
        deferScroll: false,
      });
      return JSON.stringify({ ok: true, action: "highlight_product", product_id: pid, product_name: prodName || null });
    },

    show_category: ({ category }: { category?: string }) => {
      console.log("[ElevenLabs][ClientTool] show_category", {
        category,
        paused: core.state.paused,
        manualMode: core.state.manualMode,
      });
      if (core.isMovementBlocked()) return blockedResponse("show_category");

      const rawCat = String(category || "").trim();
      const targetCanon = (inferCategoryFromProductName(rawCat) || rawCat).toLowerCase();
      if (!targetCanon) return JSON.stringify({ ok: false, reason: "missing_category" });

      const canonicalName = inferCategoryFromProductName(rawCat) || rawCat;
      let matched: Array<{ id: string; name: string; price?: number; image_url?: string }> = [];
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

      core.emit("show_category", {
        category: canonicalName,
        count: matched.length,
        highlighted_product_id: matched[0]?.id ?? null,
      });
      if (matched.length > 0) {
        core.dispatchScreenAction({
          action: "highlight_product",
          product: matched[0],
          products: matched,
          deferScroll: false,
        });
      }
      return JSON.stringify({
        ok: matched.length > 0,
        category: canonicalName,
        highlighted_product_id: matched[0]?.id ?? null,
        count: matched.length,
      });
    },

    book_product: ({ product_id, quantity = 1 }: { product_id?: string; quantity?: number }) => {
      console.log("[ElevenLabs][ClientTool] book_product", { product_id, quantity, paused: core.state.paused });
      if (core.isMovementBlocked()) return blockedResponse("book_product");
      const pid = String(product_id || "").trim();
      if (!pid) return JSON.stringify({ ok: false, reason: "missing_product_id" });

      let prodName = "";
      let prodPrice = 0;
      let prodImage: string | null = null;
      if (typeof document !== "undefined") {
        const card = document.querySelector(`[data-product-id="${pid}"]`) as HTMLElement | null;
        prodName = card?.getAttribute("data-product-name") || "";
        const parsed = Number(card?.getAttribute("data-product-price") || "0");
        if (Number.isFinite(parsed)) prodPrice = parsed;
        prodImage = card?.getAttribute("data-product-image") || null;
      }

      const cartItem = {
        product_id: pid,
        product_name: prodName || "Product",
        image_url: prodImage,
        base_price: prodPrice,
        price: prodPrice,
        quantity: Math.max(1, Number(quantity) || 1),
      };
      core.emit("book", { cart_item: cartItem });
      if (prodPrice > 0) {
        core.dispatchScreenAction({ action: "add_to_cart", cart_item: cartItem });
      }
      return JSON.stringify({ ok: true, action: "book", product_id: pid });
    },

    open_checkout: () => {
      console.log("[ElevenLabs][ClientTool] open_checkout", { paused: core.state.paused });
      if (core.isMovementBlocked()) return blockedResponse("open_checkout");
      core.emit("checkout", { action: "open_cart" });
      core.dispatchScreenAction({ action: "open_cart" });
      setTimeout(() => {
        core.dispatchScreenAction({ action: "go_to_checkout" });
      }, 650);
      return JSON.stringify({ ok: true, action: "open_cart" });
    },

    collect_order_info: ({
      customer_name,
      mobile_number,
      address,
      email,
      next_field,
    }: {
      customer_name?: string;
      mobile_number?: string;
      address?: string;
      email?: string;
      next_field?: string;
    }) => {
      console.log("[ElevenLabs][ClientTool] collect_order_info", {
        customer_name,
        has_mobile: Boolean(mobile_number),
        has_address: Boolean(address),
        next_field,
      });
      if (core.isMovementBlocked()) return blockedResponse("collect_order_info");
      const summary: Record<string, unknown> = {
        ...(customer_name ? { customer_name: String(customer_name).trim() } : {}),
        ...(email ? { customer_email: String(email).trim() } : {}),
        ...(mobile_number ? { customer_phone_raw: String(mobile_number).trim() } : {}),
        ...(address ? { delivery_address: String(address).trim() } : {}),
      };
      const field = next_field || (!customer_name ? "name" : !email ? "email" : !mobile_number ? "phone" : !address ? "address" : "review");
      if (field === "review") {
        core.emit("order_review", { order_summary: summary });
      }
      core.dispatchScreenAction({
        action: field === "review" ? "confirm_order" : "collect_order_info",
        order_field: field,
        order_summary: summary,
      });
      return JSON.stringify({ ok: true, order_field: field, order_summary: summary });
    },

    order_review: ({ order_summary }: { order_summary?: Record<string, unknown> }) => {
      console.log("[ElevenLabs][ClientTool] order_review", { order_summary });
      core.emit("order_review", { order_summary: order_summary || {} });
      core.dispatchScreenAction({ action: "confirm_order", order_summary: order_summary || {} });
      return JSON.stringify({ ok: true, action: "order_review" });
    },

    order_placed: ({ order_id }: { order_id?: string }) => {
      console.log("[ElevenLabs][ClientTool] order_placed", { order_id });
      const oid = String(order_id || "").trim();
      core.emit("order_placed", { order_id: oid });
      if (oid) {
        core.dispatchScreenAction({ action: "order_placed", order_id: oid });
      }
      return JSON.stringify({ ok: true, action: "order_placed", order_id: oid || null });
    },

    capture_customer_name: ({ customer_name }: { customer_name?: string }) => {
      console.log("[ElevenLabs][ClientTool] capture_customer_name", { customer_name });
      const clean = String(customer_name || "").trim();
      if (!clean) return JSON.stringify({ ok: false, reason: "missing_name" });
      core.emit("name_captured", { customer_name: clean });
      return JSON.stringify({ ok: true, customer_name: clean });
    },

    pause_salesman: () => {
      console.log("[ElevenLabs][ClientTool] pause_salesman");
      core.emit("pause", {});
      return JSON.stringify({ ok: true, state: "paused" });
    },

    resume_salesman: () => {
      console.log("[ElevenLabs][ClientTool] resume_salesman");
      core.emit("resume", {});
      return JSON.stringify({ ok: true, state: "active" });
    },

    manual_mode: ({ enabled = true }: { enabled?: boolean }) => {
      console.log("[ElevenLabs][ClientTool] manual_mode", { enabled });
      core.emit("manual_mode", { enabled: Boolean(enabled) });
      return JSON.stringify({ ok: true, manual_mode: Boolean(enabled) });
    },
  };
}

/**
 * Normalizes backend pipeline `/chat` response (`core_events` or legacy `tool_call`)
 * into the exact same `SalesmanCore` event emissions as ElevenLabs.
 */
export function emitPipelineBackendEvents(
  core: SalesmanCoreInstance,
  responseData: {
    core_events?: Array<{ event?: string; payload?: Record<string, unknown> }>;
    tool_call?: {
      action?: string;
      product?: Record<string, any>;
      products?: Array<Record<string, any>>;
      filter_params?: Record<string, any>;
      cart_item?: Record<string, any>;
      order_summary?: Record<string, any>;
      order_id?: string;
    } | null;
    customer_name?: string | null;
  },
): void {
  if (Array.isArray(responseData.core_events) && responseData.core_events.length > 0) {
    const types = new Set(responseData.core_events.map((e) => e?.event));
    if (
      responseData.tool_call?.action === "collect_order_info" &&
      responseData.tool_call?.cart_item &&
      !types.has("book")
    ) {
      core.emit("book", { cart_item: responseData.tool_call.cart_item });
    }
    for (const ev of responseData.core_events) {
      if (ev?.event && (CORE_EVENT_TYPES as readonly string[]).includes(ev.event)) {
        core.emit(ev.event as SalesmanCoreEventType, ev.payload || {});
      }
    }
    return;
  }

  if (responseData.customer_name) {
    core.emit("name_captured", { customer_name: responseData.customer_name });
  }
  const tc = responseData.tool_call;
  if (!tc?.action) return;

  switch (tc.action) {
    case "filter_products":
    case "show_all_products": {
      const cat =
        tc.filter_params?.category_name ||
        (tc.action === "show_all_products" ? "all" : tc.product?.category_name || tc.product?.category || null);
      if (cat) {
        core.emit("show_category", {
          category: cat,
          count: tc.products?.length ?? 0,
          highlighted_product_id: tc.product?.id ?? tc.products?.[0]?.id ?? null,
        });
      } else if (tc.product) {
        core.emit("show_product", { product: tc.product });
      }
      break;
    }
    case "highlight_product":
    case "open_product":
      core.emit("show_product", { product: tc.product || tc.products?.[0] || {} });
      break;
    case "add_to_cart":
      core.emit("book", { cart_item: tc.cart_item || {} });
      break;
    case "go_to_checkout":
    case "go_home":
      core.emit("checkout", { action: tc.action });
      break;
    case "confirm_order":
    case "collect_order_info":
      if (tc.action === "collect_order_info" && tc.cart_item) {
        core.emit("book", { cart_item: tc.cart_item });
      }
      core.emit("order_review", { order_summary: tc.order_summary || {} });
      break;
    case "order_placed":
      core.emit("order_placed", { order_id: tc.order_id || null });
      break;
    default:
      break;
  }
}
