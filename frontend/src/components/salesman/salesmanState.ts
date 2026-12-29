/**
 * AI Salesman Experience — pure UI-state logic (Module 10).
 *
 * No React imports: this module is consumed by the animated salesman
 * components AND by the offline Module 10 test suite.
 *
 * Design rules (module10.md):
 *  - Character animation state is derived from REAL voice/audio events
 *    (listening / transcribing / speaking flags), never from LLM text.
 *  - Customer names are optional and are NEVER treated as authentication.
 *  - Voice options use neutral labels; no gender is inferred from a name.
 */

// ── Character animation states ────────────────────────────────────────────────
export type CharacterAnimation =
  | "greeting"
  | "idle"
  | "listening"
  | "thinking"
  | "speaking"
  | "muted"
  | "off";

// ── Logical assistant UI states (module10.md §11) ─────────────────────────────
export type SalesmanUiState =
  | "WELCOME"
  | "GREETING"
  | "ASKING_CUSTOMER_NAME"
  | "WAITING_FOR_NAME"
  | "TRANSITIONING_TO_STORE"
  | "IDLE"
  | "LISTENING"
  | "THINKING"
  | "SPEAKING"
  | "MUTED"
  | "PAUSED"
  | "DISABLED"
  | "MANUAL_MODE";

/** Real voice/audio signals received from the existing voice hook. */
export interface VoiceSignals {
  agentDisabled: boolean;
  manualMode: boolean;
  paused: boolean;
  muted: boolean;
  isSpeaking: boolean;
  isTranscribing: boolean;
  isUserSpeaking: boolean;
  isListening: boolean;
  micPermissionDenied: boolean;
}

/**
 * Maps actual voice-session signals onto the character animation state.
 * Precedence: disabled/manual/off > muted > speaking > thinking > listening > idle.
 * Speaking only wins while TTS audio is genuinely playing; a denied mic can
 * never produce a listening animation.
 */
export function resolveCharacterAnimation(signals: VoiceSignals): CharacterAnimation {
  if (signals.agentDisabled || signals.manualMode || signals.paused) return "off";
  if (signals.micPermissionDenied && !signals.isSpeaking) return "muted";
  if (signals.isSpeaking) return "speaking";
  if (signals.isTranscribing) return "thinking";
  if (signals.muted) return "muted";
  if (signals.isUserSpeaking || signals.isListening) return "listening";
  return "idle";
}

/** Maps voice signals onto the logical assistant UI state. */
export function resolveAssistantUiState(signals: VoiceSignals): SalesmanUiState {
  if (signals.agentDisabled) return "DISABLED";
  if (signals.manualMode) return "MANUAL_MODE";
  if (signals.paused) return "PAUSED";
  if (signals.isSpeaking) return "SPEAKING";
  if (signals.isTranscribing) return "THINKING";
  if (signals.isUserSpeaking || signals.isListening) return "LISTENING";
  if (signals.muted) return "MUTED";
  return "IDLE";
}

// ── Valid transitions ─────────────────────────────────────────────────────────
const ACTIVE_STATES: SalesmanUiState[] = [
  "IDLE", "LISTENING", "THINKING", "SPEAKING", "MUTED", "WAITING_FOR_NAME",
];

const TRANSITIONS: Record<SalesmanUiState, SalesmanUiState[]> = {
  WELCOME: ["GREETING"],
  GREETING: ["ASKING_CUSTOMER_NAME", "TRANSITIONING_TO_STORE"],
  ASKING_CUSTOMER_NAME: ["WAITING_FOR_NAME", "TRANSITIONING_TO_STORE"],
  WAITING_FOR_NAME: ["TRANSITIONING_TO_STORE", "ASKING_CUSTOMER_NAME"],
  TRANSITIONING_TO_STORE: ["IDLE"],
  IDLE: ["LISTENING", "PAUSED", "DISABLED", "MANUAL_MODE", "ASKING_CUSTOMER_NAME"],
  LISTENING: ["THINKING", "MUTED", "PAUSED", "DISABLED", "MANUAL_MODE"],
  THINKING: ["SPEAKING", "IDLE", "PAUSED", "DISABLED", "MANUAL_MODE"],
  SPEAKING: ["IDLE", "LISTENING", "PAUSED", "DISABLED", "MANUAL_MODE"],
  MUTED: ["LISTENING", "IDLE", "PAUSED", "DISABLED", "MANUAL_MODE"],
  PAUSED: ["IDLE", "DISABLED", "MANUAL_MODE"],
  DISABLED: ["IDLE"],
  MANUAL_MODE: ["IDLE"],
};

/** True when `from -> to` is a permitted assistant UI-state transition. */
export function canTransition(from: SalesmanUiState, to: SalesmanUiState): boolean {
  const allowed = TRANSITIONS[from];
  if (allowed && allowed.includes(to)) return true;
  // Interruption / cancellation paths: any still-active state may pause or disable.
  if (ACTIVE_STATES.includes(from) && (to === "PAUSED" || to === "DISABLED" || to === "MANUAL_MODE")) {
    return true;
  }
  return false;
}

// ── Optional customer-name handling ───────────────────────────────────────────
const GREETING_PREFIX_RE =
  /^(?:assalam[- ]?o[- ]?alaikum|assalamualaikum|assalamoalaikum|wa[- ]?alaikum\s+assalam|wa[- ]?alaikum\s+salam|walaikum\s+assalam|walaikum\s+salam|walekumsalam|walaikumsalam|aoa|salam|hello|hi|hey|ji|haan\s*ji|han\s*ji|السلام\s*علیکم|وعلیکم\s*السلام|سلام|ہیلو|جی)\b[\s,!.\u060C\u06D4]*/i;

const SALAM_GREETING_ONLY_RE =
  /^(?:(?:assalam[- ]?o[- ]?alaikum|assalamualaikum|assalamoalaikum|wa[- ]?alaikum\s+(?:as)?salam|walaikum\s+(?:as)?salam|walekumsalam|walaikumsalam|aoa|salam|hello|hi|hey|ji|haan\s*ji|han\s*ji|han|jee|shukriya|thanks|theek\s+hoon|main\s+theek\s+hoon|khuda\s+hafiz|allah\s+hafiz|السلام\s*علیکم|وعلیکم\s*السلام|سلام|ہیلو|جی|شکریہ)[\s,!.\u060C\u06D4]*)+$/i;

const NAME_PATTERNS: RegExp[] = [
  /(?:my name is|my name's|call me|i am|i'm|this is|my\s*self)\s+([a-zA-Z][a-zA-Z .'-]{1,60})/i,
  /(?:mera naa?m|naa?m hai|naa?m)\s+([a-zA-Z][a-zA-Z .'-]{1,60}?)(?:\s+hai|$)/i,
  /\bmain\s+([a-zA-Z][a-zA-Z .'-]{1,40}?)\s+hoon\b/i,
  // Urdu Perso-Arabic script patterns (Chrome/Edge ur-PK SpeechRecognition output)
  /(?:میرا\s+نام|نام\s+ہے)\s+([\u0600-\u06FF]+(?:\s+[\u0600-\u06FF]+)?)\s*(?:ہے|$)/,
  /(?:^|\s)میں\s+([\u0600-\u06FF]+(?:\s+[\u0600-\u06FF]+)?)\s+ہوں(?:\s|$)/,
];

const REFUSAL_PATTERNS: RegExp[] = [
  /\b(no name|don'?t want|do not want|not sharing|skip|nahi(?:\s+naam)?|naam nahi|koi naam nahi)\b/i,
  /(?:نام\s+نہیں|نہیں\s+بتانا)/,
];

// Words that indicate the sentence continued into something other than a name.
const NON_NAME_WORDS = new Set([
  "looking", "interested", "shopping", "browsing", "want", "wanting",
  "here", "just", "only", "not", "fine", "okay", "ok", "please", "and", "or", "aur",
  "hello", "hi", "hey", "aoa", "salam", "assalam", "assalamualaikum", "assalamoalaikum", "alaikum", "wa", "walaikum", "walekumsalam", "walaikumsalam",
  "ji", "haan", "han", "hanji", "jee", "nahi",
  "yes", "no", "thanks", "thank", "shukriya", "shirt", "shirts", "suit", "suits",
  "clothes", "price", "rate", "start", "products", "store", "shop", "help",
  "show", "dikhao", "chahiye", "lena", "buy", "order", "checkout", "cart", "sir",
  "sirf", "ab", "bhi", "kuch", "kar", "karo", "wala", "wali", "sab", "saari", "cheezein",
  "watch", "watches", "bag", "bags", "dupatta", "wallet", "headphones", "shoes", "bottle", "sunglasses",
  "manual", "karni", "karna", "karne", "khud", "dekh", "dekhta", "dekho", "loonga", "lunga", "loongi",
  "hai", "hain", "hoon", "hu", "ho", "naam", "nam", "sahab", "saab", "bhai",
  "ahamd", "asad", "ayesha", "uzma", "salman", "sohaibstore",
  "السلام", "علیکم", "سلام", "جی", "ہاں", "نہیں", "ہیلو", "شکریہ", "مدد",
  "شرٹ", "سوٹ", "قیمت", "اسٹور", "شاپنگ", "ہے", "ہیں", "ہوں", "میرا", "نام", "میں",
  "صرف", "دکھاؤ", "دکھائیں", "بتاؤ", "بتائیں", "چاہیے", "لینا", "بک", "آرڈر", "کارٹ",
  "گھڑی", "گھڑیاں", "واچ", "واچز", "بیگ", "بیگز", "جوتا", "جوتے", "انگوٹھی", "دوپٹہ", "بوتل", "بٹوہ", "عینک", "ہیڈفون",
  "مینوئل", "خود", "کرنی", "کرنا", "کرو", "کریں", "دیکھ", "دیکھنا",
]);

export function formatSalesmanName(raw: string | null | undefined, fallback = "AI Salesman"): string {
  const txt = (raw || "").trim();
  if (!txt) return fallback;
  return txt
    .split(/\s+/)
    .filter(Boolean)
    .map((w) => (/^[a-zA-Z]/.test(w) ? w.charAt(0).toUpperCase() + w.slice(1) : w))
    .join(" ");
}

const WELCOME_NON_NAME_SHOPPING_WORDS = new Set([
  "watch", "watches", "shirt", "shirts", "suit", "suits", "bag", "bags",
  "shoes", "wallet", "dupatta", "headphones", "bottle", "sunglasses",
  "book", "order", "cart", "dikhao", "chahiye", "price", "rate",
]);

export type NameExtraction =
  | { kind: "name"; value: string }
  | { kind: "refused" }
  | { kind: "unclear" };

function toTitleCaseName(raw: string): string {
  return raw
    .split(/\s+/)
    .filter(Boolean)
    .map((w) => (/^[a-zA-Z]/.test(w) ? w.charAt(0).toUpperCase() + w.slice(1).toLowerCase() : w))
    .join(" ");
}

export function isSalamOrGreetingOnly(input: string): boolean {
  const txt = (input || "").trim();
  return Boolean(txt) && SALAM_GREETING_ONLY_RE.test(txt);
}

/**
 * Extracts an OPTIONAL conversational name from customer speech/text.
 * Never used for authentication, and never used to infer voice or gender.
 */
export function extractCustomerName(
  input: string,
  options?: { expectingName?: boolean },
): NameExtraction {
  const text = (input || "").trim();
  if (!text) return { kind: "unclear" };
  if (isSalamOrGreetingOnly(text)) return { kind: "unclear" };

  for (const refusal of REFUSAL_PATTERNS) {
    if (refusal.test(text)) return { kind: "refused" };
  }

  const stripped = text.replace(GREETING_PREFIX_RE, "").trim();
  const candidates = stripped && stripped !== text ? [stripped, text] : [text];

  for (const candidateText of candidates) {
    for (const pattern of NAME_PATTERNS) {
      const match = pattern.exec(candidateText);
      if (match && match[1]) {
        // Keep only the first spoken clause, then at most three name words;
        // trailing connector words are dropped so sentence continuations
        // ("... and I want shirts") never leak into the name.
        const firstClause = match[1].split(/[.!?\u06D4\u061F]/)[0];
        const words = firstClause
          .replace(/[^a-zA-Z\u0600-\u06FF '-]/g, "")
          .split(/\s+/)
          .filter(Boolean)
          .slice(0, 3);
        while (words.length && NON_NAME_WORDS.has(words[words.length - 1].toLowerCase())) {
          words.pop();
        }
        const cleaned = words.join(" ").replace(/\s+/g, " ").trim();
        if (cleaned.length >= 2 && !NON_NAME_WORDS.has(cleaned.split(" ")[0].toLowerCase())) {
          return { kind: "name", value: toTitleCaseName(cleaned) };
        }
      }
    }
  }

  // When the agent just asked for the customer's name on the welcome screen,
  // accept direct 1-3 word name replies (e.g. "Sohaib", "Sohaib hai", "صہیب", "شعیب", "صحیب").
  if (options?.expectingName && stripped) {
    const firstClause = stripped.split(/[.!?\u06D4\u061F]/)[0];
    const words = firstClause
      .replace(/[^a-zA-Z\u0600-\u06FF '-]/g, "")
      .split(/\s+/)
      .filter(Boolean);
    while (words.length && NON_NAME_WORDS.has(words[0].toLowerCase())) {
      words.shift();
    }
    while (words.length && NON_NAME_WORDS.has(words[words.length - 1].toLowerCase())) {
      words.pop();
    }
    if (
      words.length >= 1 &&
      words.length <= 3 &&
      words.every(
        (w) =>
          w.length >= 2 &&
          !NON_NAME_WORDS.has(w.toLowerCase()) &&
          !WELCOME_NON_NAME_SHOPPING_WORDS.has(w.toLowerCase()),
      )
    ) {
      return { kind: "name", value: toTitleCaseName(words.join(" ")) };
    }
  }

  return { kind: "unclear" };
}

// ── Neutral voice preference options ──────────────────────────────────────────
export interface VoiceOption {
  id: string;          // stable preference id
  label: string;       // neutral label — never a gender assumption
  urduVoice: string;   // Edge-TTS voice used for Urdu playback
  englishVoice: string;
}

export const VOICE_OPTIONS: VoiceOption[] = [
  { id: "voice1", label: "Voice 1", urduVoice: "ur-PK-AsadNeural", englishVoice: "en-US-AndrewNeural" },
  { id: "voice2", label: "Voice 2", urduVoice: "ur-PK-UzmaNeural", englishVoice: "en-US-AvaNeural" },
];

/** Resolves the playback voice for an option in the active language. */
export function voiceForLanguage(option: VoiceOption, language: string): string {
  return /en/i.test(language || "") ? option.englishVoice : option.urduVoice;
}

/** Finds a selectable voice option by its neutral preference id. */
export function findVoiceOption(id: string | null | undefined): VoiceOption | null {
  if (!id) return null;
  return VOICE_OPTIONS.find((v) => v.id === id) || null;
}

// ── Experience persistence keys & motion profile ──────────────────────────────
export function welcomeKey(slug: string): string {
  return `mb_welcome_done_${slug}`;
}
export function welcomeGreetedKey(slug: string): string {
  return `mb_welcome_greeted_${slug}`;
}
export function agentDisabledKey(slug: string): string {
  return `mb_agent_disabled_${slug}`;
}
export function manualModeKey(slug: string): string {
  return `mb_manual_mode_${slug}`;
}
export function voicePrefKey(slug: string): string {
  return `mb_voice_pref_${slug}`;
}
export function customerNameKey(slug: string): string {
  return `mb_customer_name_${slug}`;
}

/**
 * Reduced-motion profile: transitions collapse to simple fades and the
 * welcome->storefront slide becomes a plain fade with no travel distance.
 */
export function motionProfile(reducedMotion: boolean): {
  transitionMs: number;
  travelVw: number;
  idleIntensity: "none" | "subtle";
} {
  return reducedMotion
    ? { transitionMs: 200, travelVw: 0, idleIntensity: "none" }
    : { transitionMs: 800, travelVw: 40, idleIntensity: "subtle" };
}

// ── Semantic stop & wake-up detection (Item 5) ───────────────────────────────
const STOP_INTENT_PATTERNS: RegExp[] = [
  /\b(wait|ruko|ruk\s*jao|rukna|thehro|stop|pause|chup(?:\s+karo|\s+ho(?:\s+jao)?|\s+raho)?|shutup|quiet|silence|hold\s*on|hang\s*on)\b/i,
  /\b(ek\s*minute|aik\s*minute|ek\s*second|aik\s*second|just\s*a\s*minute|just\s*a\s*second|thori\s*der|abhi\s*nahi|baad\s*mein)\b/i,
  /\b(bas|bas\s*karo|kuch\s*mat\s*bolo|let\s*me\s*talk)\b/i,
  /\b(not\s*talking\s*to\s*you|not\s*you|aap\s*se\s*nahi|aapse\s*nahi|tum\s*se\s*baat\s*nahi|aap\s*se\s*baat\s*nahi)\b/i,
  /\bmain\s+(?:baat\s+karta|baat\s+kar\s+raha|call\s+par)\b/i,
  /(?:چپ\s*کرو|چپ\s*رہو|چپ|رکو|رک\s*جاؤ|بس\s*کرو|بس|ایک\s*منٹ|ابھی\s*نہیں|بعد\s*میں|آپ\s*سے\s*نہیں)/,
];

const RESUME_CUES_RE = /\b(resume|start|wapas|aao|suno|sunain|suniye|hello|hi|salesman|assistant|جی\s*سنو|واپس|شروع)\b/i;

const NON_STOP_FINAL_INTENT_RE =
  /\b(?:yehi|yahi|chahiye|order|book|checkout|itna\s+hi|final|aur\s+kuch|bas\s+kar\s*do|mera\s+order)\b/i;

/**
 * Meaning-based stop detection: catches any phrasing where the customer
 * asks the agent to wait, pause, or stay quiet (not just single exact words),
 * while NEVER hijacking checkout/order finalization phrases like "nahi bas yehi chahiye".
 */
export function isSemanticStopCommand(text: string): boolean {
  const clean = (text || "").trim();
  if (!clean) return false;
  if (NON_STOP_FINAL_INTENT_RE.test(clean)) return false;
  return STOP_INTENT_PATTERNS.some((re) => re.test(clean));
}

/**
 * While in Stop/Paused mode, only resume when the customer calls the agent
 * by name (or explicit wake/resume cue) — never on random background speech.
 */
export function isWakeOrResumeCommand(text: string, salesmanName: string): boolean {
  const clean = (text || "").trim();
  if (!clean) return false;
  if (isSemanticStopCommand(clean)) return false;
  const name = (salesmanName || "").trim();
  if (name.length >= 2) {
    const escaped = name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    if (new RegExp(`\\b${escaped}\\b`, "i").test(clean)) {
      return true;
    }
    const lowerName = name.toLowerCase();
    // Phonetic English & Urdu-script STT variants for common salesman names (e.g. "Ahamd" / "Ahmad" / "احمد")
    if (/^ah[au]?m[ae]?d$/.test(lowerName)) {
      if (/\bah[au]?m[ae]?d\b/i.test(clean) || /(?:احمد|أحمد|اہمد|امحد)/.test(clean)) {
        return true;
      }
    }
    // Generic Urdu-script fallback substring check (word boundaries don't match Arabic script)
    if (clean.includes(name)) {
      return true;
    }
  }
  return RESUME_CUES_RE.test(clean);
}
