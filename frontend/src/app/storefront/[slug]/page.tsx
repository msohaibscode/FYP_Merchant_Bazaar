"use client";

import React, { useState, useEffect, useRef, useCallback } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { CartProvider, useCart } from "@/context/CartContext";
import CartDrawer from "@/components/storefront/CartDrawer";
import ProductQuickView from "@/components/storefront/ProductQuickView";
import AISalesmanExperience from "@/components/salesman/AISalesmanExperience";
import Preloader from "@/components/common/Preloader";
import api from "@/lib/api";

interface ProductImage {
  id: string;
  image_url: string;
}

interface Variant {
  id: string;
  variant_type: string;
  variant_value: string;
  extra_price: string | number;
  stock_qty: number;
}

interface Product {
  id: string;
  name: string;
  description?: string;
  price: string | number;
  stock_quantity: number;
  category_id?: string;
  category_name?: string;
  images: ProductImage[];
  variants: Variant[];
}

interface Category {
  id: string;
  name: string;
}

interface StoreProfile {
  id: string;
  name: string;
  subdomain: string;
  business_category?: string;
  settings?: {
    logo_url?: string;
    hero_images?: string[];
    hero_banner_url?: string;
    hero_heading?: string;
    hero_title?: string;
    hero_description?: string;
    hero_subtitle?: string;
    primary_color?: string;
  };
}

function StorefrontContent({ slug }: { slug: string }) {
  const { totalItems, addItem } = useCart();
  const router = useRouter();
  const [store, setStore] = useState<StoreProfile | null>(null);
  const [categories, setCategories] = useState<Category[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [selectedCategory, setSelectedCategory] = useState<string>("");
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);

  // Cart & QuickView states
  const [isCartOpen, setIsCartOpen] = useState(false);
  const [quickViewProduct, setQuickViewProduct] = useState<Product | null>(null);

  // â”€â”€ Voice Navigation State â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
  // Tracks which product card is currently highlighted by the AI salesman.
  // Uses product ID (not position) for stability across re-renders.
  const [highlightedProductId, setHighlightedProductId] = useState<string | null>(null);
  const [failedImageIds, setFailedImageIds] = useState<Record<string, boolean>>({});
  const allProductsRef = useRef<Product[]>([]);
  const [allProductsCount, setAllProductsCount] = useState<number>(0);
  // Deduplication ref: prevents the same action firing twice within 2 seconds
  const lastActionRef = useRef<{ key: string; ts: number } | null>(null);
  // Ref to the product grid container for scroll-to-product operations
  const productGridRef = useRef<HTMLDivElement | null>(null);
  const scrollAnimRef = useRef<number | null>(null);

  const findProductCardElement = useCallback((productId?: string, productName?: string): HTMLElement | null => {
    if (typeof document === "undefined") return null;
    if (productId) {
      const exact = document.querySelector(`[data-product-id="${productId}"]`) as HTMLElement | null;
      if (exact) return exact;
      const allCards = Array.from(document.querySelectorAll<HTMLElement>("[data-product-id]"));
      const ci = allCards.find((el) => (el.getAttribute("data-product-id") || "").toLowerCase() === productId.toLowerCase());
      if (ci) return ci;
    }
    if (productName) {
      const targetName = productName.trim().toLowerCase();
      const allCards = Array.from(document.querySelectorAll<HTMLElement>("[data-product-name]"));
      const byName = allCards.find((el) => (el.getAttribute("data-product-name") || "").trim().toLowerCase() === targetName);
      if (byName) return byName;
    }
    console.warn("[Scroll][ElementNotFound]", {
      productId: productId || null,
      productName: productName || null,
      gridCardsInDom: document.querySelectorAll("[data-product-id]").length,
      catalogCount: allProductsRef.current.length,
    });
    return null;
  }, []);

  const smoothScrollToElement = useCallback((el: Element | null, productName?: string, productId?: string) => {
    if (typeof window === "undefined") return;
    const targetEl = (el as HTMLElement | null) || findProductCardElement(productId, productName);
    if (!targetEl) {
      console.warn("[Scroll][AbortedNoElement]", { productId: productId || null, productName: productName || null });
      return;
    }
    const isNarrow = window.innerWidth <= 900;
    // One scroll at a time: always cancel any prior in-flight animation cleanly
    if (scrollAnimRef.current !== null) {
      window.cancelAnimationFrame(scrollAnimRef.current);
      scrollAnimRef.current = null;
    }

    const safeTop = 88;
    const rect = targetEl.getBoundingClientRect();

    // Measure live assistant panel / bottom-sheet bounds (pipeline or elevenlabs) so card NEVER sits covered underneath
    const panelEl = document.querySelector('[data-testid="assistant-panel"], [data-testid="elevenlabs-panel"]') as HTMLElement | null;
    const panelRect = panelEl ? panelEl.getBoundingClientRect() : null;
    const panelCoversHoriz = Boolean(
      panelRect &&
        (isNarrow ||
          (rect.right > panelRect.left - 8 && rect.left < panelRect.right + 8))
    );
    const dynamicSafeBottom = panelRect && panelCoversHoriz
      ? Math.max(isNarrow ? 235 : 220, Math.ceil(window.innerHeight - panelRect.top + 20))
      : (isNarrow ? 90 : 32);

    const startY = window.scrollY;
    const panelLog = panelRect
      ? { top: Math.round(panelRect.top), bottom: Math.round(panelRect.bottom), left: Math.round(panelRect.left), right: Math.round(panelRect.right) }
      : null;

    // No scroll if product card is already completely visible and clear of panel
    if (rect.top >= safeTop && rect.bottom <= window.innerHeight - dynamicSafeBottom) {
      console.log("[Scroll][Done]", {
        productId: productId || targetEl.getAttribute("data-product-id"),
        productName: productName || targetEl.getAttribute("data-product-name"),
        elementFound: true,
        scrollStart: Math.round(startY),
        scrollEnd: Math.round(window.scrollY),
        durationMs: 0,
        finalCardRect: { top: Math.round(rect.top), bottom: Math.round(rect.bottom), left: Math.round(rect.left), right: Math.round(rect.right) },
        panelRect: panelLog,
        fullyVisibleAbovePanel: true,
      });
      return;
    }

    const availableH = Math.max(160, window.innerHeight - safeTop - dynamicSafeBottom);
    const desiredTop = safeTop + Math.max(0, (availableH - rect.height) / 2);
    const rawTargetY = startY + rect.top - desiredTop;
    const maxScrollY = Math.max(0, document.documentElement.scrollHeight - window.innerHeight);
    const targetY = Math.max(0, Math.min(maxScrollY, rawTargetY));
    const delta = targetY - startY;

    // If even after scrolling to targetY the panel would cover this card, collapse panel cleanly to corner icon
    const projectedBottom = rect.bottom - delta;
    if (panelRect && panelCoversHoriz && projectedBottom > panelRect.top - 10) {
      try {
        window.dispatchEvent(new CustomEvent("salesman:collapse_for_card"));
      } catch {}
    }

    if (Math.abs(delta) < 6) return;

    // Synchronized duration 900..1200ms with cubic ease-in-out
    const durationMs = Math.min(1200, Math.max(900, 880 + ((productName || "").length * 14)));
    const startTime = performance.now();
    console.log("[Scroll][Start]", {
      productId: productId || targetEl.getAttribute("data-product-id"),
      productName: productName || targetEl.getAttribute("data-product-name"),
      elementFound: true,
      scrollStart: Math.round(startY),
      scrollTarget: Math.round(targetY),
      durationMs,
      panelRect: panelLog,
    });

    const step = (now: number) => {
      const elapsed = now - startTime;
      const t = Math.min(1, elapsed / durationMs);
      const eased = t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
      window.scrollTo(0, startY + delta * eased);
      if (t < 1) {
        scrollAnimRef.current = window.requestAnimationFrame(step);
      } else {
        scrollAnimRef.current = null;
        const finalRect = targetEl.getBoundingClientRect();
        const latestPanel = document.querySelector('[data-testid="assistant-panel"], [data-testid="elevenlabs-panel"]') as HTMLElement | null;
        const lpRect = latestPanel ? latestPanel.getBoundingClientRect() : null;
        const lpCovers = Boolean(lpRect && (isNarrow || (finalRect.right > lpRect.left - 8 && finalRect.left < lpRect.right + 8)));
        console.log("[Scroll][Done]", {
          productId: productId || targetEl.getAttribute("data-product-id"),
          productName: productName || targetEl.getAttribute("data-product-name"),
          elementFound: true,
          scrollStart: Math.round(startY),
          scrollEnd: Math.round(window.scrollY),
          durationMs,
          finalCardRect: { top: Math.round(finalRect.top), bottom: Math.round(finalRect.bottom), left: Math.round(finalRect.left), right: Math.round(finalRect.right) },
          panelRect: lpRect ? { top: Math.round(lpRect.top), bottom: Math.round(lpRect.bottom), left: Math.round(lpRect.left), right: Math.round(lpRect.right) } : null,
          fullyVisibleAbovePanel: !lpRect || !lpCovers || finalRect.bottom <= lpRect.top - 10,
        });
      }
    };
    scrollAnimRef.current = window.requestAnimationFrame(step);
  }, [findProductCardElement]);

  useEffect(() => {
    loadStorefront();
  }, [slug]);

  // â”€â”€ Voice Navigation Action Bridge â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
  // Listens for structured actions dispatched by useVoiceSalesman.ts after
  // the backend returns a tool_call in SalesmanChatResponse.
  //
  // Security contract:
  //   - store_id is NEVER read from the action payload.
  //   - product IDs from the backend payload are used directly â€” they were
  //     already validated against store_id on the server before being sent.
  //   - No arbitrary JS, DOM selectors, or external URLs are accepted.
  //   - All cart mutations go through CartContext.addItem (existing logic).
  //   - All navigation uses Next.js router (existing routing).
  //   - Idempotency: same action+target within 2s is silently ignored.
  useEffect(() => {
    const handleSalesmanAction = (event: Event) => {
      const action = (event as CustomEvent).detail;
      if (!action?.action) return;

      // â”€â”€ Idempotency guard â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
      const actionKey = `${action.action}:${action.product?.id ?? action.products?.length ?? action.cart_item?.product_id ?? action.order_id ?? ""}`;
      const now = Date.now();
      if (lastActionRef.current?.key === actionKey && now - lastActionRef.current.ts < 2000) {
        return; // Duplicate action within 2s â€” ignore
      }
      lastActionRef.current = { key: actionKey, ts: now };

      // â”€â”€ Action Dispatcher â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
      switch (action.action) {

        // Highlight target product while ALWAYS keeping the full storefront grid visible
        // (never empty the page around a single card).
        case "filter_products": {
          if (Array.isArray(action.products)) {
            if (allProductsRef.current.length > 0) {
              setProducts(allProductsRef.current);
              setSelectedCategory("");
            } else {
              setProducts(action.products as Product[]);
            }
            const targetProduct =
              (action.product as Product | undefined) ??
              (action.products[0] as Product | undefined);
            const targetId = targetProduct?.id ?? null;
            setHighlightedProductId(targetId);
            if (!action.deferScroll) {
              window.requestAnimationFrame(() => {
                const cardEl = findProductCardElement(targetId || undefined, targetProduct?.name);
                smoothScrollToElement(cardEl || productGridRef.current, targetProduct?.name, targetId || undefined);
              });
            }
          }
          break;
        }

        // Reset filters / highlights and show ALL store products ("saari cheezein dikhao")
        case "show_all_products": {
          setQuickViewProduct(null);
          setSelectedCategory("");
          setHighlightedProductId(null);
          if (allProductsRef.current.length > 0) {
            setProducts(allProductsRef.current);
          } else if (Array.isArray(action.products)) {
            setProducts(action.products as Product[]);
          }
          window.requestAnimationFrame(() => {
            smoothScrollToElement(productGridRef.current, "");
          });
          break;
        }

        // Open product detail modal ONLY when explicitly initiated by customer click
        // (kills unprompted AI quick-view modal opens like Silver Ring on welcome/browsing).
        case "open_product": {
          const p = action.product as Product | undefined;
          if (p?.id) {
            if (action.userInitiated === true) {
              setQuickViewProduct(p);
            }
            setHighlightedProductId(p.id);
            if (!action.deferScroll) {
              window.requestAnimationFrame(() => {
                const el = findProductCardElement(p.id, p.name);
                smoothScrollToElement(el || productGridRef.current, p.name, p.id);
              });
            }
          }
          break;
        }

        // Add validated cart item to CartContext without jumping or flashing drawers during shopping
        case "add_to_cart": {
          const item = action.cart_item;
          if (item?.product_id && item?.price != null) {
            addItem({
              product_id: item.product_id,
              product_name: item.product_name || "",
              image_url: item.image_url || null,
              base_price: item.base_price ?? item.price,
              price: item.price,
              quantity: item.quantity ?? 1,
              variant_id: item.variant_id,
              variant_info: item.variant_info,
              available_variants: item.available_variants,
            });
          }
          break;
        }

        // Navigate smoothly to checkout using existing Next.js router.
        case "go_to_checkout": {
          setIsCartOpen(false);
          if (typeof document !== "undefined") {
            document.body.style.transition = "opacity 180ms ease";
            document.body.style.opacity = "0.92";
          }
          window.setTimeout(() => {
            if (typeof document !== "undefined") {
              document.body.style.opacity = "1";
            }
            router.push(`/storefront/${slug}/checkout`);
          }, 160);
          break;
        }

        // Open the cart drawer.
        case "open_cart": {
          setIsCartOpen(true);
          break;
        }

        // Navigate to order-confirmed page after voice order placement.
        // order_id comes from voice_order_service.confirm_and_submit().
        case "order_placed": {
          if (action.order_id) {
            // Clear cart â€” order was placed
            // (CartContext.clearCart called by checkout page, but do it here too for voice flow)
            setIsCartOpen(false);
            router.push(`/storefront/${slug}/order-confirmed?orderId=${action.order_id}`);
          }
          break;
        }

        // Highlight a specific product card inside the full catalog grid
        // and keep all other products visible.
        case "highlight_product": {
          const targetId = action.product?.id ?? action.products?.[0]?.id;
          if (allProductsRef.current.length > 0) {
            setProducts(allProductsRef.current);
            setSelectedCategory("");
          }
          if (targetId) {
            setHighlightedProductId(targetId);
            if (!action.deferScroll) {
              window.requestAnimationFrame(() => {
                const el = findProductCardElement(targetId, action.product?.name ?? action.products?.[0]?.name);
                smoothScrollToElement(
                  el || productGridRef.current,
                  action.product?.name ?? action.products?.[0]?.name,
                  targetId,
                );
              });
            }
          }
          break;
        }

        // Smooth checkout transition (on "nahi, final hai" or order collection start)
        case "collect_order_info": {
          const item = action.cart_item;
          if (item?.product_id && item?.price != null) {
            addItem({
              product_id: item.product_id,
              product_name: item.product_name || "",
              image_url: item.image_url || null,
              base_price: item.base_price ?? item.price,
              price: item.price,
              quantity: item.quantity ?? 1,
              variant_id: item.variant_id,
              variant_info: item.variant_info,
              available_variants: item.available_variants,
            });
          }
          setIsCartOpen(false);
          if (typeof document !== "undefined") {
            document.body.style.transition = "opacity 180ms ease";
            document.body.style.opacity = "0.92";
          }
          window.setTimeout(() => {
            if (typeof document !== "undefined") {
              document.body.style.opacity = "1";
            }
            router.push(`/storefront/${slug}/checkout`);
          }, 160);
          break;
        }

        // other UI actions handled inside AssistantPanel overlays
        default:
          break;
      }
    };

    const handleCancelActions = () => {
      if (scrollAnimRef.current !== null) {
        window.cancelAnimationFrame(scrollAnimRef.current);
        scrollAnimRef.current = null;
      }
    };

    const handleSpeakScroll = (event: Event) => {
      const detail = (event as CustomEvent).detail as { productId?: string; productName?: string } | undefined;
      if (!detail?.productId && !detail?.productName) return;
      window.requestAnimationFrame(() => {
        const el = findProductCardElement(detail.productId, detail.productName);
        if (el) {
          setHighlightedProductId(el.getAttribute("data-product-id") || detail.productId || null);
        }
        smoothScrollToElement(el || productGridRef.current, detail.productName, detail.productId);
      });
    };

    window.addEventListener("salesman:action", handleSalesmanAction);
    window.addEventListener("salesman:speak_scroll", handleSpeakScroll);
    window.addEventListener("salesman:cancel_actions", handleCancelActions);
    return () => {
      window.removeEventListener("salesman:action", handleSalesmanAction);
      window.removeEventListener("salesman:speak_scroll", handleSpeakScroll);
      window.removeEventListener("salesman:cancel_actions", handleCancelActions);
      if (scrollAnimRef.current !== null) {
        window.cancelAnimationFrame(scrollAnimRef.current);
      }
    };
  }, [slug, addItem, router, smoothScrollToElement]);
  // Note: addItem and router are stable references â€” no infinite loop risk.

  const loadStorefront = async () => {
    try {
      setLoading(true);
      setNotFound(false);

      // 1. Fetch Store Profile
      const storeRes = await api.get(`/public/stores/${slug}`);
      setStore(storeRes.data);

      // 2. Fetch Categories & Products
      const [catsRes, prodsRes] = await Promise.all([
        api.get(`/public/stores/${slug}/categories`),
        api.get(`/public/stores/${slug}/products`),
      ]);

      setCategories(catsRes.data);
      setProducts(prodsRes.data);
      allProductsRef.current = prodsRes.data;
      setAllProductsCount(Array.isArray(prodsRes.data) ? prodsRes.data.length : 0);
    } catch (err: any) {
      if (err.response?.status === 404) {
        setNotFound(true);
      }
    } finally {
      setLoading(false);
    }
  };

  const handleFilterByCategory = async (catId: string) => {
    setSelectedCategory(catId);
    try {
      const params = catId ? { category_id: catId } : {};
      const res = await api.get(`/public/stores/${slug}/products`, { params });
      setProducts(res.data);
    } catch (err) {
      console.error("Failed to filter products:", err);
    }
  };

  const handleQuickAdd = (product: Product) => {
    const numericPrice = typeof product.price === "string" ? parseFloat(product.price) : product.price;
    const hasVariants = Boolean(product.variants && product.variants.length > 0);
    const defaultVariant = hasVariants && product.variants ? product.variants[0] : null;
    const extraPrice = defaultVariant ? (Number(defaultVariant.extra_price) || 0) : 0;

    addItem({
      product_id: product.id,
      product_name: product.name,
      image_url: product.images?.[0]?.image_url || null,
      base_price: numericPrice,
      price: numericPrice + extraPrice,
      quantity: 1,
      variant_id: defaultVariant?.id,
      variant_info: defaultVariant ? `${defaultVariant.variant_type}: ${defaultVariant.variant_value}` : undefined,
      available_variants: hasVariants && product.variants
        ? product.variants.map((v) => ({
            id: v.id,
            variant_type: String(v.variant_type),
            variant_value: v.variant_value,
            extra_price: Number(v.extra_price) || 0,
          }))
        : undefined,
    });
    setIsCartOpen(true);
  };

  const primaryColor = store?.settings?.primary_color || "#1a5c38";

  if (notFound || (!loading && !store)) {
    return (
      <div style={{ minHeight: "100vh", display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", background: "#f8faf9", padding: "2rem", textAlign: "center" }}>
        <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="#9ca3af" strokeWidth="1.5" style={{ marginBottom: "1rem" }}>
          <path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" />
          <polyline points="9 22 9 12 15 12 15 22" />
        </svg>
        <h1 style={{ fontSize: "1.75rem", fontWeight: 800, color: "#111827", marginBottom: "0.5rem" }}>
          Storefront Not Found or Under Setup
        </h1>
        <p style={{ fontSize: "0.95rem", color: "#6b7280", maxWidth: "450px", marginBottom: "1.5rem" }}>
          The store you are looking for may currently be in draft mode or the address is incorrect.
        </p>
        <Link href="/" className="btn btn-primary" style={{ textDecoration: "none" }}>
          Return to Merchant Bazaar
        </Link>
      </div>
    );
  }

  if (loading || !store) {
    return (
      <>
        <Preloader label="Loading Storefront..." size={44} fullScreen={true} />
        <AISalesmanExperience subdomain={slug} storeName={slug} primaryColor={primaryColor} />
      </>
    );
  }

  return (
    <div style={{ minHeight: "100vh", backgroundColor: "#f8faf9", fontFamily: "var(--font-geist-sans), sans-serif" }}>
      {/* â”€â”€ Store Navigation Bar â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€ */}
      <header style={{
        backgroundColor: "#ffffff",
        borderBottom: "1px solid #e5e7eb",
        position: "sticky",
        top: 0,
        zIndex: 100,
        boxShadow: "0 1px 3px rgba(0,0,0,0.04)"
      }}>
        <div style={{
          maxWidth: "1200px",
          margin: "0 auto",
          padding: "0.85rem 1.5rem",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between"
        }}>
          {/* Logo & Store Name */}
          <div style={{ display: "flex", alignItems: "center", gap: "0.85rem" }}>
            {store.settings?.logo_url ? (
              <img
                src={store.settings.logo_url}
                alt={store.name}
                style={{ height: "38px", width: "38px", objectFit: "contain", borderRadius: "8px" }}
                onError={(e) => { (e.target as HTMLElement).style.display = "none"; }}
              />
            ) : (
              <div style={{
                width: "36px",
                height: "36px",
                borderRadius: "8px",
                backgroundColor: primaryColor,
                color: "#ffffff",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                fontWeight: 800,
                fontSize: "1.1rem"
              }}>
                {store.name.charAt(0).toUpperCase()}
              </div>
            )}
            <span style={{ fontSize: "1.25rem", fontWeight: 800, color: "#111827" }}>
              {store.name}
            </span>
          </div>

          {/* Cart Trigger */}
          <button
            onClick={() => setIsCartOpen(true)}
            style={{
              display: "flex",
              alignItems: "center",
              gap: "0.6rem",
              backgroundColor: primaryColor,
              color: "#ffffff",
              border: "none",
              padding: "0.55rem 1.15rem",
              borderRadius: "8px",
              cursor: "pointer",
              fontWeight: 700,
              fontSize: "0.9rem",
              boxShadow: "0 2px 4px rgba(0,0,0,0.08)"
            }}
          >
            <span>Cart</span>
            <span style={{
              backgroundColor: "rgba(255,255,255,0.25)",
              color: "#ffffff",
              fontSize: "0.75rem",
              fontWeight: 800,
              padding: "0.15rem 0.45rem",
              borderRadius: "9999px"
            }}>
              {totalItems}
            </span>
          </button>
        </div>
      </header>

      {/* â”€â”€ Hero Banner â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€ */}
      {(() => {
        const banner = store.settings?.hero_banner_url || (store.settings?.hero_images && store.settings.hero_images[0]);
        const title = store.settings?.hero_title || store.settings?.hero_heading || `Welcome to ${store.name}`;
        const subtitle = store.settings?.hero_subtitle || store.settings?.hero_description || "Browse our catalog of high-quality products.";

        return (
          <section style={{
            background: banner
              ? `url(${banner}) center/cover no-repeat`
              : `linear-gradient(135deg, ${primaryColor} 0%, #111827 100%)`,
            position: "relative",
            minHeight: "340px",
            display: "flex",
            alignItems: "center",
            padding: "5rem 1.5rem",
            color: "#ffffff"
          }}>
            {banner && (
              <div style={{ position: "absolute", inset: 0, backgroundColor: "rgba(0,0,0,0.55)" }} />
            )}
            <div style={{ maxWidth: "1200px", margin: "0 auto", position: "relative", zIndex: 1, width: "100%" }}>
              <h1 style={{ fontSize: "2.35rem", fontWeight: 800, margin: "0 0 0.5rem 0" }}>
                {title}
              </h1>
              <p style={{ fontSize: "1.1rem", opacity: 0.9, maxWidth: "620px", margin: 0, lineHeight: 1.5 }}>
                {subtitle}
              </p>
            </div>
          </section>
        );
      })()}

      {/* Main Catalog Section — generous bottom clearance keeps even bottom-row cards above panels */}
      <main style={{ maxWidth: "1200px", margin: "2rem auto", padding: "0 1.5rem 380px 1.5rem" }}>
        {/* Category Filter Pills & Show All Reset */}
        {(categories.length > 0 || products.length < allProductsCount || highlightedProductId) && (
          <div style={{ display: "flex", gap: "0.5rem", overflowX: "auto", paddingBottom: "1rem", marginBottom: "1.5rem" }}>
            <button
              onClick={() => {
                setHighlightedProductId(null);
                handleFilterByCategory("");
              }}
              style={{
                padding: "0.45rem 1rem",
                borderRadius: "9999px",
                border: selectedCategory === "" ? `2px solid ${primaryColor}` : "1px solid #d1d5db",
                backgroundColor: selectedCategory === "" ? primaryColor : "#ffffff",
                color: selectedCategory === "" ? "#ffffff" : "#374151",
                fontWeight: 600,
                fontSize: "0.85rem",
                cursor: "pointer",
                whiteSpace: "nowrap"
              }}
            >
              All Products ({allProductsCount || products.length})
            </button>
            {categories.map((c) => (
              <button
                key={c.id}
                onClick={() => handleFilterByCategory(c.id)}
                style={{
                  padding: "0.45rem 1rem",
                  borderRadius: "9999px",
                  border: selectedCategory === c.id ? `2px solid ${primaryColor}` : "1px solid #d1d5db",
                  backgroundColor: selectedCategory === c.id ? primaryColor : "#ffffff",
                  color: selectedCategory === c.id ? "#ffffff" : "#374151",
                  fontWeight: 600,
                  fontSize: "0.85rem",
                  cursor: "pointer",
                  whiteSpace: "nowrap"
                }}
              >
                {c.name}
              </button>
            ))}
          </div>
        )}

        {/* Product Grid */}
        {products.length === 0 ? (
          <div style={{ textAlign: "center", padding: "5rem 2rem", background: "#ffffff", borderRadius: "14px", border: "1px solid #e5e7eb" }}>
            <svg width="40" height="40" viewBox="0 0 24 24" fill="none" stroke="#9ca3af" strokeWidth="1.5" style={{ margin: "0 auto 0.75rem auto" }}>
              <path d="M20.59 13.41l-7.17 7.17a2 2 0 0 1-2.83 0L2 12V2h10l8.59 8.59a2 2 0 0 1 0 2.82z" />
              <line x1="7" y1="7" x2="7.01" y2="7" />
            </svg>
            <h3 style={{ fontSize: "1.2rem", fontWeight: 700, color: "#111827", marginBottom: "0.25rem" }}>
              No products available
            </h3>
            <p style={{ fontSize: "0.875rem", color: "#6b7280" }}>
              {selectedCategory ? "No products found in this category." : "This store hasn't added products yet."}
            </p>
          </div>
        ) : (
          <div
            ref={productGridRef}
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fill, minmax(260px, 1fr))",
              gap: "1.75rem"
            }}
          >
            {products.map((prod) => {
              const numericPrice = typeof prod.price === "string" ? parseFloat(prod.price) : prod.price;
              const hasVariants = prod.variants && prod.variants.length > 0;
              const isHighlighted = highlightedProductId === prod.id;

              return (
                <div
                  key={prod.id}
                  data-product-id={prod.id}
                  data-product-name={prod.name}
                  data-product-category={prod.category_name || ""}
                  data-product-stock={String(prod.stock_quantity ?? 0)}
                  data-product-price={String(Number.isFinite(numericPrice) ? numericPrice : "")}
                  data-product-image={prod.images?.[0]?.image_url || ""}
                  data-highlighted={isHighlighted ? "true" : "false"}
                  style={{
                    backgroundColor: "#ffffff",
                    borderRadius: "14px",
                    border: isHighlighted ? "2px solid rgba(26,92,56,0.65)" : "1px solid #e5e7eb",
                    overflow: "hidden",
                    display: "flex",
                    flexDirection: "column",
                    boxShadow: isHighlighted
                      ? "0 0 0 4px rgba(26,92,56,0.12), 0 6px 20px rgba(26,92,56,0.10)"
                      : "0 1px 3px rgba(0,0,0,0.05)",
                    transition: "box-shadow 0.45s ease, border-color 0.45s ease",
                    position: "relative",
                    scrollMarginBottom: "260px",
                  }}
                >
                  {/* Thumbnail */}
                  <div
                    onClick={() => setQuickViewProduct(prod)}
                    style={{
                      height: "220px",
                      backgroundColor: "#f9fafb",
                      cursor: "pointer",
                      position: "relative",
                      overflow: "hidden",
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "center"
                    }}
                  >
                    {prod.images?.[0]?.image_url && !failedImageIds[prod.id] ? (
                      <img
                        src={prod.images[0].image_url}
                        alt={prod.name}
                        onError={() =>
                          setFailedImageIds((prev) => ({ ...prev, [prod.id]: true }))
                        }
                        style={{ width: "100%", height: "100%", objectFit: "cover" }}
                      />
                    ) : (
                      <div
                        aria-label={`${prod.name} initial placeholder`}
                        style={{
                          width: "72px",
                          height: "72px",
                          borderRadius: "9999px",
                          backgroundColor: `${primaryColor}18`,
                          color: primaryColor,
                          display: "flex",
                          alignItems: "center",
                          justifyContent: "center",
                          fontSize: "1.75rem",
                          fontWeight: 800,
                        }}
                      >
                        {(prod.name || "P").trim().charAt(0).toUpperCase()}
                      </div>
                    )}

                    {prod.category_name && (
                      <span style={{
                        position: "absolute",
                        top: "10px",
                        left: "10px",
                        backgroundColor: "rgba(255,255,255,0.9)",
                        color: "#374151",
                        fontSize: "0.725rem",
                        fontWeight: 700,
                        padding: "0.2rem 0.55rem",
                        borderRadius: "6px"
                      }}>
                        {prod.category_name}
                      </span>
                    )}
                  </div>

                  {/* Body */}
                  <div style={{ padding: "1.25rem", flex: 1, display: "flex", flexDirection: "column" }}>
                    {/* AI Recommended badge — only shown when this product is highlighted */}
                    {isHighlighted && (
                      <div style={{
                        display: "inline-flex",
                        alignItems: "center",
                        gap: "4px",
                        backgroundColor: "#f0fdf4",
                        border: "1px solid #bbf7d0",
                        borderRadius: "6px",
                        padding: "2px 8px",
                        fontSize: "0.68rem",
                        fontWeight: 700,
                        color: "#15803d",
                        marginBottom: "0.5rem",
                        width: "fit-content",
                      }}>
                        {"\u2726 AI Recommended"}
                      </div>
                    )}
                    <h3
                      onClick={() => setQuickViewProduct(prod)}
                      style={{
                        fontSize: "1rem",
                        fontWeight: 700,
                        color: "#111827",
                        margin: "0 0 0.5rem 0",
                        cursor: "pointer",
                        overflow: "hidden",
                        textOverflow: "ellipsis",
                        whiteSpace: "nowrap"
                      }}
                    >
                      {prod.name}
                    </h3>

                    {prod.description && (
                      <p style={{
                        fontSize: "0.825rem",
                        color: "#6b7280",
                        margin: "0 0 1rem 0",
                        lineHeight: 1.4,
                        display: "-webkit-box",
                        WebkitLineClamp: 2,
                        WebkitBoxOrient: "vertical",
                        overflow: "hidden"
                      }}>
                        {prod.description}
                      </p>
                    )}

                    <div style={{ marginTop: "auto", display: "flex", alignItems: "center", justifyContent: "space-between" }}>
                      <span style={{ fontSize: "1.15rem", fontWeight: 800, color: "#111827" }}>
                        PKR {numericPrice.toLocaleString()}
                      </span>

                      {(() => {
                        const isOutOfStock = Number(prod.stock_quantity ?? 0) <= 0;
                        return (
                          <button
                            disabled={isOutOfStock}
                            onClick={() => {
                              if (!isOutOfStock) handleQuickAdd(prod);
                            }}
                            style={{
                              backgroundColor: isOutOfStock ? "#e5e7eb" : primaryColor,
                              color: isOutOfStock ? "#6b7280" : "#ffffff",
                              border: "none",
                              padding: "0.45rem 0.9rem",
                              borderRadius: "8px",
                              fontWeight: 700,
                              fontSize: "0.825rem",
                              cursor: isOutOfStock ? "not-allowed" : "pointer",
                              boxShadow: isOutOfStock ? "none" : "0 1px 2px rgba(0,0,0,0.1)"
                            }}
                          >
                            {isOutOfStock ? "Out of Stock" : "+ Add to Cart"}
                          </button>
                        );
                      })()}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </main>

      {/* â”€â”€ Footer â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€ */}
      <footer style={{
        marginTop: "4rem",
        borderTop: "1px solid #e5e7eb",
        backgroundColor: "#ffffff",
        padding: "2rem 1.5rem",
        textAlign: "center"
      }}>
        <div style={{ fontSize: "0.85rem", color: "#6b7280" }}>
          &copy; {new Date().getFullYear()} {store.name} &bull; Powered by{" "}
          <span style={{ color: "#1a5c38", fontWeight: 700 }}>
            Merchant Bazaar
          </span>
        </div>
      </footer>

      {/* Cart Drawer & QuickView Modal */}
      <CartDrawer
        isOpen={isCartOpen}
        onClose={() => setIsCartOpen(false)}
        storeSlug={slug}
        primaryColor={primaryColor}
      />

      <ProductQuickView
        product={quickViewProduct}
        onClose={() => setQuickViewProduct(null)}
        primaryColor={primaryColor}
        onAddToCartSuccess={() => setIsCartOpen(true)}
      />

      <AISalesmanExperience subdomain={slug} storeName={store.name} primaryColor={primaryColor} />
    </div>
  );
}

function StorefrontWrapper() {
  const params = useParams();
  const slug = (params?.slug as string) || "";

  return (
    <CartProvider storeSlug={slug}>
      <StorefrontContent slug={slug} />
    </CartProvider>
  );
}

export default function StorefrontPage() {
  return (
    <React.Suspense fallback={
      <div style={{ minHeight: "100vh", display: "flex", alignItems: "center", justifyContent: "center", background: "#f8faf9" }}>
        <div style={{ color: "#1a5c38", fontWeight: 600 }}>Loading storefront...</div>
      </div>
    }>
      <StorefrontWrapper />
    </React.Suspense>
  );
}
