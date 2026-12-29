import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.dirname(fileURLToPath(import.meta.url));
const read = (rel) => fs.readFileSync(path.join(ROOT, rel), "utf8");

let passed = 0;
function check(name, fn) {
  fn();
  passed += 1;
  console.log(`PASS: ${name}`);
}

const exp = read("src/components/salesman/AISalesmanExperience.tsx");
const panel = read("src/components/salesman/AssistantPanel.tsx");
const cart = read("src/components/storefront/CartDrawer.tsx");
const quick = read("src/components/storefront/ProductQuickView.tsx");
const checkout = read("src/app/storefront/[slug]/checkout/page.tsx");
const core = read("src/components/salesman/salesmanCore.ts");
const welcome = read("src/components/salesman/WelcomeOverlay.tsx");
const elExp = read("src/components/salesman/ElevenLabsRealtimeExperience.tsx");

check("M7.1 Welcome holds cleanly with Manual Shopping visible even during config loading", () => {
  assert.ok(!exp.includes("welcome-loading-gate"));
  assert.ok(!exp.includes("returning_customer:"));
  assert.ok(exp.includes("sessionStorage.getItem(welcomeKey(subdomain))"));
  assert.ok(exp.includes("onManualShopping={() =>"));
  assert.ok(welcome.includes('zIndex: 10050'));
});

check("M7.2 Voice/Text switch sits strictly inside AssistantPanel (not beside collapsed icon)", () => {
  assert.ok(!panel.includes("{renderModeSwitch(false)}"));
  assert.ok(panel.includes("{renderModeSwitch(true)}"));
  assert.ok(exp.includes("mb_interaction_mode_"));
  assert.ok(panel.includes("mb_panel_open_"));
});

check("M7.3 Salesman icon/panel zIndex (10020) always sits above CartDrawer (9991) and QuickView (9993)", () => {
  assert.ok(cart.includes("zIndex: 9990") && cart.includes("zIndex: 9991"));
  assert.ok(quick.includes("zIndex: 9992") && quick.includes("zIndex: 9993"));
  assert.ok(panel.includes("zIndex: 10020"));
  assert.ok(elExp.includes("zIndex: 10020"));
  assert.ok(exp.includes("zIndex: 10020"));
});

check("M7.4 Checkout mounts AISalesmanExperience + live field pre-fill + ElevenLabs collect_order_info parity", () => {
  assert.ok(checkout.includes("AISalesmanExperience") && !checkout.includes("SalesmanWidget"));
  assert.ok(checkout.includes("mb_order_draft_") && checkout.includes('data-testid="checkout-review-summary"'));
  assert.ok(core.includes("collect_order_info") && core.includes("customer_phone_raw"));
});

console.log(`\nALL ${passed}/${passed} Module 7 checks passed.`);
