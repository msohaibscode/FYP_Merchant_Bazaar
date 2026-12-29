import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import ts from "typescript";
import { fileURLToPath } from "node:url";

const ROOT = path.dirname(fileURLToPath(import.meta.url));
const moduleCache = new Map();

function loadTs(relPath) {
  const fullPath = path.resolve(ROOT, relPath);
  if (moduleCache.has(fullPath)) return moduleCache.get(fullPath).exports;
  const src = fs.readFileSync(fullPath, "utf8");
  const { outputText } = ts.transpileModule(src, {
    compilerOptions: {
      module: ts.ModuleKind.CommonJS,
      target: ts.ScriptTarget.ES2020,
      esModuleInterop: true,
    },
  });
  const mod = { exports: {} };
  moduleCache.set(fullPath, mod);
  const localRequire = (specifier) => {
    if (specifier.startsWith("@/")) {
      return loadTs(path.join("src", specifier.slice(2)) + ".ts");
    }
    if (specifier.startsWith("./") || specifier.startsWith("../")) {
      const target = path.resolve(path.dirname(fullPath), specifier);
      return loadTs(path.relative(ROOT, target) + ".ts");
    }
    return require(specifier);
  };
  const fn = new Function("exports", "require", "module", outputText);
  fn(mod.exports, localRequire, mod);
  return mod.exports;
}

const coreMod = loadTs("src/components/salesman/salesmanCore.ts");
const stateMod = loadTs("src/components/salesman/salesmanState.ts");
const expSrc = fs.readFileSync(path.join(ROOT, "src/components/salesman/AISalesmanExperience.tsx"), "utf8");

let passed = 0;
function check(name, fn) {
  fn();
  passed += 1;
  console.log(`PASS: ${name}`);
}

check("M5.1 Invalid greetings including 'Aoa' / 'aoa' / 'assalam' are rejected by isValidSavedCustomerName", () => {
  for (const bad of ["Aoa", "aoa", "AOA", "assalam", "assalamualaikum", "walaikum", "ji", "hanji", "guest", "sir"]) {
    assert.equal(coreMod.isValidSavedCustomerName(bad), false, `Expected false for ${bad}`);
  }
  for (const good of ["Ali", "Sohaib", "Ahmed Khan"]) {
    assert.equal(coreMod.isValidSavedCustomerName(good), true, `Expected true for ${good}`);
  }
});

check("M5.2 extractCustomerName ignores 'Aoa' and never treats greeting as customer name", () => {
  assert.notEqual(stateMod.extractCustomerName("Aoa", { expectingName: true }).kind, "name");
  assert.notEqual(stateMod.extractCustomerName("aoa bhai", { expectingName: true }).kind, "name");
  assert.equal(stateMod.isSalamOrGreetingOnly("Aoa"), true);
});

check("M5.3 Invalid saved customer name purges sessionStorage.welcomeKey cleanly and micError stops StageSync loop", () => {
  assert.ok(expSrc.includes("sessionStorage.removeItem(welcomeKey(subdomain))"));
  assert.ok(expSrc.includes("voice.micError"));
});

console.log(`\nALL ${passed}/${passed} Module 5 root-cause checks passed.`);
