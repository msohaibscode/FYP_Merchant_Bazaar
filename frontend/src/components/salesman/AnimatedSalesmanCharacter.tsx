"use client";

import React from "react";
import type { CharacterAnimation } from "./salesmanState";

/**
 * AnimatedSalesmanCharacter (Module 10)
 * -------------------------------------
 * A single, consistent virtual AI Salesman character rendered as inline SVG
 * with CSS keyframe animation states:
 *   greeting | idle | listening | thinking | speaking | muted | off
 *
 * - Zero external animation libraries or heavy assets (fast first paint).
 * - Appearance is identical across states (same face, hair, clothing) —
 *   only animation timing/indicators change.
 * - Mouth movement runs only while `speaking` (audio-driven playback cycle)
 *   and stops immediately when the state changes.
 * - Idle motion is reduced to gentle fades when `reducedMotion` is true.
 */

const CSS = `
@keyframes mb-char-breathe { 0%,100% { transform: translateY(0) } 50% { transform: translateY(-3px) } }
@keyframes mb-char-blink { 0%,92%,100% { transform: scaleY(1) } 95% { transform: scaleY(0.08) } }
@keyframes mb-char-talk { 0%,100% { transform: scaleY(0.35) } 50% { transform: scaleY(1) } }
@keyframes mb-char-nod { 0%,100% { transform: rotate(0deg) } 25% { transform: rotate(-3deg) } 75% { transform: rotate(3deg) } }
@keyframes mb-char-rise { from { opacity: 0; transform: translateY(24px) scale(0.96) } to { opacity: 1; transform: none } }
@keyframes mb-char-ring { 0% { opacity: .55; transform: scale(.85) } 100% { opacity: 0; transform: scale(1.5) } }
@keyframes mb-char-thinkdot { 0%,80%,100% { opacity: .25 } 40% { opacity: 1 } }
.mb-char-root { display:flex; align-items:center; justify-content:center; position:relative; }
.mb-char-svg { overflow: visible; }
.mb-char-anim-greet { animation: mb-char-rise .9s ease-out both, mb-char-nod 2.4s ease-in-out .9s infinite; transform-origin: 50% 90%; }
.mb-char-anim-idle { animation: mb-char-breathe 4.5s ease-in-out infinite; transform-origin: 50% 90%; }
.mb-char-anim-listen { animation: mb-char-breathe 2.6s ease-in-out infinite; transform-origin: 50% 90%; }
.mb-char-anim-think { animation: mb-char-nod 3.2s ease-in-out infinite; transform-origin: 50% 90%; }
.mb-char-anim-speak { animation: mb-char-breathe 3.4s ease-in-out infinite; transform-origin: 50% 90%; }
.mb-char-anim-muted { animation: none; }
.mb-char-anim-off { animation: none; opacity: .55; filter: saturate(.5); }
.mb-char-eyes { animation: mb-char-blink 5.5s ease-in-out infinite; transform-origin: center; }
.mb-char-mouth-idle { transform: scaleY(.35); transform-origin: center; }
.mb-char-mouth-talk { animation: mb-char-talk .32s ease-in-out infinite; transform-origin: center; }
.mb-char-ring { position:absolute; inset:-8%; border-radius:50%; border:2px solid rgba(59,130,246,.5); animation: mb-char-ring 1.6s ease-out infinite; pointer-events:none; }
.mb-char-ring:nth-of-type(2) { animation-delay:.8s; }
.mb-char-dot { width:7px; height:7px; border-radius:9999px; background:#64748b; display:inline-block; margin-right:3px; animation: mb-char-thinkdot 1.2s ease-in-out infinite; }
.mb-char-dot:nth-child(2){ animation-delay:.2s } .mb-char-dot:nth-child(3){ animation-delay:.4s }
@media (prefers-reduced-motion: reduce) {
  .mb-char-root *, .mb-char-root { animation-duration: 0s !important; animation-iteration-count: 1 !important; }
}
`;

const STATE_LABEL: Record<CharacterAnimation, string> = {
  greeting: "Greeting you",
  idle: "Ready",
  listening: "Listening",
  thinking: "Thinking",
  speaking: "Speaking",
  muted: "Microphone muted",
  off: "Assistant paused",
};

export default function AnimatedSalesmanCharacter({
  state,
  size = 220,
  primaryColor = "#1a5c38",
  reducedMotion = false,
}: {
  state: CharacterAnimation;
  size?: number;
  primaryColor?: string;
  reducedMotion?: boolean;
}) {
  const animClass = `mb-char-anim-${state}`;
  const mouthClass =
    state === "speaking" && !reducedMotion ? "mb-char-mouth-talk" : "mb-char-mouth-idle";
  const idleClass = reducedMotion ? "mb-char-anim-off" : animClass;
  const ringColor = state === "listening" ? "rgba(37,99,235,.55)" : `${primaryColor}88`;

  return (
    <div
      className="mb-char-root"
      style={{ width: size, height: size }}
      role="img"
      aria-label={`AI Salesman character — ${STATE_LABEL[state]}`}
    >
      <style>{CSS}</style>

      {(state === "listening" || state === "greeting") && !reducedMotion && (
        <>
          <span className="mb-char-ring" style={{ borderColor: ringColor }} />
          <span className="mb-char-ring" style={{ borderColor: ringColor }} />
        </>
      )}

      <svg
        className="mb-char-svg"
        width={size}
        height={size}
        viewBox="0 0 200 200"
        aria-hidden="true"
      >
        {/* consistent identity: hair, face, shirt — identical across all states */}
        <g className={idleClass}>
          {/* shoulders / clothing */}
          <path
            d="M42 200 C42 158 74 140 100 140 C126 140 158 158 158 200 Z"
            fill={primaryColor}
          />
          <path d="M92 142 L100 156 L108 142 Z" fill="#f3f4f6" />
          {/* neck */}
          <rect x="93" y="122" width="14" height="24" rx="6" fill="#e8b98a" />
          {/* head */}
          <ellipse cx="100" cy="92" rx="40" ry="44" fill="#f5c9a0" />
          {/* hair */}
          <path
            d="M58 88 C58 52 84 42 100 42 C116 42 142 52 142 88 C142 70 128 62 100 62 C72 62 58 70 58 88 Z"
            fill="#1f2937"
          />
          {/* eyebrows */}
          <rect x="76" y="78" width="18" height="4" rx="2" fill="#1f2937" />
          <rect x="106" y="78" width="18" height="4" rx="2" fill="#1f2937" />
          {/* eyes */}
          <g className={reducedMotion ? undefined : "mb-char-eyes"}>
            <circle cx="85" cy="92" r="5" fill="#111827" />
            <circle cx="115" cy="92" r="5" fill="#111827" />
          </g>
          {/* attentive look while listening */}
          {state === "listening" && (
            <>
              <circle cx="83" cy="90" r="6" fill="#1d4ed8" opacity="0.18" />
              <circle cx="117" cy="90" r="6" fill="#1d4ed8" opacity="0.18" />
            </>
          )}
          {/* mouth */}
          <g className={mouthClass}>
            <rect x="90" y="112" width="20" height="9" rx="4.5" fill="#9c5c4a" />
          </g>
        </g>
      </svg>

      {state === "thinking" && (
        <div style={{ position: "absolute", bottom: -4, display: "flex" }}>
          <span className="mb-char-dot" />
          <span className="mb-char-dot" />
          <span className="mb-char-dot" />
        </div>
      )}
    </div>
  );
}
