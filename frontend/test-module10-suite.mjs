/**
 * Module 10 Test Suite — 20 checks (offline, dependency-free)
 * ============================================================
 * Validates the pure logic layer of the Animated AI Salesman experience:
 *   - character animation states derived from REAL voice/audio signals
 *   - logical assistant UI states + permitted transitions
 *   - OPTIONAL customer-name extraction (never authentication)
 *   - neutral voice preference options (no gender inference from names)
 *   - reduced-motion transition profile
 *
 * Runs the shipped `salesmanState.ts` directly by transpiling it with the
 * project's own TypeScript compiler — no test framework is added to the app.
 *
 * Usage:  cd frontend && node test-module10-suite.mjs
 */

import fs from "node:fs";
import path from "node:path";
import os from "node:os";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const ts = require("typescript");

const SRC = path.join(process.cwd(), "src", "components", "salesman", "salesmanState.ts");
const js = ts.transpileModule(fs.readFileSync(SRC, "utf8"), {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: "ES2019" },
}).outputText;

const tmp = path.join(os.tmpdir(), `mb-salesmanState-${Date.now()}.cjs`);
fs.writeFileSync(tmp, js);
const m = require(tmp);
fs.unlinkSync(tmp);

const results = [];
function chk(n, name, passed, detail = "") {
  results.push(passed);
  console.log(`[${passed ? "PASS" : "FAIL"}] ${String(n).padStart(2, "0")}. ${name}${detail ? ` | ${detail}` : ""}`);
}

const idleSignals = {
  agentDisabled: false, manualMode: false, paused: false, muted: false,
  isSpeaking: false, isTranscribing: false, isUserSpeaking: false, isListening: false,
  micPermissionDenied: false,
};
const sig = (over = {}) => ({ ...idleSignals, ...over });

// ── Character animation states (driven by real voice events) ────────────────
chk(1, "Idle signals render idle animation", m.resolveCharacterAnimation(sig()) === "idle");
chk(2, "Disabled agent never shows active animation", m.resolveCharacterAnimation(sig({ agentDisabled: true, isListening: true, isSpeaking: true })) === "off");
chk(3, "Manual shopping mode shows off state", m.resolveCharacterAnimation(sig({ manualMode: true })) === "off");
chk(4, "Paused assistant shows off state", m.resolveCharacterAnimation(sig({ paused: true })) === "off");
chk(5, "Denied microphone shows muted, never listening",
  m.resolveCharacterAnimation(sig({ micPermissionDenied: true, isListening: true })) === "muted");
chk(6, "Genuine audio playback drives speaking animation",
  m.resolveCharacterAnimation(sig({ isSpeaking: true, isListening: true })) === "speaking");
chk(7, "Processing drives thinking animation (distinct from listening)",
  m.resolveCharacterAnimation(sig({ isTranscribing: true })) === "thinking");
chk(8, "Active microphone drives listening animation",
  m.resolveCharacterAnimation(sig({ isUserSpeaking: true })) === "listening" &&
  m.resolveCharacterAnimation(sig({ isListening: true })) === "listening");

// ── Logical assistant UI states ──────────────────────────────────────────────
chk(9, "UI state mapping: SPEAKING / THINKING / LISTENING / IDLE",
  m.resolveAssistantUiState(sig({ isSpeaking: true })) === "SPEAKING" &&
  m.resolveAssistantUiState(sig({ isTranscribing: true })) === "THINKING" &&
  m.resolveAssistantUiState(sig({ isListening: true })) === "LISTENING" &&
  m.resolveAssistantUiState(sig()) === "IDLE");
chk(10, "UI state mapping: DISABLED / MANUAL_MODE / MUTED",
  m.resolveAssistantUiState(sig({ agentDisabled: true })) === "DISABLED" &&
  m.resolveAssistantUiState(sig({ manualMode: true })) === "MANUAL_MODE" &&
  m.resolveAssistantUiState(sig({ muted: true })) === "MUTED");

// ── Transition table ────────────────────────────────────────────────────────
chk(11, "Welcome flow transitions are permitted",
  m.canTransition("WELCOME", "GREETING") === true &&
  m.canTransition("GREETING", "ASKING_CUSTOMER_NAME") === true &&
  m.canTransition("ASKING_CUSTOMER_NAME", "WAITING_FOR_NAME") === true &&
  m.canTransition("WAITING_FOR_NAME", "TRANSITIONING_TO_STORE") === true &&
  m.canTransition("TRANSITIONING_TO_STORE", "IDLE") === true);
chk(12, "Conversation cycle transitions are permitted",
  m.canTransition("IDLE", "LISTENING") === true &&
  m.canTransition("LISTENING", "THINKING") === true &&
  m.canTransition("THINKING", "SPEAKING") === true &&
  m.canTransition("SPEAKING", "IDLE") === true);
chk(13, "Invalid jumps are rejected (no skip from welcome to shopping state)",
  m.canTransition("WELCOME", "IDLE") === false &&
  m.canTransition("GREETING", "LISTENING") === false &&
  m.canTransition("DISABLED", "LISTENING") === false &&
  m.canTransition("MANUAL_MODE", "SPEAKING") === false);
chk(14, "Interruption/cancellation paths: active states may pause or disable",
  m.canTransition("SPEAKING", "PAUSED") === true &&
  m.canTransition("LISTENING", "DISABLED") === true &&
  m.canTransition("SPEAKING", "MANUAL_MODE") === true &&
  m.canTransition("DISABLED", "IDLE") === true &&
  m.canTransition("MANUAL_MODE", "IDLE") === true);

// ── Optional customer-name interaction ───────────────────────────────────────
const name = (t) => m.extractCustomerName(t);
chk(15, "Spoken name captured (English) without trailing sentence words",
  name("Hello, my name is Ahmed Khan. I want shirts").value === "Ahmed Khan",
  JSON.stringify(name("Hello, my name is Ahmed Khan. I want shirts")));
chk(16, "Spoken name captured (Roman Urdu) — 'mera naam Bilal hai'",
  name("Ji mera naam Bilal hai").value === "Bilal",
  JSON.stringify(name("Ji mera naam Bilal hai")));
chk(17, "'Just call me Ali' resolves to Ali",
  name("Just call me Ali").value === "Ali",
  JSON.stringify(name("Just call me Ali")));
chk(18, "Refusal and non-name sentences never produce a name",
  name("I don't want to share my name").kind === "refused" &&
  name("naam nahi batana").kind === "refused" &&
  name("I am looking for shirts").kind === "unclear" &&
  name("").kind === "unclear");

// ── Neutral voice preferences + reduced motion ───────────────────────────────
const gendered = /male|female|man|woman|guy|lad(y|y)?/i;
chk(19, "Voice options are neutral-labelled, unique, and language-mapped",
  Array.isArray(m.VOICE_OPTIONS) &&
  m.VOICE_OPTIONS.length >= 2 &&
  m.VOICE_OPTIONS.every((v) => !gendered.test(v.label)) &&
  new Set(m.VOICE_OPTIONS.map((v) => v.id)).size === m.VOICE_OPTIONS.length &&
  m.voiceForLanguage(m.VOICE_OPTIONS[0], "en-US") === m.VOICE_OPTIONS[0].englishVoice &&
  m.voiceForLanguage(m.VOICE_OPTIONS[0], "ur-PK").startsWith("ur-PK-") &&
  m.findVoiceOption("voice1").id === "voice1" &&
  m.findVoiceOption("nope") === null,
  m.VOICE_OPTIONS.map((v) => v.label).join(","));

const reduced = m.motionProfile(true);
const full = m.motionProfile(false);
chk(20, "Reduced-motion profile collapses travel and shortens transition",
  reduced.travelVw === 0 && reduced.transitionMs <= 300 && reduced.idleIntensity === "none" &&
  full.travelVw > 0 && full.transitionMs >= 600 && full.transitionMs <= 1000);

// ── Summary ──────────────────────────────────────────────────────────────────
const passed = results.filter(Boolean).length;
console.log(`\nRESULTS: ${passed}/${results.length} PASSED`);
process.exitCode = passed === results.length ? 0 : 1;
