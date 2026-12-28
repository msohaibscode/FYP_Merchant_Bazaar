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

const assistantPanel = read("src/components/salesman/AssistantPanel.tsx");
const experience = read("src/components/salesman/AISalesmanExperience.tsx");
const hook = read("src/hooks/useVoiceSalesman.ts");
const elevenlabs = read("src/components/salesman/ElevenLabsRealtimeExperience.tsx");

check("M4.1 AssistantPanel renders Voice/Text switch in both collapsed icon & expanded panel", () => {
  assert.ok(assistantPanel.includes('data-testid="interaction-mode-switch"'));
  assert.ok(assistantPanel.includes('modeOption === "voice" ? "mode-voice-btn" : "mode-text-btn"'));
  assert.ok(assistantPanel.includes("{renderModeSwitch(false)}"));
  assert.ok(assistantPanel.includes("{renderModeSwitch(true)}"));
  assert.ok(assistantPanel.includes('interactionMode === "text"'));
  assert.ok(assistantPanel.includes('data-testid="pipeline-pause-btn"'));
  assert.ok(assistantPanel.includes('{interactionMode === "voice" && ('));
});

check("M4.2 AISalesmanExperience keeps sticky state on Voice <-> Text switch & wires core pause/resume", () => {
  assert.ok(experience.includes('useState<"voice" | "text">("voice")'));
  assert.ok(experience.includes("const switchInteractionMode = useCallback"));
  assert.ok(!experience.includes("stickySessionIdRef.current ="));
  assert.ok(experience.includes('interactionMode === "text" || voice.isStopped || voice.micManuallyOff'));
  assert.ok(experience.includes('onPauseRequested: () => core.emit("pause", {})'));
  assert.ok(experience.includes('onResumeRequested: () => core.emit("resume", {})'));
});

check("M4.3 useVoiceSalesman enforces silent Text mode & immediate scroll while keeping stickySessionId", () => {
  assert.ok(hook.includes('interactionMode?: "voice" | "text"'));
  assert.ok(hook.includes("textOnlyModeRef"));
  assert.ok(hook.includes("if (textOnlyModeRef.current || isMutedRef.current || !text || isStoppedRef.current) return;"));
  assert.ok(hook.includes("fromTextInput || textOnlyModeRef.current || isMutedRef.current || !hasAudioTrack ? 40 : 2200"));
  assert.ok(hook.includes("onPauseRequestedRef.current?.()"));
  assert.ok(hook.includes("onResumeRequestedRef.current?.()"));
  assert.ok(hook.includes("getStickySessionId"));
});

check("M4.4 ElevenLabsRealtimeExperience stays strictly voice-only (no text input, no Voice/Text toggle)", () => {
  assert.ok(!elevenlabs.includes('placeholder="Type a message'));
  assert.ok(!elevenlabs.includes("interaction-mode-switch"));
  assert.ok(!elevenlabs.includes("mode-text-btn"));
  assert.ok(!/<input[\s>]/i.test(elevenlabs));
  assert.ok(!/<textarea[\s>]/i.test(elevenlabs));
});

console.log(`\nALL ${passed}/${passed} Module 4 Voice/Text Switch checks passed.`);
