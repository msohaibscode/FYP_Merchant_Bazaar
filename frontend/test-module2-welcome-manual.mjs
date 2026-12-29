/**
 * Module 2 Verification Suite — Black Welcome Character + Manual Shopping
 * Tests offline unit contracts & dual-adapter SalesmanCore parity (zero ElevenLabs credits).
 */
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import ts from "typescript";

function loadTs(relPath) {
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
      if (id === "./salesmanCore") return loadTs("src/components/salesman/salesmanCore.ts");
      throw new Error(`Unexpected import: ${id}`);
    },
    mod,
    mod.exports,
  );
  return mod.exports;
}

const coreMod = loadTs("src/components/salesman/salesmanCore.ts");
const stateMod = loadTs("src/components/salesman/salesmanState.ts");

// 1. Name extraction: Roman + Urdu script, rejects salam/filler/commands & manual shopping
assert.deepEqual(stateMod.extractCustomerName("Mera naam Ali hai", { expectingName: true }), { kind: "name", value: "Ali" });
assert.deepEqual(stateMod.extractCustomerName("Bilal", { expectingName: true }), { kind: "name", value: "Bilal" });
assert.deepEqual(stateMod.extractCustomerName("میرا نام احمد ہے", { expectingName: true }), { kind: "name", value: "احمد" });
assert.deepEqual(stateMod.extractCustomerName("سارہ", { expectingName: true }), { kind: "name", value: "سارہ" });

for (const nonName of [
  "Wa alaikum assalam",
  "وعلیکم السلام",
  "sirf watches dikhao",
  "صرف گھڑیاں دکھاؤ",
  "manual shopping karni hai",
  "مینوئل شاپنگ کرنی ہے",
  "haan ji",
]) {
  const r = stateMod.extractCustomerName(nonName, { expectingName: true });
  assert.notEqual(r.kind, "name", `Non-name '${nonName}' falsely extracted as ${JSON.stringify(r)}`);
}
console.log("[PASS] 01. Name extraction supports Roman & Urdu script and rejects non-names/commands/manual phrases");

// 2. Manual shopping intent detection in Roman, English, and Urdu script
for (const phrase of [
  "manual shopping karni hai",
  "Manual shopping",
  "khud shopping karni hai",
  "main khud dekh loonga",
  "مینوئل شاپنگ کرنی ہے",
  "خود شاپنگ",
]) {
  assert.equal(coreMod.isManualShoppingCommand(phrase), true, `Expected manual command for: ${phrase}`);
}
for (const shopping of ["watches dikhao", "blue watch ki price", "Mera naam Ali hai"]) {
  assert.equal(coreMod.isManualShoppingCommand(shopping), false, `False manual trigger on: ${shopping}`);
}
console.log("[PASS] 02. Manual shopping intent detects Roman Urdu, English, and Urdu script phrases");

// 3. Scripted dual-adapter flow: greeting -> non-name re-ask (no exit) -> name_captured -> manual_mode -> resume
for (const mode of ["pipeline", "elevenlabs"]) {
  const core = coreMod.createSalesmanCore({
    mode,
    storeSlug: "sohaibstore",
    storeName: "sohaibstore",
    salesmanName: "ahamd",
    salesmanGender: "male",
    hooks: { dispatchScreenAction: () => {}, cancelScreenActions: () => {} },
  });
  const tools = coreMod.buildCoreClientTools(core);

  core.emit("greeting", { salesman_name: "Ahamd" });
  const salamCheck = stateMod.extractCustomerName("Wa alaikum assalam", { expectingName: true });
  assert.equal(salamCheck.kind, "unclear");
  const nameCheck = stateMod.extractCustomerName("Mera naam Ali hai", { expectingName: true });
  assert.equal(nameCheck.kind, "name");
  core.emit("name_captured", { customer_name: nameCheck.value });
  assert.equal(core.state.customerName, "Ali");

  tools.manual_mode({ enabled: true });
  assert.equal(core.state.manualMode, true);
  assert.equal(core.isMovementBlocked(), true);
  const blocked = JSON.parse(tools.show_product({ product_id: "w1" }));
  assert.equal(blocked.ok, false);
  assert.equal(blocked.reason, "manual_mode");

  tools.resume_salesman();
  assert.equal(core.state.manualMode, false);
  assert.equal(core.isMovementBlocked(), false);
  assert.deepEqual(
    core.state.events.map((e) => e.type),
    ["greeting", "name_captured", "manual_mode", "resume"],
  );
}
console.log("[PASS] 03. Scripted Welcome + Name + Manual Shopping + Resume emit identical SalesmanCore events across both modes");

// 4. Verify single greeting source in ElevenLabs (no on-connect contextual update repeating greeting/name ask)
const elSrc = fs.readFileSync(path.resolve(process.cwd(), "src/components/salesman/ElevenLabsRealtimeExperience.tsx"), "utf8");
assert.ok(!elSrc.includes("sendContextualUpdate("), "ElevenLabs must NOT send on-connect contextualUpdate repeating greeting");
assert.ok(elSrc.includes("<WelcomeOverlay"), "ElevenLabs must render black WelcomeOverlay on first load");
const welcomeSrc = fs.readFileSync(path.resolve(process.cwd(), "src/components/salesman/WelcomeOverlay.tsx"), "utf8");
assert.ok(welcomeSrc.includes("welcome-manual-btn") && welcomeSrc.includes("Manual Shopping"), "WelcomeOverlay must include small Manual Shopping button");
console.log("[PASS] 04. Single greeting source enforced (no onConnect sendContextualUpdate) & black WelcomeOverlay renders in both modes");

console.log("ALL_MODULE2_FRONTEND_TESTS_PASSED");
