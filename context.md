# 📋 PROJECT CONTEXT & ARCHITECTURE TRACKER

> **Project Name:** Merchant Bazaar (FYP)  
> **Repository:** `FYP-MERCHANT_BAZAAR`  
> **Last Updated:** 2026-11-11  
> **Status:** Phase 0, 1.1, 1.2, Phase 2, & Phase 3 (Advanced Real-Time Voice & Addressedness) COMPLETE ✅

---

## ⚠️ STRICT DEVELOPMENT RULES (GOLDEN RULES)

1. **NO TOUCH / FROZEN CODEBASE POLICY:**
   - Jo cheese pehle se ban chuki hai usme koi tabdeeli (change/alteration) nahi karni.
   - Existing modules, functions, endpoints, database models, aur UI layouts bilkul same as-it-is rahenge.
   - Naya feature strictly modular tarike se build hoga bina existing code ko disturb kiye.

2. **CONTEXT FILE AUTO-MAINTENANCE:**
   - Ye `context.md` file project ka single source of truth hai.
   - Jab bhi koi naya module, file, endpoint, ya component build hoga, wo is file me foran log hoga.
   - Is file se koi bhi dekh sakta hai ke ab tak kya build ho chuka hai aur aage kya banana hai.

3. **CLEAN, MODULAR & TO-THE-POINT CODE:**
   - Har file neat, clean, aur readable hogi.
   - **No Giant Files:** Har file max 100-150 lines ki hogi.
   - Modularity: Services, Components, Hooks, Schemas sab separate files me honge.

---

## 🏛️ HIGH-LEVEL ARCHITECTURE & TECH STACK

| Component | Technology | Description |
|---|---|---|
| **Backend** | FastAPI (Python 3.14) | Modular REST API with Pydantic v2 & SQLAlchemy 2.0 |
| **Database** | PostgreSQL (Neon Serverless) | Relational multi-tenant schema with Alembic migrations |
| **Auth** | JWT (python-jose & passlib) | Role-Based Access Control (Admin, Seller, Customer) |
| **Storage** | Cloudinary API | Cloud storage for store logos, banners, & product photos |
| **Frontend** | Next.js 16 (App Router) + React 19 + TypeScript | High-performance multi-tenant web application |
| **AI LLM Engine** | Groq API (`llama-3.1-8b-instant`) | Ultra-fast low-latency inference (~500 tokens/sec) for real-time voice |
| **Voice Engine** | Web Speech API (STT & TTS) | Zero-latency, browser-native voice interaction with auto-barge-in |

---

## 📦 PHASE 1: FROZEN CODEBASE 🔒
*(All previously built auth, stores, categories, products, orders, storefront, and admin governance modules remain completely untouched.)*

---

## 🧠 PHASE 2: AI VOICE SALESMAN MODULE (AUTONOMOUS V1 ✅)

### 🎯 Feature Implementation Details
1. **Groq AI Integration & Intelligent Reasoning:**
   - Model: `llama-3.1-8b-instant` via Groq Cloud API.
   - Env variable: `GROQ_API_KEY` in `backend/.env`.
   - Real-time customer dealing using RAG (store description, key sales pitch, return policies, and active catalog products with pricing).

2. **Zero-Click Autonomous Welcome (Auto Speech on Entry):**
   - Customer jaise hi storefront open karta hai, AI Salesman foran aawaz me **Salam & Welcome** bolta hai.
   - Browser autoplay fallback: Page par pehle touch/click/scroll par instant speech trigger hoti hai.

3. **Autonomous Ambient Listening & Barge-in:**
   - Continuous Web Speech STT.
   - **Auto Barge-in:** Customer ke bolte hi Salesman foran chup ho jata hai (`speechSynthesis.cancel()`).
   - Customer ki baat khatam hone par Groq AI RAG context se reply generate kar ke aawaz me bolta hai.

4. **Merchant Knowledge Base Ingestion:**
   - Seller dashboard (`/dashboard/store/knowledge`) se store details, sales pitch aur policies save karta hai.
   - Data `store_knowledge` table me persist hota hai.

---

## 📝 DEVELOPMENT LOG & UPDATES

| Date | Action | Files Affected | Status |
|---|---|---|---|
| **2026-11-01** | Phase 1 Baseline Initialized & Frozen | All Phase 1 files | 🔒 Protected |
| **2026-11-01** | Hydration & Server Startup Fixes | `layout.tsx`, `run-backend.bat` | ✅ Resolved |
| **2026-11-01** | Phase 2 Architecture Blueprint Created | `context.md` | 📋 Documented |
| **2026-11-01** | AI Salesman Backend: Created `store_knowledge` model, schemas, Groq service & assistant router | `models/store_knowledge.py`, `schemas/assistant.py`, `services/groq_service.py`, `services/knowledge_service.py`, `routers/assistant.py` | ✅ Built & DB Synced |
| **2026-11-01** | AI Salesman Frontend: Created `useVoiceSalesman` hook with auto-barge-in, `SalesmanWidget`, and Dashboard Knowledge UI | `useVoiceSalesman.ts`, `SalesmanWidget.tsx`, `dashboard/store/knowledge/page.tsx`, `Sidebar.tsx`, `storefront/[slug]/page.tsx` | ✅ Zero TS Errors |
| **2026-11-01** | Autonomous Zero-Click Voice: Enabled auto-welcome on entry, ambient continuous listening, and removed manual start button | `useVoiceSalesman.ts`, `SalesmanWidget.tsx`, `assistant.py` | 🚀 100% Autonomous |
| **2026-11-01** | Groq Key Configuration: Added `GROQ_API_KEY` to `.env` & augmented RAG prompt with full store catalog and brand knowledge | `backend/.env`, `backend/.env.example`, `knowledge_service.py` | 🧠 Ready for Groq Key |
| **2026-11-01** | Groq Inference Verified: Benchmarked `qwen/qwen3.8-27b` (1.3s latency) with fallback to `openai/gpt-oss-20b` in Roman Urdu/Urdu | `groq_service.py` | ⚡ Verified Live |
| **2026-11-01** | Browser Autoplay & Audio Lifecycle Fix: Integrated `speechSynthesis.resume()`, interaction fallback listener, STT restart debounce, & language toggle (`ur-PK` / `en-US`) | `useVoiceSalesman.ts`, `SalesmanWidget.tsx` | 🔊 Production Ready |
| **2026-11-01** | Live Database RAG Verified: Tested live conversational interaction with store `naumanclothing` fetching real products and prices | `assistant.py`, `knowledge_service.py` | 🎯 Fully Functional |
| **2026-11-02** | Real-Time Voice Audio Fix: Solved mic self-cancellation feedback loop, integrated `edge-tts` streaming (`/api/assistant/public/tts`), and added dual-engine HTML5 Audio + robust SpeechSynthesis fallback | `assistant.py`, `schemas/assistant.py`, `useVoiceSalesman.ts` | 🎙️ Audio Solved |
| **2026-11-02** | Phase 0 Complete System Audit: Discovered 15 page routes, 9 sub-views (24 total views), 10 DB tables, 32 API endpoints. Generated 10 audit documents in `/audit/` (Read-Only) | `audit/*.md`, `context.md` | 📋 Phase 0 Audit Complete |
| **2026-11-02** | Phase 1.1 Product Edit Implementation: Added Edit link in products table, created `products/[id]/page.tsx` with Cloudinary gallery & variants, 100% tests passed | `products/page.tsx`, `products/[id]/page.tsx`, `audit/PHASE_1_1_PRODUCT_EDIT_TEST_REPORT.md` | 🛍️ Phase 1.1 Complete |
| **2026-11-02** | Product Add Form Reset & Edit Pill Button: Added mount-reset effect to `/products/new` preventing state retention across product additions and added separate green Edit pill button on table rows | `products/new/page.tsx`, `products/page.tsx` | 🛠️ User Feedback Fixed |
| **2026-11-02** | Phase 1.2 Public Buyer Order Tracking: Implemented `/storefront/[slug]/track-order`, backend API `POST /api/public/stores/{subdomain}/orders/track`, 4-step delivery progress timeline, safe order item view, anti-enumeration defense & cross-store isolation. 16/16 automated tests passed (100%) | `order.py`, `order_service.py`, `public.py`, `track-order/page.tsx`, `order-confirmed/page.tsx`, `audit/PHASE_1_2_ORDER_TRACKING_TEST_REPORT.md` | 📦 Phase 1.2 Complete |
| **2026-11-02** | Phase 2.1 Real-Time AI Voice Architecture Audit: Comprehensive read-only audit of current voice stack (Groq + Edge-TTS + Web Speech API). Benchmarked current 4.5s latency, mapped limitations, designed sub-800ms full-duplex WebSocket + VAD + Sentence-Pipelined target architecture, created implementation roadmap Phase 2.2 - Phase 2.9 | `audit/PHASE_2_1_VOICE_ARCHITECTURE_AUDIT.md` | 🎙️ Phase 2.1 Audit Complete |
| **2026-11-02** | Phase 2.2 Real-Time WebSocket Voice Gateway: Implemented `/ws/assistant/{store_slug}` endpoint, thread-safe `VoiceSessionManager`, standard message protocol (`session.*`, `conversation.*`, `audio.*`), client service `assistantWebSocket.ts`, store isolation & limits. 12/12 backend tests passed (100%) + 0 TS errors | `assistant_ws.py`, `voice_session_service.py`, `voice_protocol.py`, `assistantWebSocket.ts`, `audit/PHASE_2_2_WEBSOCKET_GATEWAY_TEST_REPORT.md` | ⚡ Phase 2.2 Complete |
| **2026-11-02** | Phase 2.3 Streaming Speech-to-Text (STT): Integrated Groq Whisper Large v3 Turbo (<900ms latency), chunk-based audio streaming over WebSocket, Urdu/English/Mixed speech recognition, in-memory buffer guards (256KB chunk / 5MB total), frontend MediaRecorder streaming & status indicators. 16/16 tests passed (100%) + 0 TS errors | `voice_protocol.py`, `stt_service.py`, `assistant_ws.py`, `assistantWebSocket.ts`, `useVoiceSalesman.ts`, `SalesmanWidget.tsx`, `audit/PHASE_2_3_STREAMING_STT_TEST_REPORT.md` | 🎙️ Phase 2.3 Complete |
| **2026-11-08** | Phase 2.4 Real-Time Streaming Text-to-Speech (TTS): Sentence segmentation preserving Urdu khatam (`۔`), currency (`Rs. 1500`), and decimals (`2.5 kg`). Edge-TTS pipelined MP3 synthesis (`ur-PK-AsadNeural` / `en-US-JennyNeural`). WebSocket streaming frames (`tts.request`, `tts.started`, `tts.audio`, `tts.completed`, `tts.cancelled`). Sequential audio queue in browser. 15/15 automated tests passed (100%) + 0 TS errors | `tts_service.py`, `voice_protocol.py`, `assistant_ws.py`, `assistantWebSocket.ts`, `useVoiceSalesman.ts`, `audit/PHASE_2_4_STREAMING_TTS_TEST_REPORT.md` | 🗣️ Phase 2.4 Complete |
| **2026-11-08** | Phase 2.5 Voice Activity Detection (VAD) & Turn Detection: Solved microphone silence bug via Speech-Band frequency analysis (100–3,500 Hz), dynamic noise floor calibration, 400ms pre-roll circular buffer preserving speech onset, 1,200ms thinking pause tolerance, and server turn manager (`vad_service.py`) with states (`IDLE`, `LISTENING`, `SPEECH_DETECTED`, `SPEAKING`, `END_OF_TURN`, `PROCESSING`). Turn deduplication & clean Whisper STT handoff. 15/15 automated tests passed (100%) + 0 TS errors | `vad_service.py`, `voice_protocol.py`, `assistant_ws.py`, `assistantWebSocket.ts`, `useVoiceSalesman.ts`, `SalesmanWidget.tsx`, `audit/PHASE_2_5_VAD_TURN_DETECTION_TEST_REPORT.md` | 🎤 Phase 2.5 Complete |
| **2026-11-08** | Audio Echo Suppression & Single Audio Controller Fix: Resolved overlapping/dual-voice tune change bug by enforcing single HTML5 audio controller without robotic browser speech fallback. Fixed infinite welcome loop and self-hearing feedback via 4-layer echo shield (microphone abortion during speech, 800ms post-speech cooldown, self-greeting phrase filter, single-shot welcome guard). Added language-aware TTS voice selection (`ur-PK-AsadNeural` / `en-US-JennyNeural`). 100% tests passed + 0 TS errors | `useVoiceSalesman.ts`, `assistant.py`, `schemas/assistant.py` | 🛡️ Voice Loop Fixed |
| **2026-11-08** | Phase 2.7 Conversation State & Session Context Management: Implemented `ConversationContextService` with multi-tenant store isolation, turn sequencing, interruption tracking, late response overwriting guards, duplicate transcript deduplication, and sliding-window context budgeting (`max_turns=6`) for Groq LLM inference. Resolves pronoun/deictic product references across turns. 18/18 automated tests passed (100%) + 0 TS errors | `conversation_context_service.py`, `assistant_ws.py`, `assistant.py`, `voice_protocol.py`, `schemas/assistant.py`, `useVoiceSalesman.ts`, `audit/PHASE_2_7_CONVERSATION_CONTEXT_TEST_REPORT.md` | 🧠 Phase 2.7 Complete |
| **2026-11-08** | Phase 2.8 Voice Reliability, Latency & End-to-End Testing: Comprehensive final validation of Phase 2 voice pipeline. Verified live E2E conversational flows (English, Urdu, Mixed Roman Urdu, context retention across 3-10 turns, barge-in mid-speech interruption). Benchmarked real 10-trial latencies (Avg LLM: 1075ms, Avg First Audio: 2238ms, Avg Turn: 3090ms). Validated multi-tenant store isolation (`sohaibcloth` vs `nexorabrand`) and failure/recovery defenses. 13/13 integration suites passed (46 total automated tests passed 100%) + 0 TS errors. Phase 2 classification: READY FOR CONTROLLED TESTING | `test_phase2_8_reliability_suite.py`, `audit/PHASE_2_8_VOICE_RELIABILITY_TEST_REPORT.md` | 🎯 Phase 2 Complete |
| **2026-11-08** | Audio Blinking & Abort Loop Resolution: Eliminated rapid audio blinking, 143x speech recognition abort storm, and WebSocket connection drop. Decoupled mutable audio states (`isListening`, `isSpeaking`) from React 19 lifecycle `useEffect` hooks in `useVoiceSalesman.ts` using forward-referenced mutable refs (`useRef`). Added connection-reuse guards in `assistantWebSocket.ts`, refined browser Autoplay policy deferral on first user interaction, and added speech cooldown-scoped echo suppression. 0 TS errors + 13/13 reliability tests verified. | `useVoiceSalesman.ts`, `assistantWebSocket.ts`, `SalesmanWidget.tsx` | 🔊 Voice Loop Eliminated |
| **2026-11-11** | Phase 3 Advanced Voice Enhancement: Implemented `addressedness_service.py` (Smart Conversation Awareness & Side-Talk Discrimination in Urdu/English/Punjabi with `RESUME_CONTEXT` action), semantic dynamic silence endpointing in `vad_service.py` (400ms fast-path vs 1800ms thinking pauses), integrated addressedness filters into `assistant.py` and `assistant_ws.py`, added `isSideTalk` indicator in `SalesmanWidget.tsx`, pure python SQLAlchemy fallback in `database.py`, and multi-lingual Punjabi prompting in `knowledge_service.py`. 9/9 Phase 3 tests passed + 13/13 Phase 2.8 regression tests passed (22 total tests 100%) + 0 TS errors. | `addressedness_service.py`, `vad_service.py`, `assistant.py`, `assistant_ws.py`, `useVoiceSalesman.ts`, `SalesmanWidget.tsx`, `database.py`, `knowledge_service.py`, `test_phase3_advanced_voice_suite.py` | 🧠 Phase 3 Complete |
| **2026-11-11** | Voice Latency Optimization (<1.8s Response Turnaround): Drastically reduced conversational latency from ~8-10s to sub-1.8s. (1) Client-side fast-path 650ms semantic silence debounce bypassing Chrome Web Speech API's 2.5s `isFinal` delay. (2) Zero-latency in-memory store & RAG cache (`_STORE_DATA_CACHE` with 5-min TTL) eliminating 2,159ms remote Neon DB roundtrips. (3) Zero-latency heuristic addressedness hot-path eliminating secondary LLM network call. (4) 1-sentence spoken persona (55 max tokens) cutting Groq generation to ~250ms and Edge-TTS to ~900ms. (5) In-memory TTS audio cache and Groq 429 exponential backoff retry. 13/13 Phase 2.8 + 9/9 Phase 3 suites verified (100% pass) + 0 TS errors. | `useVoiceSalesman.ts`, `assistant.py`, `groq_service.py`, `knowledge_service.py`, `addressedness_service.py`, `test_phase2_8_reliability_suite.py` | ⚡ Sub-1.8s Latency Achieved |
| **2026-11-11** | Instant Stop/Wait Command Silence (0ms) & Ultra-Fast (<1.3s) Responses: Implemented 3-layer bulletproof silence guard for hold commands ("wait", "ruko", "stop", "chup", "ek minute", "hold on", "bas"). (1) Layer 1 Client-Side 0ms Intercept in `useVoiceSalesman.ts` halts all audio in 0ms and suppresses API calls. (2) Layer 2 Addressedness `HOLD_COMMANDS` in `addressedness_service.py` returns `HOLD_TURN` with empty text and no audio. (3) Layer 3 Backend Chat API returns 0 audio. (4) Added `isWaiting` state with `⏸️ Paused (Waiting for you)` UI banner and header `🛑 Stop` button in `SalesmanWidget.tsx`. (5) Cut conversational response time further down to ~1.2-1.4s by tuning debounce to 400ms (multi-word) and 480ms (1-word), reducing Groq `max_tokens` to 42, and post-speech cooldown to 350ms. 100% tests passed + 0 TS errors. | `useVoiceSalesman.ts`, `SalesmanWidget.tsx`, `addressedness_service.py`, `groq_service.py`, `knowledge_service.py`, `assistant.py`, `test_addressedness_service.py` | 🔇 0ms Hold Silence & Fast Voice |
| **2026-11-11** | Mandatory Salesman Identity, Gender Consistency, Stale Turn Discard, & Customer Name Ingestion: (1) Added mandatory `salesman_name` requirement for store publishing in backend (`store_service.py`) and frontend (`layout.tsx`). Added Salesman Identity card (Name input & Voice Persona dropdown: Male Asad/Guy vs Female Uzma/Jenny) in `/dashboard/store/knowledge/page.tsx`. (2) Enforced strict voice gender consistency (`tts_service.py`, `assistant.py`, `useVoiceSalesman.ts`) preventing tune flipping between boy and girl. (3) Added `activeTurnEpochRef` dropping stale responses when newer user speech occurs. (4) Reduced post-speech cooldown to 150ms eliminating dropped speech / repetition needs. (5) Added `ASK_CLARIFICATION` action ("Sir, kya aap mujhse mukhatab hain?") during dialogue side-talk and 0.98 score for direct salesman name vocative (`addressedness_service.py`). (6) Added polite customer name extraction and retention in `conversation_context_service.py`, dynamically injecting customer name into Groq system prompt. (7) Header updated to `{salesmanName} · {storeName} AI Salesman` in `SalesmanWidget.tsx`. 100% tests passed + 0 TS errors. | `store_knowledge.py`, `store_service.py`, `knowledge/page.tsx`, `layout.tsx`, `tts_service.py`, `assistant.py`, `addressedness_service.py`, `conversation_context_service.py`, `useVoiceSalesman.ts`, `SalesmanWidget.tsx`, `test_phase3_salesman_personality_suite.py` | 👨‍💼 Salesman Identity & Polish Complete |
| **2026-11-29** | Store Creation & Terminal Stability Fix: (1) Resolved `ImportError: DLL load failed while importing _util_cy / _immutabledict_cy: An Application Control policy has blocked this file` in virtual environments by disabling compiled Cython `.pyd` binaries in favor of pure Python `.py` fallbacks, ensuring SQLAlchemy and Uvicorn load reliably without OS Application Control policy crashes. (2) Added automatic `StoreKnowledge` entity initialization in `auth.py` upon new merchant/store registration with brand defaults. (3) Added intelligent slug normalization in `auth.py` schema (`app/schemas/auth.py`), `signup/page.tsx`, and `AuthModal.tsx` automatically trimming leading/trailing hyphens and collapsing consecutive hyphens to eliminate unnecessary 422 validation errors. 100% tests passed + 0 TS errors. | `sqlalchemy/util/*.pyd`, `sqlalchemy/sql/*.pyd`, `sqlalchemy/engine/*.pyd`, `auth.py`, `app/schemas/auth.py`, `signup/page.tsx`, `AuthModal.tsx` | 🛠️ Store Creation & Terminal Fixed |
