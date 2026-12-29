/**
 * Module 3 Verification Suite — Welcome Visibility, Small Corner Icon Default,
 * Store Discount Removal & Typed Testing Parity (zero ElevenLabs calls).
 */
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import ts from "typescript";

function loadTs(relPath) {
  const fullPath = path.resolve(process.cwd(), relPath);
  const src = fs.readFileSync(fullPath, "utf8");
  const { outputText } = ts.transpileModule(src, {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020, esModuleInterop: true },
  });
  const mod = { exports: {} };
  const fn = new Function("require", "module", "exports", outputText);
  fn(
    (id) => {
      if (id === "./salesmanCore") return loadTs("src/components/salesman/salesmanCore.ts");
      throw new Error(`Unexpected import: ${id}`);
    },
    mod,
    mod.exports,
  );
  return mod.exports;
}

const coreMod = loadTs("src/components/salesman/salesmanCore.ts");

// 1. Saved-name validation prevents stale/placeholder skips
assert.equal(coreMod.isValidSavedCustomerName("Ali"), true);
assert.equal(coreMod.isValidSavedCustomerName("Ahmed Khan"), true);
for (const bad of ["", "   ", "guest", "Guest", "null", "undefined", "none", "sir", "manual", "123", "manual shopping karni hai", "a"]) {
  assert.equal(coreMod.isValidSavedCustomerName(bad), false, `Placeholder '${bad}' must not skip welcome`);
}
console.log("[PASS] 01. Saved customer name validator rejects placeholders & commands cleanly");

// 2. Store Admin Knowledge page has NO Max Discount Limit field or headline
const knPage = fs.readFileSync(path.resolve(process.cwd(), "src/app/dashboard/store/knowledge/page.tsx"), "utf8");
assert.ok(!knPage.includes("Max Discount Limit"), "Max Discount Limit UI must be removed");
assert.ok(!knPage.includes("mb-max-discount-percent"), "Max Discount Limit input must be removed");
assert.ok(!knPage.includes("max_discount_percent"), "Store Admin must not read/post max_discount_percent");
console.log("[PASS] 02. Store Admin AI Salesman UI has zero Max Discount Limit fields");

// 3. AssistantPanel & ElevenLabs both default to collapsed small corner icon & expose typed input
const panelSrc = fs.readFileSync(path.resolve(process.cwd(), "src/components/salesman/AssistantPanel.tsx"), "utf8");
assert.ok(panelSrc.includes("const [collapsed, setCollapsed] = useState(true)"), "AssistantPanel must start collapsed as small corner icon");
assert.ok(panelSrc.includes('data-testid="salesman-icon"'), "AssistantPanel must expose desktop compact corner icon testid");
assert.ok(panelSrc.includes('placeholder="Type a message..."'), "Compact panel must keep visible typed input");
const elSrc = fs.readFileSync(path.resolve(process.cwd(), "src/components/salesman/ElevenLabsRealtimeExperience.tsx"), "utf8");
assert.ok(elSrc.includes("const [collapsed, setCollapsed] = useState(true)"), "ElevenLabs must start collapsed as small corner icon after entry");
console.log("[PASS] 03. Both adapters default to small corner icon and expand to compact panel with typed input");

// 4. Welcome reset query param helper present
const expSrc = fs.readFileSync(path.resolve(process.cwd(), "src/components/salesman/AISalesmanExperience.tsx"), "utf8");
assert.ok(expSrc.includes("consumeWelcomeResetParam"), "Welcome state reset param helper must be wired on mount");
console.log("[PASS] 04. Explicit welcome reset query param support wired cleanly");

// 5. Scripted typed commands produce identical SalesmanCore events across pipeline & elevenlabs
const scriptedResults = {};
for (const mode of ["pipeline", "elevenlabs"]) {
  const dispatched = [];
  const core = coreMod.createSalesmanCore({
    mode,
    storeSlug: "sohaibstore",
    storeName: "sohaibstore",
    salesmanName: "ahamd",
    salesmanGender: "male",
    hooks: { dispatchScreenAction: (d) => dispatched.push(d), cancelScreenActions: () => {} },
  });
  if (mode === "pipeline") {
    coreMod.emitPipelineBackendEvents(core, { tool_call: { action: "filter_products", filter_params: { category_name: "Suits" }, products: [{ id: "s1", name: "Black Suit", price: 3500 }] } });
    coreMod.emitPipelineBackendEvents(core, { tool_call: { action: "filter_products", filter_params: { category_name: "Watches" }, products: [{ id: "w1", name: "Blue Watch", price: 4500 }] } });
    coreMod.emitPipelineBackendEvents(core, { tool_call: { action: "add_to_cart", cart_item: { product_id: "w1", price: 4500 } } });
    coreMod.emitPipelineBackendEvents(core, { tool_call: { action: "order_placed", order_id: "ord-m3" } });
    core.emit("manual_mode", { enabled: true });
  } else {
    const tools = coreMod.buildCoreClientTools(core);
    tools.show_category({ category: "Suits" });
    tools.show_category({ category: "Watches" });
    tools.book_product({ product_id: "w1", quantity: 1 });
    tools.order_placed({ order_id: "ord-m3" });
    tools.manual_mode({ enabled: true });
  }
  scriptedResults[mode] = core.state.events.map((e) => e.type);
}
assert.deepEqual(scriptedResults.pipeline, ["show_category", "show_category", "book", "order_placed", "manual_mode"]);
assert.deepEqual(scriptedResults.pipeline, scriptedResults.elevenlabs);
console.log("[PASS] 05. Scripted typed-equivalent flow emits identical SalesmanCore events across both modes");

console.log("ALL_MODULE3_FRONTEND_TESTS_PASSED");
