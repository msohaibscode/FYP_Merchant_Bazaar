# 🎙️ AI & VOICE READINESS AUDIT — MERCHANT BAZAAR

> **Focus Area:** Real-Time AI Voice Salesman, Conversational RAG, STT, TTS, and Tool Calling  
> **Status:** Audited (Read-Only)  

---

## 1. Current AI & Voice Architecture (What Exists)

```mermaid
flowchart LR
    Buyer["Buyer Speaks into Mic"] --> STT["Web Speech Recognition (ur-PK / en-US)"]
    STT --> RAG["Knowledge Service (Catalog + Store Policies)"]
    RAG --> Groq["Groq API (Qwen 3.8 27B) (~1.3s)"]
    Groq --> TTS["Neural TTS Stream (/api/assistant/public/tts)"]
    TTS --> Audio["HTML5 Audio Playback (Pakistani Urdu AsadNeural)"]
    Audio --> BuyerHear["Buyer Hears Natural Speech"]
```

### Current Implemented Capabilities:
1. **Low-Latency LLM Inference:**
   - Groq API configured with `qwen/qwen3.8-27b` (primary) and `openai/gpt-oss-20b` (fallback).
   - Strict token budgeting (max 120 tokens, 4-turn sliding window) yielding ~1.3s response times.
2. **Pakistani Urdu Neural Voice Engine:**
   - Server-side `edge-tts` streaming MP3 audio endpoint (`/api/assistant/public/tts`) using Microsoft Azure's native `ur-PK-AsadNeural`.
   - Browser `SpeechSynthesis` secondary fallback with garbage collection protection.
3. **Store Knowledge Base & RAG:**
   - `store_knowledge` table storing business description, sales pitch, and return policy.
   - Document ingestion service (`pdf_service.py`) supporting PDF and TXT file parsing via `pypdf`.
   - Dynamic prompt injection combining store knowledge with live active products and exact prices.
4. **Autonomous Welcome & Acoustic Echo Loop Prevention:**
   - Auto-welcome on storefront entry with browser autoplay unlock listener.
   - Smart mic suspension during AI speech playback to prevent self-interruption on laptop speakers.

---

## 2. Gap Analysis for ChatGPT Voice-Level Experience

| Voice AI Capability | Current Status | Current Implementation | Target Next-Phase Architecture |
|---|---|---|---|
| **Audio Transport** | `PARTIALLY_COMPLETED` | HTTP REST endpoints (`/chat` & `/tts`) | Full-Duplex WebSockets (`/api/assistant/ws/{subdomain}`) or WebRTC |
| **Speech-to-Text (STT)** | `PARTIALLY_COMPLETED` | Browser Web Speech API (`ur-PK`, `en-US`) | Streaming Whisper API (`whisper-large-v3-turbo` on Groq) or Deepgram Nova-3 |
| **Voice Activity Detection** | `PARTIALLY_COMPLETED` | Browser `onsoundstart` event | Client/Server WebRTC VAD (Silero VAD) with energy thresholding |
| **Turn Detection** | `PARTIALLY_COMPLETED` | Browser recognition finalization | Intelligent silence endpointing (400-600ms silence detection) |
| **Barge-in / Interruption** | `COMPLETED` | Audio pause on customer speech detection | Immediate server audio queue flush on WebSocket barge-in signal |
| **Tool Calling / Function Calling** | `NOT_IMPLEMENTED` | Dialogue only | LLM tool calling schema: `add_to_cart()`, `search_products()`, `apply_discount()` |
| **Dynamic Product Cards** | `NOT_IMPLEMENTED` | Text subtitles only | Widget UI rendering interactive product pills/cards during recommendation |
| **Voice Cart Synchronization** | `NOT_IMPLEMENTED` | Manual cart interaction | Real-time event bridge syncing AI actions to `CartContext` |

---

## 3. Evaluation of Selected Models

1. **LLM (`qwen/qwen3.8-27b` on Groq):**
   - Benchmarked latency: **1.3s**.
   - Pakistani Roman Urdu fluency: High (uses authentic cultural phrasing like *"Walaikum Assalam bhai! Khush aamdeed... Kaisi lagti hai?"*).
   - Cost: Ultra-low token budget (max 120 tokens per turn).
2. **TTS (`ur-PK-AsadNeural` on Edge-TTS):**
   - Naturalness: Exceptional human-sounding Pakistani Urdu pronunciation.
   - Cost: Free cloud neural service; streaming chunk delivery eliminates wait times.
3. **STT (`whisper-large-v3-turbo` on Groq Cloud):**
   - Available on the existing Groq key; benchmarked ready for streaming audio buffer ingestion in future phases.

