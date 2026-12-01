# Phase 2.2 — Real-Time WebSocket Voice Gateway Test Report

**Project:** Merchant Bazaar — Multi-Tenant E-Commerce Platform with Real-Time AI Voice Salesman  
**Component:** Real-Time WebSocket Voice Gateway & Session Management  
**Status:** **100% Passed (12 / 12 Backend Tests + TypeScript Frontend Compilation Clean)**  
**Date:** November 2, 2026  

---

## 1. Executive Summary

Phase 2.2 establishes the bidirectional, real-time communication foundation for the storefront AI Salesman. It replaces the previous high-latency HTTP REST turn polling (`POST /chat`) with a persistent, low-overhead **FastAPI WebSocket Gateway** (`/ws/assistant/{store_slug}`) and an in-memory, thread-safe **Voice Session Manager**.

This gateway enables future streaming STT, streaming LLM token delivery, sentence-pipelined TTS synthesis, client-side VAD, and instant barge-in task cancellation (Phases 2.3 – 2.6) without introducing external infrastructure overhead (such as Redis) or altering existing checkout and store functionality.

---

## 2. Files Created & Modified

| File Path | Action | Role / Purpose |
|:---|:---:|:---|
| `backend/app/schemas/voice_protocol.py` | **Created** | Pydantic v2 schemas for client and server message envelopes (`type`, `session_id`, `request_id`, `timestamp`, `data`). |
| `backend/app/services/voice_session_service.py` | **Created** | In-memory, thread-safe `VoiceSessionManager` and `VoiceSession` model enforcing store-level isolation and connection limits. |
| `backend/app/routers/assistant_ws.py` | **Created** | FastAPI WebSocket route handler (`/ws/assistant/{store_slug}`) with store validation, session lifecycle, and message routing. |
| `backend/app/main.py` | **Modified** | Registered `assistant_ws.router` under `prefix="/ws"` (`/ws/assistant/{store_slug}`). |
| `frontend/src/services/assistantWebSocket.ts` | **Created** | Production-ready TypeScript WebSocket client with automatic exponential backoff reconnection, 30s heartbeats, and lifecycle cleanup. |

---

## 3. WebSocket Message Protocol

### 3.1 Standard Message Envelope
All frames exchanged over the gateway adhere to a standard JSON envelope:
```json
{
  "type": "<event_type>",
  "session_id": "84ab6b8a-bb75-45bc-a25d-1fbcc857f5fa",
  "request_id": "req-12345",
  "timestamp": 1730534500.123,
  "data": {}
}
```

### 3.2 Supported Event Types

| Direction | Event Type | Description |
|:---|:---|:---|
| **Client &rarr; Server** | `session.start` | Explicitly requests voice session start with optional user preferences. |
| **Client &rarr; Server** | `session.ping` | Client heartbeat keep-alive frame (with echo payload). |
| **Client &rarr; Server** | `session.end` | Gracefully closes the voice session and triggers cleanup. |
| **Client &rarr; Server** | `conversation.text` | Transcribed speech or user text input. |
| **Client &rarr; Server** | `audio.start` | Informs the gateway that binary audio streaming is beginning. |
| **Client &rarr; Server** | `audio.stop` | Informs the gateway that binary audio streaming has stopped. |
| **Server &rarr; Client** | `session.ready` | Dispatched immediately after connection; includes `session_id`, `store_slug`, and capabilities. |
| **Server &rarr; Client** | `session.pong` | Responds to client ping with matching `request_id` and echo payload. |
| **Server &rarr; Client** | `session.error` | Dispatched when validation fails, payload is malformed, or limits are exceeded. |
| **Server &rarr; Client** | `conversation.ack` | Acknowledges receipt of conversation text. |
| **Server &rarr; Client** | `audio.ack` | Acknowledges audio stream lifecycle state. |
| **Server &rarr; Client** | `session.closed` | Confirms session termination prior to socket disconnect. |

---

## 4. Connection Lifecycle

```mermaid
sequenceDiagram
    autonumber
    actor Client as Storefront Browser (Next.js)
    participant Gateway as FastAPI WS Gateway (/ws/assistant/{slug})
    participant DB as Neon PostgreSQL
    participant Mgr as VoiceSessionManager (In-Memory)

    Client->>Gateway: Connect WebSocket: wss://host/ws/assistant/{slug}
    Gateway->>DB: Query Store (slug == {slug} AND status == 'published')
    alt Store Not Found or Draft
        DB-->>Gateway: None
        Gateway-->>Client: session.error ("Storefront not found or unpublished")
        Gateway-->>Client: Close (Code 4404)
    else Store Valid & Published
        DB-->>Gateway: Store Record
        Gateway->>Mgr: create_session(store_id, slug, name, ws)
        Mgr-->>Gateway: VoiceSession (session_id)
        Gateway-->>Client: session.ready (session_id, store_name, correlation_id)
        
        Note over Client,Gateway: Active Voice Session
        loop Heartbeat (Every 30s)
            Client->>Gateway: session.ping (request_id, echo)
            Gateway-->>Client: session.pong (request_id, echo)
        end

        Client->>Gateway: conversation.text / audio.start / audio.stop
        Gateway-->>Client: conversation.ack / audio.ack

        Note over Client,Gateway: Session Termination
        Client->>Gateway: session.end OR Socket Disconnect
        Gateway->>Mgr: remove_session(session_id)
        Mgr-->>Gateway: Cleanup complete
        Gateway-->>Client: session.closed
        Gateway-->>Client: Close (Code 1000)
    end
```

---

## 5. Security & Isolation Matrix

1. **Store-Level Session Isolation:**  
   The gateway establishes a hard binding between the WebSocket session and the database-verified `Store.id`. Even if a client sends a fake `store_id` inside a JSON message, the server strictly uses the session's internal `session.store_id`. Tested and verified in Test 11.
2. **Draft & Inactive Store Shield:**  
   Unpublished stores (`StoreStatus.DRAFT`) are rejected with `session.error` and closed with custom code `4404`. Tested and verified in Test 3.
3. **No External Secrets Exposed:**  
   No API keys (`GROQ_API_KEY`) or server credentials are transmitted in WebSocket envelopes or exposed to the frontend.
4. **Denial-of-Service (DoS) Protection:**  
   Per-store concurrency limits (`MAX_SESSIONS_PER_STORE = 50`) and global limits (`GLOBAL_MAX_SESSIONS = 500`) prevent runaway socket exhaustion. Tested and verified in Test 12.
5. **Memory Leak Prevention:**  
   The `VoiceSessionManager` automatically unregisters sessions upon `WebSocketDisconnect` or `session.end`, ensuring disconnected sockets do not retain heap memory. Tested and verified in Test 9.

---

## 6. Automated Test Results (100% Passed)

The automated test suite was executed against the live application and database:

| Test # | Test Name | Scenario / Criteria | Result | Notes |
|:---:|:---|:---|:---:|:---|
| **01** | Valid WebSocket Connection | Handshake on `/ws/assistant/{pub_slug}` | **PASS** | Received `session.ready` with valid UUID `session_id`. |
| **02** | Invalid Store Slug Rejection | Handshake on non-existent store slug | **PASS** | Received `session.error` with 404 detail and socket closed. |
| **03** | Unpublished Store Rejection | Handshake on store with `status == DRAFT` | **PASS** | Received `session.error` ("unpublished") and socket closed. |
| **04** | Ping / Pong Heartbeat Flow | Client sends `session.ping` with request ID | **PASS** | Received `session.pong` with matching request ID and echo. |
| **05** | Session Lifecycle (`start` & `end`) | Client sends `session.start` then `session.end` | **PASS** | Received `session.ready` ack followed by `session.closed`. |
| **06** | Conversation & Audio Acks | Client sends `conversation.text`, `audio.start`, `audio.stop` | **PASS** | Received `conversation.ack`, `audio.ack` for each lifecycle frame. |
| **07** | Malformed Payload Handling | Client sends non-JSON text frame | **PASS** | Received `session.error` ("Malformed message envelope"). |
| **08** | Unsupported Message Rejection | Client sends unrecognized event type | **PASS** | Received `session.error` ("Unsupported message type"). |
| **09** | Disconnect Session Cleanup | Client closes socket connection | **PASS** | Session registered before disconnect and purged after. |
| **10** | Concurrent Isolated Sessions | Two clients connect to same store simultaneously | **PASS** | Distinct session IDs assigned; active count incremented. |
| **11** | Cross-Store Isolation & Spoofing | Client passes spoofed `store_id` in message payload | **PASS** | Server ignored spoofed ID; bound strictly to store ID. |
| **12** | Store Connection Limit | Exceed configured store session limit | **PASS** | Second connection safely rejected with limit detail. |
| **TS** | Frontend TypeScript Check | `cd frontend && npx tsc --noEmit` | **PASS** | 0 compilation errors across all files. |

**Total Tests:** 12 backend + 1 frontend compilation  
**Passed:** 13 / 13 (100.0%)  
**Regressions:** 0 detected. Existing HTTP assistant endpoints and storefront remain fully operational.

---

## 7. Next Steps

With the WebSocket gateway and session manager fully verified, the foundation is ready for:
- **Phase 2.3:** Streaming STT Pipeline (continuous audio capture and streaming transcription over WebSocket).
- **Phase 2.4:** Streaming Speech Generation (streaming Groq tokens & sentence-pipelined Edge-TTS audio).

> [!IMPORTANT]
> **Strict Phase Gate:** In accordance with user rules, work has stopped following Phase 2.2 completion. Phase 2.3 will begin only after explicit user approval.

