"""
Phase 2.4 Streaming Text-to-Speech (TTS) Comprehensive Test Suite
Validates:
1. Sentence splitting & preservation of Urdu/English punctuation, currency (Rs.), and decimals.
2. Markdown stripping and clean text normalization for natural speech.
3. Edge-TTS synthesis for Pakistani Urdu (ur-PK-AsadNeural) and English (en-US-JennyNeural).
4. Sentence-pipelined streaming generator with latency metadata.
5. Cancellation tokens and mid-stream cancellation.
6. WebSocket TTS message protocols (request, started, audio, completed, cancel, cancelled).
7. STT robustness against corrupt/sub-2000 byte fragments and invalid_media_file errors.
"""

import os
import sys
import asyncio
import base64
import time

# Ensure backend root is in PYTHONPATH
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app.services.tts_service import tts_service, DEFAULT_VOICE, ENGLISH_VOICE
from app.services.stt_service import stt_service
from app.schemas.voice_protocol import (
    ClientMessageType,
    ServerMessageType,
    ClientMessage,
    ServerMessage,
)

passed_count = 0
failed_count = 0


def log_test(name: str, passed: bool, details: str = ""):
    global passed_count, failed_count
    if passed:
        passed_count += 1
        print(f"  [PASS] {name} {details}")
    else:
        failed_count += 1
        print(f"  [FAIL] {name} {details}")


async def run_all_tests():
    global passed_count, failed_count
    print("\n========================================================")
    print("  PHASE 2.4 STREAMING TEXT-TO-SPEECH (TTS) TEST SUITE")
    print("========================================================\n")

    # -----------------------------------------------------------------
    # Test 1: Sentence splitting with Urdu khatam punctuation (۔)
    # -----------------------------------------------------------------
    urdu_text = "السلام علیکم! ہمارے پاس بہترین کپڑے دستیاب ہیں۔ آپ کو کیا پسند ہے؟"
    sentences = tts_service.split_sentences(urdu_text)
    test_1_pass = len(sentences) >= 2 and any("دستیاب ہیں" in s for s in sentences)
    log_test(
        "1. Sentence Split - Urdu Khatam (۔) & Punctuations",
        test_1_pass,
        f"-> Produced {len(sentences)} segments",
    )

    # -----------------------------------------------------------------
    # Test 2: Sentence splitting with English punctuations (. ! ?)
    # -----------------------------------------------------------------
    eng_text = "Welcome to Merchant Bazaar! We have the best handmade shawls. Would you like to see them?"
    eng_sentences = tts_service.split_sentences(eng_text)
    test_2_pass = len(eng_sentences) == 3
    log_test(
        "2. Sentence Split - English (. ! ?)",
        test_2_pass,
        f"-> Produced {len(eng_sentences)} sentences (expected 3)",
    )

    # -----------------------------------------------------------------
    # Test 3: Preservation of Pakistani Currency abbreviation (Rs. 1500)
    # -----------------------------------------------------------------
    price_text = "This premium leather jacket is priced at Rs. 1500 only. It comes with free shipping across Pakistan."
    price_sentences = tts_service.split_sentences(price_text)
    test_3_pass = (
        len(price_sentences) == 2
        and "Rs. 1500" in price_sentences[0]
        and not price_sentences[0].endswith("Rs.")
    )
    log_test(
        "3. Protect Currency Abbreviation (Rs. 1500)",
        test_3_pass,
        f"-> First sentence: '{price_sentences[0]}'",
    )

    # -----------------------------------------------------------------
    # Test 4: Preservation of decimal numbers (2.5 kg, 4.9 rating)
    # -----------------------------------------------------------------
    decimal_text = "The package weight is 2.5 kg. It currently holds a 4.9 star rating from verified customers."
    dec_sentences = tts_service.split_sentences(decimal_text)
    test_4_pass = (
        len(dec_sentences) == 2
        and "2.5 kg" in dec_sentences[0]
        and "4.9 star" in dec_sentences[1]
    )
    log_test(
        "4. Protect Decimal Numbers (2.5 kg, 4.9 rating)",
        test_4_pass,
        f"-> Sentences correctly split: {len(dec_sentences)}",
    )

    # -----------------------------------------------------------------
    # Test 5: Markdown stripping for natural speech
    # -----------------------------------------------------------------
    md_text = "Check out our **Super Sale** with `discount_code_20` and visit https://example.com/store right now!"
    cleaned = tts_service.clean_text_for_speech(md_text)
    test_5_pass = (
        "**" not in cleaned
        and "`" not in cleaned
        and "http" not in cleaned
        and "Super Sale" in cleaned
    )
    log_test(
        "5. Markdown & URL Stripping For Human Speech",
        test_5_pass,
        f"-> Cleaned text: '{cleaned}'",
    )

    # -----------------------------------------------------------------
    # Test 6: Merging short fragments (< 4 words)
    # -----------------------------------------------------------------
    choppy_text = "Yes. Sure. We have blue shawls and red kurtas in stock right now."
    merged_sentences = tts_service.split_sentences(choppy_text)
    test_6_pass = len(merged_sentences) <= 2
    log_test(
        "6. Short Fragment Merging (Anti-Choppy Audio Guard)",
        test_6_pass,
        f"-> Merged into {len(merged_sentences)} fluid sentence(s)",
    )

    # -----------------------------------------------------------------
    # Test 7: Cancellation Token Registration & Reset
    # -----------------------------------------------------------------
    token_1 = await tts_service.register_cancel_token("test-session-1")
    token_registered = not token_1.is_set()
    token_2 = await tts_service.register_cancel_token("test-session-1")
    old_cancelled = token_1.is_set()
    new_active = not token_2.is_set()
    await tts_service.cancel_session_tts("test-session-1")
    new_cancelled = token_2.is_set()
    await tts_service.clear_cancel_token("test-session-1")

    test_7_pass = token_registered and old_cancelled and new_active and new_cancelled
    log_test(
        "7. Cancellation Token Lifecycle & Session Reset",
        test_7_pass,
        "-> Token correctly registered, reset, and cancelled",
    )

    # -----------------------------------------------------------------
    # Test 8: Edge-TTS synthesis for Pakistani Urdu (ur-PK-AsadNeural)
    # -----------------------------------------------------------------
    t0 = time.time()
    urdu_audio = await tts_service.synthesize_single_sentence(
        "السلام علیکم، میں آپ کی کیا مدد کر سکتا ہوں؟", voice=DEFAULT_VOICE
    )
    urdu_latency = int((time.time() - t0) * 1000)
    is_mp3_urdu = len(urdu_audio) > 1000 and (urdu_audio[:3] == b"ID3" or urdu_audio[0] == 0xFF)
    test_8_pass = is_mp3_urdu
    log_test(
        "8. Edge-TTS Urdu Synthesis (ur-PK-AsadNeural)",
        test_8_pass,
        f"-> Size: {len(urdu_audio)} bytes, Latency: {urdu_latency}ms",
    )

    # -----------------------------------------------------------------
    # Test 9: Edge-TTS synthesis for English (en-US-JennyNeural)
    # -----------------------------------------------------------------
    t0 = time.time()
    eng_audio = await tts_service.synthesize_single_sentence(
        "Welcome to our store, let me know if you need assistance.",
        voice=ENGLISH_VOICE,
    )
    eng_latency = int((time.time() - t0) * 1000)
    is_mp3_eng = len(eng_audio) > 1000 and (eng_audio[:3] == b"ID3" or eng_audio[0] == 0xFF)
    test_9_pass = is_mp3_eng
    log_test(
        "9. Edge-TTS English Synthesis (en-US-JennyNeural)",
        test_9_pass,
        f"-> Size: {len(eng_audio)} bytes, Latency: {eng_latency}ms",
    )

    # -----------------------------------------------------------------
    # Test 10: Pipelined Streaming Sentence Generator
    # -----------------------------------------------------------------
    multi_sentence = (
        "Welcome to Merchant Bazaar. We offer handcrafted cotton kurtas. "
        "Delivery is completely free across all cities in Pakistan."
    )
    stream_chunks = []
    async for chunk in tts_service.generate_sentence_stream(multi_sentence, voice=ENGLISH_VOICE):
        stream_chunks.append(chunk)

    test_10_pass = (
        len(stream_chunks) >= 2
        and all(len(c["audio_bytes"]) > 500 for c in stream_chunks)
        and stream_chunks[0]["sentence_index"] == 0
        and stream_chunks[-1]["is_final_sentence"] is True
    )
    log_test(
        "10. Pipelined Sentence Stream Generator",
        test_10_pass,
        f"-> Streamed {len(stream_chunks)} sentences with latency tags",
    )

    # -----------------------------------------------------------------
    # Test 11: Mid-Stream Cancellation
    # -----------------------------------------------------------------
    cancel_token = await tts_service.register_cancel_token("cancel-stream-test")
    chunks_before_cancel = 0
    async for chunk in tts_service.generate_sentence_stream(
        multi_sentence, voice=ENGLISH_VOICE, cancel_token=cancel_token
    ):
        chunks_before_cancel += 1
        # Trigger cancel immediately after first sentence
        cancel_token.set()

    test_11_pass = chunks_before_cancel == 1
    log_test(
        "11. Mid-Stream Cancellation (Instant Abort)",
        test_11_pass,
        f"-> Interrupted after {chunks_before_cancel} sentence, aborted remaining",
    )

    # -----------------------------------------------------------------
    # Test 12: Protocol Validation - Client TTS Request Envelope
    # -----------------------------------------------------------------
    client_req = ClientMessage(
        type=ClientMessageType.TTS_REQUEST.value,
        session_id="sess_12345",
        request_id="req_tts_1",
        data={"text": "Yeh product kitne ka hai?", "voice": "ur-PK-AsadNeural"},
    )
    dumped_req = client_req.model_dump()
    test_12_pass = (
        dumped_req["type"] == "tts.request"
        and dumped_req["data"]["text"] == "Yeh product kitne ka hai?"
        and dumped_req["data"]["voice"] == "ur-PK-AsadNeural"
    )
    log_test(
        "12. Protocol Validation - Client tts.request Schema",
        test_12_pass,
        f"-> Type: {dumped_req['type']}",
    )

    # -----------------------------------------------------------------
    # Test 13: Protocol Validation - Server TTS Audio Frame Envelope
    # -----------------------------------------------------------------
    dummy_b64 = base64.b64encode(b"ID3dummy_audio_bytes").decode("utf-8")
    server_audio = ServerMessage(
        type=ServerMessageType.TTS_AUDIO.value,
        session_id="sess_12345",
        request_id="req_tts_1",
        data={
            "audio_chunk": dummy_b64,
            "audio_format": "audio/mpeg",
            "sentence_index": 0,
            "total_sentences": 2,
            "sentence_text": "Yeh product kitne ka hai?",
            "is_final_sentence": False,
            "latency_ms": 720,
        },
    )
    dumped_audio = server_audio.model_dump()
    test_13_pass = (
        dumped_audio["type"] == "tts.audio"
        and dumped_audio["data"]["sentence_index"] == 0
        and dumped_audio["data"]["audio_format"] == "audio/mpeg"
    )
    log_test(
        "13. Protocol Validation - Server tts.audio Frame Schema",
        test_13_pass,
        f"-> Payload: {dumped_audio['type']} (sentence 0/2)",
    )

    # -----------------------------------------------------------------
    # Test 14: Protocol Validation - Client TTS Cancel & Server Cancelled
    # -----------------------------------------------------------------
    client_cancel = ClientMessage(
        type=ClientMessageType.TTS_CANCEL.value,
        session_id="sess_12345",
    )
    server_cancelled = ServerMessage(
        type=ServerMessageType.TTS_CANCELLED.value,
        session_id="sess_12345",
        data={"reason": "TTS playback/synthesis cancelled by client request."},
    )
    test_14_pass = (
        client_cancel.type == "tts.cancel"
        and server_cancelled.type == "tts.cancelled"
    )
    log_test(
        "14. Protocol Validation - tts.cancel & tts.cancelled Schemas",
        test_14_pass,
        "-> Client cancellation & server ack verified",
    )

    # -----------------------------------------------------------------
    # Test 15: STT Robustness - Sub-2000 Bytes & Invalid Media Handled
    # -----------------------------------------------------------------
    # Feed a tiny 50-byte fragment (simulating browser instant mic click/stop)
    await stt_service.start_audio_stream("stt_robust_test", "audio/webm")
    await stt_service.append_audio_chunk("stt_robust_test", b"\x1a\x45\xdf\xa3" * 10)
    stt_res = await stt_service.transcribe_session_audio("stt_robust_test")

    # Guard: Sub-2000 byte frames must return empty text with error=None
    test_15_pass = stt_res.get("text") == "" and stt_res.get("error") is None
    log_test(
        "15. STT Robustness Guard - Noise & Sub-2000 Byte Fragments",
        test_15_pass,
        f"-> Returned text: '{stt_res.get('text')}', Error: {stt_res.get('error')} (Handled gracefully as silence)",
    )

    # -----------------------------------------------------------------
    # Summary
    # -----------------------------------------------------------------
    print("\n--------------------------------------------------------")
    print(f"  RESULTS: {passed_count} PASSED / {failed_count} FAILED (Total {passed_count + failed_count})")
    print("--------------------------------------------------------\n")
    if failed_count > 0:
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(run_all_tests())

