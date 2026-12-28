/**
 * Module 1 Frontend Verification — Shared SalesmanCore Dual-Adapter Parity
 * Runs 100% offline with mocked DOM/browser events (zero ElevenLabs credits).
 */
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import ts from "typescript";

function loadTsModule(relPath) {
  const fullPath = path.resolve(process.cwd(), relPath);
  const src = fs.readFileSync(fullPath, "utf8");
  const { outputText } = ts.transpileModule(src, {
    compilerOptions: {
      module: ts.ModuleKind.CommonJS,
      target: ts.ScriptTarget.ES2020,
      esModuleInterop: true,
    },
  });
  const mod = { exports: {} };
  const fn = new Function("require", "module", "exports", outputText);
  fn(
    (id) => {
      if (id === "./salesmanCore") return loadTsModule("src/components/salesman/salesmanCore.ts");
      throw new Error(`Unexpected import: ${id}`);
    },
    mod,
    mod.exports,
  );
  return mod.exports;
}

const coreMod = loadTsModule("src/components/salesman/salesmanCore.ts");
const shimMod = loadTsModule("src/components/salesman/elevenlabsClientTools.ts");

// 1. Canonical 11 core event types
assert.deepEqual(coreMod.CORE_EVENT_TYPES, [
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
]);
console.log("[PASS] 01. Frontend CORE_EVENT_TYPES contains all 11 canonical events");

// 2. Single gender -> persona & voice resolution (no Asad/Ahmad mismatch)
const maleDefault = coreMod.resolveFrontendPersona("male", null);
assert.equal(maleDefault.name, "Asad");
assert.equal(maleDefault.urduVoice, "ur-PK-AsadNeural");
assert.equal(maleDefault.englishVoice, "en-US-AndrewNeural");

const maleAhmad = coreMod.resolveFrontendPersona("male", "ahamd");
assert.equal(maleAhmad.name, "Ahamd");
assert.equal(maleAhmad.urduVoice, "ur-PK-AsadNeural");

const femaleAyesha = coreMod.resolveFrontendPersona("female", "ayesha");
assert.equal(femaleAyesha.name, "Ayesha");
assert.equal(femaleAyesha.urduVoice, "ur-PK-UzmaNeural");
assert.equal(femaleAyesha.englishVoice, "en-US-AvaNeural");
assert.ok(femaleAyesha.personaPromptNote.includes("female"));
console.log("[PASS] 02. Frontend gender persona & voice resolver matches backend table");

// 3. Scripted turn parity across BOTH adapters (pipeline vs elevenlabs)
const elActions = [];
const pipeActions = [];

const elCore = coreMod.createSalesmanCore({
  mode: "elevenlabs",
  storeSlug: "sohaibstore",
  storeName: "sohaibstore",
  salesmanName: "ahamd",
  salesmanGender: "male",
  hooks: { dispatchScreenAction: (d) => elActions.push(d) },
});
const pipeCore = coreMod.createSalesmanCore({
  mode: "pipeline",
  storeSlug: "sohaibstore",
  storeName: "sohaibstore",
  salesmanName: "ahamd",
  salesmanGender: "male",
  hooks: { dispatchScreenAction: (d) => pipeActions.push(d) },
});

const elTools = coreMod.buildCoreClientTools(elCore);

// Turn 1: Greeting + Name capture
elCore.emit("greeting", { salesman_name: "Ahamd" });
elTools.capture_customer_name({ customer_name: "Ali" });

pipeCore.emit("greeting", { salesman_name: "Ahamd" });
coreMod.emitPipelineBackendEvents(pipeCore, { customer_name: "Ali", tool_call: null });

// Turn 2: Category show (Watches)
elTools.show_category({ category: "watches" });
coreMod.emitPipelineBackendEvents(pipeCore, {
  tool_call: { action: "filter_products", filter_params: { category_name: "Watches" }, products: [{ id: "w1", name: "Blue Watch" }] },
});

// Turn 3: Specific product + Book + Order review + Checkout + Order placed
elTools.show_product({ product_id: "w1" });
elTools.book_product({ product_id: "w1", quantity: 1 });
elTools.order_review({ order_summary: { total_amount: 4500 } });
elTools.open_checkout();
elTools.order_placed({ order_id: "ord-99" });

coreMod.emitPipelineBackendEvents(pipeCore, { tool_call: { action: "highlight_product", product: { id: "w1" } } });
coreMod.emitPipelineBackendEvents(pipeCore, { tool_call: { action: "add_to_cart", cart_item: { product_id: "w1", price: 4500 } } });
coreMod.emitPipelineBackendEvents(pipeCore, { tool_call: { action: "confirm_order", order_summary: { total_amount: 4500 } } });
coreMod.emitPipelineBackendEvents(pipeCore, { tool_call: { action: "go_to_checkout" } });
coreMod.emitPipelineBackendEvents(pipeCore, { tool_call: { action: "order_placed", order_id: "ord-99" } });

// Turn 4: Pause -> blocked action -> Resume -> Manual Mode
elTools.pause_salesman();
const blockedPause = JSON.parse(elTools.show_product({ product_id: "w1" }));
assert.equal(blockedPause.ok, false);
assert.equal(blockedPause.reason, "paused");
elTools.resume_salesman();
elTools.manual_mode({ enabled: true });
const blockedManual = JSON.parse(elTools.show_product({ product_id: "w1" }));
assert.equal(blockedManual.ok, false);
assert.equal(blockedManual.reason, "manual_mode");

pipeCore.emit("pause", {});
pipeCore.emit("resume", {});
pipeCore.emit("manual_mode", { enabled: true });

assert.deepEqual(
  elCore.state.events.map((e) => e.type),
  pipeCore.state.events.map((e) => e.type),
);
assert.equal(elCore.state.customerName, "Ali");
assert.equal(pipeCore.state.customerName, "Ali");
assert.equal(elCore.state.lastOrderId, "ord-99");
assert.equal(pipeCore.state.lastOrderId, "ord-99");
console.log("[PASS] 03. Scripted multi-turn sequence emits identical 11-event trace across ElevenLabs & Pipeline adapters");

// 4. Verify shim compatibility & Store Admin UI has zero voice_mode switch
assert.equal(typeof shimMod.buildElevenLabsClientTools, "function");
const knowledgePage = fs.readFileSync(path.resolve(process.cwd(), "src/app/dashboard/store/knowledge/page.tsx"), "utf8");
assert.ok(!knowledgePage.includes("mb-voice-mode"), "Store Admin must NOT have voice_mode selector");
assert.ok(!knowledgePage.includes("Voice Engine Mode"), "Store Admin must NOT render Voice Engine Mode switch");
const adminPage = fs.readFileSync(path.resolve(process.cwd(), "src/app/(main)/admin/dashboard/page.tsx"), "utf8");
assert.ok(adminPage.includes("admin-voice-mode-"), "Super Admin dashboard must render per-store voice_mode switcher");
console.log("[PASS] 04. Store Admin has no voice_mode switch; Super Admin has per-store voice_mode switch");

console.log("ALL_MODULE1_FRONTEND_TESTS_PASSED");
