import json
import base64
import logging
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status
from sqlalchemy import select
from app.database import SessionLocal
from app.models.store import Store, StoreStatus
from app.schemas.voice_protocol import (
    ClientMessageType,
    ServerMessageType,
    ClientMessage,
    ServerMessage,
)
from app.services.voice_session_service import voice_session_manager
from app.services.stt_service import stt_service
from app.services.tts_service import tts_service
from app.services.vad_service import vad_service, TurnState
from app.services.conversation_context_service import conversation_context_service
from app.services.addressedness_service import addressedness_service
from app.services.voice_order_service import voice_order_service
from app.services import knowledge_service, salesman_core

logger = logging.getLogger("assistant_ws")
router = APIRouter()


@router.websocket("/assistant/{store_slug}")
async def assistant_voice_websocket(websocket: WebSocket, store_slug: str):
    """
    Real-Time WebSocket Gateway for the Storefront AI Salesman.
    Endpoint: /ws/assistant/{store_slug}
    Supports audio streaming, audio chunk buffering, and Whisper transcription.
    """
    await websocket.accept()

    clean_slug = store_slug.lower().strip()

    # Step 1: Validate store & resolve SalesmanCore persona/mode against database
    db = SessionLocal()
    store = None
    persona = None
    voice_mode = "pipeline"
    try:
        store = db.scalar(
            select(Store).where(
                Store.slug == clean_slug,
                Store.status == StoreStatus.PUBLISHED,
            )
        )
        if store:
            knowledge = knowledge_service.get_or_create_knowledge(db, store.id)
            voice_mode = salesman_core.normalize_voice_mode(getattr(knowledge, "voice_mode", None))
            persona = salesman_core.resolve_salesman_persona(knowledge)
    finally:
        db.close()

    if not store:
        err_msg = ServerMessage(
            type=ServerMessageType.SESSION_ERROR,
            data={"detail": f"Storefront '{clean_slug}' not found or is currently unpublished."},
        )
        await websocket.send_json(err_msg.model_dump())
        await websocket.close(code=4404, reason="Store not found or unpublished")
        return

    if voice_mode == "elevenlabs":
        err_msg = ServerMessage(
            type=ServerMessageType.SESSION_ERROR,
            data={"detail": "Store is configured for ElevenLabs Realtime mode, not pipeline."},
        )
        await websocket.send_json(err_msg.model_dump())
        await websocket.close(code=4409, reason="Store configured for ElevenLabs mode")
        return

    default_ws_voice = persona.urdu_voice if persona else salesman_core.GENDER_PERSONA_TABLE["male"]["urdu_voice"]

    # Step 2: Establish isolated voice session
    session = None
    try:
        session = await voice_session_manager.create_session(
            store_id=store.id,
            store_slug=store.slug,
            store_name=store.name,
            websocket=websocket,
        )
    except ValueError as val_err:
        err_msg = ServerMessage(
            type=ServerMessageType.SESSION_ERROR,
            data={"detail": str(val_err)},
        )
        await websocket.send_json(err_msg.model_dump())
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Connection limit exceeded")
        return

    # Step 3: Initialize conversation context & dispatch session.ready greeting frame
    conversation_context_service.create_or_get_context(
        session_id=session.session_id,
        store_id=session.store_id,
        store_slug=session.store_slug,
    )

    ready_msg = ServerMessage(
        type=ServerMessageType.SESSION_READY,
        session_id=session.session_id,
        data={
            "store_slug": session.store_slug,
            "store_name": session.store_name,
            "correlation_id": session.correlation_id,
            "status": "ready",
            "supported_audio": ["audio/webm", "audio/wav", "audio/mpeg", "pcm_16000"],
            "stt_engine": "groq-whisper-large-v3-turbo",
        },
    )
    await websocket.send_json(ready_msg.model_dump())

    conv_started_msg = ServerMessage(
        type=ServerMessageType.CONVERSATION_STARTED,
        session_id=session.session_id,
        data={
            "store_slug": session.store_slug,
            "store_name": session.store_name,
            "max_turns": 6,
        },
    )
    await websocket.send_json(conv_started_msg.model_dump())

    # Step 4: Bidirectional message loop
    try:
        while True:
            ws_msg = await websocket.receive()

            # Handle connection close frames
            if ws_msg.get("type") == "websocket.disconnect":
                raise WebSocketDisconnect(code=ws_msg.get("code", 1000))

            voice_session_manager.touch_session(session.session_id)

            # --- CASE A: Binary audio frame ---
            if "bytes" in ws_msg and ws_msg["bytes"]:
                chunk_bytes = ws_msg["bytes"]
                try:
                    await vad_service.on_speech_ongoing(session.session_id, chunk_bytes=chunk_bytes)
                    append_info = await stt_service.append_audio_chunk(
                        session.session_id, chunk_bytes
                    )
                    await websocket.send_json(
                        ServerMessage(
                            type=ServerMessageType.AUDIO_ACCEPTED,
                            session_id=session.session_id,
                            data=append_info,
                        ).model_dump()
                    )
                except ValueError as ve:
                    await websocket.send_json(
                        ServerMessage(
                            type=ServerMessageType.TRANSCRIPT_ERROR,
                            session_id=session.session_id,
                            data={"detail": str(ve)},
                        ).model_dump()
                    )
                continue

            # --- CASE B: Text / JSON message frame ---
            if "text" in ws_msg and ws_msg["text"]:
                raw_text = ws_msg["text"]
                raw_payload = {}
                try:
                    raw_payload = json.loads(raw_text)
                    if not isinstance(raw_payload, dict):
                        raise ValueError("JSON payload must be an object.")
                    client_msg = ClientMessage.model_validate(raw_payload)
                except Exception as parse_err:
                    err_resp = ServerMessage(
                        type=ServerMessageType.SESSION_ERROR,
                        session_id=session.session_id,
                        request_id=raw_payload.get("request_id") if isinstance(raw_payload, dict) else None,
                        data={"detail": f"Malformed message envelope: {str(parse_err)}"},
                    )
                    await websocket.send_json(err_resp.model_dump())
                    continue

                req_id = client_msg.request_id

                # Route by message type
                if client_msg.type == ClientMessageType.SESSION_PING.value:
                    echo_val = (client_msg.data or {}).get("echo", "pong")
                    pong_msg = ServerMessage(
                        type=ServerMessageType.SESSION_PONG,
                        session_id=session.session_id,
                        request_id=req_id,
                        data={"echo": echo_val},
                    )
                    await websocket.send_json(pong_msg.model_dump())

                elif client_msg.type == ClientMessageType.SESSION_START.value:
                    start_ack = ServerMessage(
                        type=ServerMessageType.SESSION_READY,
                        session_id=session.session_id,
                        request_id=req_id,
                        data={"message": f"Session active for store '{session.store_name}'"},
                    )
                    await websocket.send_json(start_ack.model_dump())

                elif client_msg.type == ClientMessageType.SESSION_END.value:
                    closed_msg = ServerMessage(
                        type=ServerMessageType.SESSION_CLOSED,
                        session_id=session.session_id,
                        request_id=req_id,
                        data={"reason": "Client ended session."},
                    )
                    await websocket.send_json(closed_msg.model_dump())
                    break

                elif client_msg.type in [ClientMessageType.CONVERSATION_TEXT.value, ClientMessageType.CONVERSATION_USER_MESSAGE.value]:
                    text_content = (client_msg.data or {}).get("text", "").strip() or (client_msg.data or {}).get("content", "").strip()
                    user_msg_dict = None
                    if text_content:
                        user_msg = conversation_context_service.add_user_message(
                            session_id=session.session_id,
                            content=text_content,
                            store_slug=session.store_slug,
                        )
                        user_msg_dict = user_msg.to_dict()
                        await websocket.send_json(
                            ServerMessage(
                                type=ServerMessageType.CONVERSATION_USER_MESSAGE,
                                session_id=session.session_id,
                                request_id=req_id,
                                data=user_msg_dict,
                            ).model_dump()
                        )
                    conv_ack = ServerMessage(
                        type=ServerMessageType.CONVERSATION_ACK,
                        session_id=session.session_id,
                        request_id=req_id,
                        data={
                            "status": "received",
                            "text_length": len(text_content),
                            "message": user_msg_dict,
                            "notice": "Gateway received text.",
                        },
                    )
                    await websocket.send_json(conv_ack.model_dump())

                elif client_msg.type == ClientMessageType.CONVERSATION_INTERRUPT.value:
                    interrupted_msg = conversation_context_service.interrupt_assistant_message(
                        session_id=session.session_id,
                        partial_content=(client_msg.data or {}).get("partial_content"),
                        store_slug=session.store_slug,
                    )
                    await websocket.send_json(
                        ServerMessage(
                            type=ServerMessageType.CONVERSATION_TURN_INTERRUPTED,
                            session_id=session.session_id,
                            request_id=req_id,
                            data={
                                "message_id": interrupted_msg.message_id if interrupted_msg else None,
                                "status": "interrupted",
                            },
                        ).model_dump()
                    )

                elif client_msg.type == ClientMessageType.AUDIO_START.value:
                    audio_fmt = (client_msg.data or {}).get("format", "audio/webm")
                    await vad_service.start_listening(session.session_id, audio_format=audio_fmt)
                    start_res = await stt_service.start_audio_stream(
                        session.session_id, audio_format=audio_fmt
                    )
                    audio_ack = ServerMessage(
                        type=ServerMessageType.AUDIO_ACCEPTED,
                        session_id=session.session_id,
                        request_id=req_id,
                        data=start_res,
                    )
                    await websocket.send_json(audio_ack.model_dump())

                elif client_msg.type == ClientMessageType.AUDIO_CHUNK.value:
                    chunk_b64 = (client_msg.data or {}).get("chunk", "")
                    if not chunk_b64:
                        err_chunk = ServerMessage(
                            type=ServerMessageType.TRANSCRIPT_ERROR,
                            session_id=session.session_id,
                            request_id=req_id,
                            data={"detail": "Empty audio chunk received."},
                        )
                        await websocket.send_json(err_chunk.model_dump())
                        continue

                    try:
                        raw_chunk = base64.b64decode(chunk_b64)
                        await vad_service.on_speech_ongoing(session.session_id, chunk_bytes=raw_chunk)
                        append_res = await stt_service.append_audio_chunk(
                            session.session_id, raw_chunk
                        )
                        await websocket.send_json(
                            ServerMessage(
                                type=ServerMessageType.AUDIO_ACCEPTED,
                                session_id=session.session_id,
                                request_id=req_id,
                                data=append_res,
                            ).model_dump()
                        )
                    except ValueError as ve:
                        await websocket.send_json(
                            ServerMessage(
                                type=ServerMessageType.TRANSCRIPT_ERROR,
                                session_id=session.session_id,
                                request_id=req_id,
                                data={"detail": str(ve)},
                            ).model_dump()
                        )
                    except Exception as b64_err:
                        await websocket.send_json(
                            ServerMessage(
                                type=ServerMessageType.TRANSCRIPT_ERROR,
                                session_id=session.session_id,
                                request_id=req_id,
                                data={"detail": f"Base64 decoding failed: {str(b64_err)}"},
                            ).model_dump()
                        )

                elif client_msg.type == ClientMessageType.VAD_SPEECH_STARTED.value:
                    vad_start = await vad_service.on_speech_started(session.session_id)
                    await websocket.send_json(
                        ServerMessage(
                            type=ServerMessageType.TURN_STARTED,
                            session_id=session.session_id,
                            request_id=req_id,
                            data={
                                "turn_id": vad_start["turn_id"],
                                "state": vad_start["state"],
                                "notice": "Customer speech onset detected.",
                            },
                        ).model_dump()
                    )

                elif client_msg.type == ClientMessageType.VAD_SPEECH_ONGOING.value:
                    energy = (client_msg.data or {}).get("energy")
                    vad_ongoing = await vad_service.on_speech_ongoing(session.session_id, energy=energy)
                    if vad_ongoing.get("force_end"):
                        completed_turn = await vad_service.finalize_turn_manual(session.session_id)
                        if completed_turn:
                            await websocket.send_json(
                                ServerMessage(
                                    type=ServerMessageType.TURN_COMPLETED,
                                    session_id=session.session_id,
                                    request_id=req_id,
                                    data={
                                        "turn_id": completed_turn["turn_id"],
                                        "duration_ms": completed_turn["duration_ms"],
                                        "reason": "Max speech duration reached.",
                                    },
                                ).model_dump()
                            )

                elif client_msg.type == ClientMessageType.VAD_SPEECH_ENDED.value:
                    await vad_service.on_speech_ended(session.session_id)
                    completed_turn = await vad_service.check_turn_completion(session.session_id)
                    if completed_turn:
                        lang = (client_msg.data or {}).get("language", "ur")
                        prompt = (client_msg.data or {}).get("prompt")
                        await websocket.send_json(
                            ServerMessage(
                                type=ServerMessageType.TURN_COMPLETED,
                                session_id=session.session_id,
                                request_id=req_id,
                                data={
                                    "turn_id": completed_turn["turn_id"],
                                    "turn_number": completed_turn["turn_number"],
                                    "duration_ms": completed_turn["duration_ms"],
                                    "audio_bytes": completed_turn["audio_bytes"],
                                },
                            ).model_dump()
                        )
                        stt_res = await stt_service.transcribe_session_audio(
                            session.session_id,
                            prompt=prompt,
                            language=lang,
                        )
                        await vad_service.reset_turn_processing(session.session_id)
                        if stt_res.get("text"):
                            # Smart Addressedness Check: ignore side conversations
                            eval_res = await addressedness_service.evaluate_addressedness(
                                transcript=stt_res["text"],
                                store_name=session.store_name,
                                session_id=session.session_id,
                            )
                            if eval_res.action == "STAY_SILENT":
                                await websocket.send_json(
                                    ServerMessage(
                                        type="conversation.side_talk",
                                        session_id=session.session_id,
                                        request_id=req_id,
                                        data={
                                            "text": stt_res["text"],
                                            "reason": eval_res.reason,
                                            "notice": "Side-talk detected, AI staying silent.",
                                        },
                                    ).model_dump()
                                )
                                continue

                            if eval_res.action == "HOLD_TURN":
                                vad_service.set_dynamic_silence_threshold(session.session_id, 2000.0)
                                await websocket.send_json(
                                    ServerMessage(
                                        type="conversation.hold_turn",
                                        session_id=session.session_id,
                                        request_id=req_id,
                                        data={
                                            "partial_text": stt_res["text"],
                                            "notice": "Incomplete thought detected, waiting for customer...",
                                        },
                                    ).model_dump()
                                )
                                continue

                            turn_num = completed_turn.get("turn_number", 1)
                            user_msg = conversation_context_service.add_user_message(
                                session_id=session.session_id,
                                content=stt_res["text"],
                                turn_id=turn_num,
                                store_slug=session.store_slug,
                            )
                            await websocket.send_json(
                                ServerMessage(
                                    type=ServerMessageType.CONVERSATION_USER_MESSAGE,
                                    session_id=session.session_id,
                                    request_id=req_id,
                                    data=user_msg.to_dict(),
                                ).model_dump()
                            )
                            await websocket.send_json(
                                ServerMessage(
                                    type=ServerMessageType.TRANSCRIPT_FINAL,
                                    session_id=session.session_id,
                                    request_id=req_id,
                                    data={
                                        "text": stt_res["text"],
                                        "latency_ms": stt_res["latency_ms"],
                                        "turn_id": completed_turn["turn_id"],
                                    },
                                ).model_dump()
                            )

                elif client_msg.type == ClientMessageType.TURN_CANCELLED.value:
                    await vad_service.cancel_active_turn(session.session_id)
                    await stt_service.clear_session_buffer(session.session_id)
                    conversation_context_service.interrupt_assistant_message(
                        session_id=session.session_id,
                        store_slug=session.store_slug,
                    )
                    await websocket.send_json(
                        ServerMessage(
                            type=ServerMessageType.TURN_CANCELLED,
                            session_id=session.session_id,
                            request_id=req_id,
                            data={"message": "Speaking turn cancelled."},
                        ).model_dump()
                    )

                elif client_msg.type == ClientMessageType.AUDIO_STOP.value:
                    lang = (client_msg.data or {}).get("language")
                    prompt = (client_msg.data or {}).get("prompt")
                    completed_turn = await vad_service.finalize_turn_manual(session.session_id)
                    turn_id = completed_turn["turn_id"] if completed_turn else None
                    stt_res = await stt_service.transcribe_session_audio(
                        session.session_id,
                        prompt=prompt,
                        language=lang,
                    )
                    if completed_turn:
                        await vad_service.reset_turn_processing(session.session_id)

                    if stt_res.get("error"):
                        await websocket.send_json(
                            ServerMessage(
                                type=ServerMessageType.TRANSCRIPT_ERROR,
                                session_id=session.session_id,
                                request_id=req_id,
                                data={
                                    "detail": stt_res["error"],
                                    "latency_ms": stt_res.get("latency_ms", 0),
                                },
                            ).model_dump()
                        )
                    else:
                        if stt_res.get("text"):
                            # Smart Addressedness Check: ignore side conversations
                            eval_res = await addressedness_service.evaluate_addressedness(
                                transcript=stt_res["text"],
                                store_name=session.store_name,
                                session_id=session.session_id,
                            )
                            if eval_res.action == "STAY_SILENT":
                                await websocket.send_json(
                                    ServerMessage(
                                        type="conversation.side_talk",
                                        session_id=session.session_id,
                                        request_id=req_id,
                                        data={
                                            "text": stt_res["text"],
                                            "reason": eval_res.reason,
                                            "notice": "Side-talk detected, AI staying silent.",
                                        },
                                    ).model_dump()
                                )
                                continue

                            turn_num = completed_turn.get("turn_number", 1) if completed_turn else 1
                            user_msg = conversation_context_service.add_user_message(
                                session_id=session.session_id,
                                content=stt_res["text"],
                                turn_id=turn_num,
                                store_slug=session.store_slug,
                            )
                            await websocket.send_json(
                                ServerMessage(
                                    type=ServerMessageType.CONVERSATION_USER_MESSAGE,
                                    session_id=session.session_id,
                                    request_id=req_id,
                                    data=user_msg.to_dict(),
                                ).model_dump()
                            )
                        await websocket.send_json(
                            ServerMessage(
                                type=ServerMessageType.TRANSCRIPT_FINAL,
                                session_id=session.session_id,
                                request_id=req_id,
                                data={
                                    "text": stt_res["text"],
                                    "latency_ms": stt_res["latency_ms"],
                                    "model": stt_res.get("model_used"),
                                    "audio_bytes": stt_res.get("audio_bytes", 0),
                                    "turn_id": turn_id,
                                },
                            ).model_dump()
                        )

                elif client_msg.type == ClientMessageType.TTS_REQUEST.value:
                    tts_text = (client_msg.data or {}).get("text", "").strip()
                    tts_voice = (client_msg.data or {}).get("voice") or default_ws_voice

                    if not tts_text:
                        await websocket.send_json(
                            ServerMessage(
                                type=ServerMessageType.TTS_ERROR,
                                session_id=session.session_id,
                                request_id=req_id,
                                data={"detail": "Text cannot be empty for TTS request."},
                            ).model_dump()
                        )
                        continue

                    asst_msg = conversation_context_service.start_assistant_message(
                        session_id=session.session_id,
                        store_slug=session.store_slug,
                    )
                    cancel_token = await tts_service.register_cancel_token(session.session_id)
                    await websocket.send_json(
                        ServerMessage(
                            type=ServerMessageType.TTS_STARTED,
                            session_id=session.session_id,
                            request_id=req_id,
                            data={"voice": tts_voice, "text_length": len(tts_text)},
                        ).model_dump()
                    )

                    try:
                        was_cancelled = False
                        async for chunk in tts_service.generate_sentence_stream(
                            text=tts_text, voice=tts_voice, cancel_token=cancel_token
                        ):
                            if cancel_token.is_set():
                                was_cancelled = True
                                break

                            chunk_b64 = base64.b64encode(chunk["audio_bytes"]).decode("utf-8")
                            await websocket.send_json(
                                ServerMessage(
                                    type=ServerMessageType.TTS_AUDIO,
                                    session_id=session.session_id,
                                    request_id=req_id,
                                    data={
                                        "audio_chunk": chunk_b64,
                                        "audio_format": chunk["audio_format"],
                                        "sentence_index": chunk["sentence_index"],
                                        "total_sentences": chunk["total_sentences"],
                                        "sentence_text": chunk["sentence_text"],
                                        "is_final_sentence": chunk["is_final_sentence"],
                                        "latency_ms": chunk["latency_ms"],
                                        "elapsed_total_ms": chunk["elapsed_total_ms"],
                                    },
                                ).model_dump()
                            )

                        if was_cancelled or cancel_token.is_set():
                            conversation_context_service.interrupt_assistant_message(
                                session_id=session.session_id,
                                message_id=asst_msg.message_id,
                                store_slug=session.store_slug,
                            )
                            await websocket.send_json(
                                ServerMessage(
                                    type=ServerMessageType.TTS_CANCELLED,
                                    session_id=session.session_id,
                                    request_id=req_id,
                                    data={"reason": "TTS playback/synthesis cancelled."},
                                ).model_dump()
                            )
                        else:
                            conversation_context_service.complete_assistant_message(
                                session_id=session.session_id,
                                message_id=asst_msg.message_id,
                                content=tts_text,
                                store_slug=session.store_slug,
                            )
                            await websocket.send_json(
                                ServerMessage(
                                    type=ServerMessageType.TTS_COMPLETED,
                                    session_id=session.session_id,
                                    request_id=req_id,
                                    data={"status": "completed"},
                                ).model_dump()
                            )
                    except Exception as tts_err:
                        logger.error(f"[AssistantWS] TTS error: {tts_err}")
                        conversation_context_service.fail_assistant_message(
                            session_id=session.session_id,
                            message_id=asst_msg.message_id,
                            error_detail=str(tts_err),
                            store_slug=session.store_slug,
                        )
                        await websocket.send_json(
                            ServerMessage(
                                type=ServerMessageType.TTS_ERROR,
                                session_id=session.session_id,
                                request_id=req_id,
                                data={"detail": str(tts_err)},
                            ).model_dump()
                        )
                    finally:
                        await tts_service.clear_cancel_token(session.session_id)

                elif client_msg.type == ClientMessageType.TTS_CANCEL.value:
                    await tts_service.cancel_session_tts(session.session_id)
                    conversation_context_service.interrupt_assistant_message(
                        session_id=session.session_id,
                        store_slug=session.store_slug,
                    )
                    await websocket.send_json(
                        ServerMessage(
                            type=ServerMessageType.TTS_CANCELLED,
                            session_id=session.session_id,
                            request_id=req_id,
                            data={"reason": "TTS playback/synthesis cancelled by client request."},
                        ).model_dump()
                    )

                else:
                    unknown_err = ServerMessage(
                        type=ServerMessageType.SESSION_ERROR,
                        session_id=session.session_id,
                        request_id=req_id,
                        data={"detail": f"Unsupported message type: '{client_msg.type}'"},
                    )
                    await websocket.send_json(unknown_err.model_dump())

    except WebSocketDisconnect:
        logger.info(f"WebSocket client disconnected from store '{clean_slug}'.")
    except Exception as exc:
        logger.warning(f"Unexpected WebSocket error: {exc}")
    finally:
        if session:
            conversation_context_service.clear_context(session.session_id)
            await vad_service.clear_session(session.session_id)
            await tts_service.cancel_session_tts(session.session_id)
            await tts_service.clear_cancel_token(session.session_id)
            await stt_service.clear_session_buffer(session.session_id)
            # Voice session ended: drop any in-flight order preparation state so
            # a stale explicit-approval can never be submitted on a new session.
            voice_order_service.cleanup_session(session.session_id)
            await voice_session_manager.remove_session(session.session_id)
        try:
            await websocket.close(code=status.WS_1000_NORMAL_CLOSURE)
        except Exception:
            pass
