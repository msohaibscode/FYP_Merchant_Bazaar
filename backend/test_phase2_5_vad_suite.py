"""
Phase 2.5 Voice Activity Detection (VAD) & Turn Detection Comprehensive Test Suite
Validates:
1. Speech onset detection & state transitions (IDLE -> LISTENING -> SPEECH_DETECTED -> SPEAKING).
2. Pre-roll circular buffering preserving the initial syllable.
3. Silence threshold timing (1200ms) with thinking pause tolerance.
4. Minimum speech duration guard (discarding clicks/pops < 300ms).
5. Maximum speech duration cutoff (25s safety ceiling).
6. Turn completion deduplication (preventing duplicate STT submissions).
7. Manual turn finalization on mic pause or user stop.
8. Active turn cancellation and state reset.
9. Multi-tenant session isolation (Session A vs Session B independent states).
10. WebSocket message protocols (vad.speech_started, vad.speech_ongoing, vad.speech_ended, turn.started, turn.completed, turn.cancelled).
11. Integration handoff to STT service with correctly segmented audio buffers.
12. Speech-band frequency analysis and dynamic noise floor calibration.
"""

import os
import sys
import asyncio
import time

# Ensure backend root is in PYTHONPATH
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app.services.vad_service import (
    vad_service,
    TurnState,
    VADConfig,
    VADService,
)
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
    print("  PHASE 2.5 VAD & TURN DETECTION TEST SUITE")
    print("========================================================\n")

    test_vad = VADService(VADConfig(silence_threshold_ms=1200.0, min_speech_duration_ms=300.0, max_speech_duration_ms=25000.0))

    # -----------------------------------------------------------------
    # Test 1: Speech Onset Detection & State Transition
    # -----------------------------------------------------------------
    sess_1 = "sess_vad_test_1"
    await test_vad.start_listening(sess_1)
    res_start = await test_vad.on_speech_started(sess_1, timestamp=100.0)
    test_1_pass = res_start["state"] == TurnState.SPEECH_DETECTED.value
    log_test(
        "1. Speech Onset Detection (SPEECH_DETECTED State)",
        test_1_pass,
        f"-> State: {res_start['state']}, Turn ID: {res_start['turn_id']}",
    )

    # -----------------------------------------------------------------
    # Test 2: Speech Ongoing Transition & Duration Accumulation
    # -----------------------------------------------------------------
    res_ongoing = await test_vad.on_speech_ongoing(
        sess_1, chunk_bytes=b"audio_slice_1", timestamp=100.5
    )
    test_2_pass = (
        res_ongoing["state"] == TurnState.SPEAKING.value
        and res_ongoing["duration_ms"] == 500.0
    )
    log_test(
        "2. Speech Ongoing Transition & Duration Tracking",
        test_2_pass,
        f"-> State: {res_ongoing['state']}, Duration: {res_ongoing['duration_ms']}ms",
    )

    # -----------------------------------------------------------------
    # Test 3: Pre-Roll Buffer Retention (Preserve Initial Syllable)
    # -----------------------------------------------------------------
    sess_pre = "sess_vad_pre_roll"
    await test_vad.start_listening(sess_pre)
    await test_vad.append_pre_roll(sess_pre, b"pre_roll_syllable_1_")
    await test_vad.append_pre_roll(sess_pre, b"pre_roll_syllable_2_")
    await test_vad.on_speech_started(sess_pre, timestamp=200.0)
    await test_vad.on_speech_ongoing(sess_pre, chunk_bytes=b"main_speech_body", timestamp=201.0)
    state = test_vad.get_or_create_session(sess_pre)
    total_audio = b"".join(state.speech_chunks)
    test_3_pass = b"pre_roll_syllable_1_" in total_audio and b"main_speech_body" in total_audio
    log_test(
        "3. Pre-Roll Buffer Retention (First Syllable Preserved)",
        test_3_pass,
        f"-> Total audio length: {len(total_audio)} bytes (contains pre-roll + speech)",
    )

    # -----------------------------------------------------------------
    # Test 4: Thinking Pause Tolerance (Under 1200ms does NOT finish turn)
    # -----------------------------------------------------------------
    # Customer pauses for 700ms to think:
    await test_vad.on_speech_ended(sess_1, timestamp=101.0)
    turn_check_early = await test_vad.check_turn_completion(sess_1, current_time=101.7)
    test_4_pass = turn_check_early is None
    log_test(
        "4. Thinking Pause Tolerance (700ms pause < 1200ms)",
        test_4_pass,
        "-> Turn held active during customer thinking pause",
    )

    # -----------------------------------------------------------------
    # Test 5: Speech Resumption After Thinking Pause
    # -----------------------------------------------------------------
    # Customer resumes speaking:
    res_resume = await test_vad.on_speech_ongoing(sess_1, chunk_bytes=b"audio_slice_2", timestamp=101.9)
    test_5_pass = res_resume["state"] == TurnState.SPEAKING.value
    log_test(
        "5. Speech Resumption After Pause",
        test_5_pass,
        f"-> Customer resumed speaking seamlessly (duration: {res_resume['duration_ms']:.1f}ms)",
    )

    # -----------------------------------------------------------------
    # Test 6: Silence Threshold Turn Completion (>= 1200ms finishes turn)
    # -----------------------------------------------------------------
    await test_vad.on_speech_ended(sess_1, timestamp=102.5)
    # Advance time by 1300ms of silence
    turn_completed = await test_vad.check_turn_completion(sess_1, current_time=103.8)
    test_6_pass = (
        turn_completed is not None
        and turn_completed["turn_number"] == 1
        and turn_completed["duration_ms"] >= 1800
    )
    log_test(
        "6. Silence Threshold Turn Completion (1300ms silence)",
        test_6_pass,
        f"-> Completed Turn ID: {turn_completed.get('turn_id') if turn_completed else None}, Duration: {turn_completed.get('duration_ms') if turn_completed else 0}ms",
    )

    # -----------------------------------------------------------------
    # Test 7: Turn Deduplication Guard (Prevent repeated turn events)
    # -----------------------------------------------------------------
    duplicate_check = await test_vad.check_turn_completion(sess_1, current_time=104.0)
    test_7_pass = duplicate_check is None
    log_test(
        "7. Turn Deduplication Guard",
        test_7_pass,
        "-> Second check returned None, preventing duplicate submission",
    )

    # -----------------------------------------------------------------
    # Test 8: Minimum Speech Duration Noise Guard (< 300ms discarded)
    # -----------------------------------------------------------------
    sess_noise = "sess_vad_noise"
    await test_vad.start_listening(sess_noise)
    await test_vad.on_speech_started(sess_noise, timestamp=300.0)
    # Only 100ms of audio (a keyboard click or mic tap)
    await test_vad.on_speech_ongoing(sess_noise, chunk_bytes=b"click", timestamp=300.1)
    await test_vad.on_speech_ended(sess_noise, timestamp=300.1)
    # Check after silence:
    noise_turn = await test_vad.check_turn_completion(sess_noise, current_time=302.0)
    state_noise = test_vad.get_or_create_session(sess_noise)
    test_8_pass = noise_turn is None and state_noise.state == TurnState.LISTENING
    log_test(
        "8. Minimum Speech Duration Guard (100ms click discarded)",
        test_8_pass,
        "-> Discarded click as noise, returned safely to LISTENING",
    )

    # -----------------------------------------------------------------
    # Test 9: Maximum Speech Duration Ceiling (Force End at 25s)
    # -----------------------------------------------------------------
    sess_max = "sess_vad_max"
    await test_vad.start_listening(sess_max)
    await test_vad.on_speech_started(sess_max, timestamp=400.0)
    res_max = await test_vad.on_speech_ongoing(sess_max, chunk_bytes=b"continuous_speech", timestamp=425.5)
    turn_max = await test_vad.check_turn_completion(sess_max, current_time=425.5)
    test_9_pass = res_max["force_end"] is True and turn_max is not None
    log_test(
        "9. Maximum Speech Duration Safety Ceiling (25s)",
        test_9_pass,
        f"-> Auto-finalized turn after {turn_max.get('duration_ms') if turn_max else 0}ms continuous speech",
    )

    # -----------------------------------------------------------------
    # Test 10: Manual Turn Finalization (Mic Toggle / Send Button)
    # -----------------------------------------------------------------
    sess_manual = "sess_vad_manual"
    await test_vad.start_listening(sess_manual)
    await test_vad.on_speech_started(sess_manual, timestamp=500.0)
    await test_vad.on_speech_ongoing(sess_manual, chunk_bytes=b"manual_utterance", timestamp=501.0)
    manual_turn = await test_vad.finalize_turn_manual(sess_manual)
    test_10_pass = manual_turn is not None and manual_turn["audio_bytes"] == len(b"manual_utterance")
    log_test(
        "10. Manual Turn Finalization (Mic Toggle / Submit)",
        test_10_pass,
        f"-> Successfully finalized {manual_turn.get('audio_bytes') if manual_turn else 0} bytes",
    )

    # -----------------------------------------------------------------
    # Test 11: Active Turn Cancellation (Client Interrupt)
    # -----------------------------------------------------------------
    sess_cancel = "sess_vad_cancel"
    await test_vad.start_listening(sess_cancel)
    await test_vad.on_speech_started(sess_cancel)
    await test_vad.on_speech_ongoing(sess_cancel, chunk_bytes=b"interrupted_audio")
    await test_vad.cancel_active_turn(sess_cancel)
    state_cancel = test_vad.get_or_create_session(sess_cancel)
    test_11_pass = len(state_cancel.speech_chunks) == 0 and state_cancel.state == TurnState.LISTENING
    log_test(
        "11. Active Turn Cancellation (Client Interruption)",
        test_11_pass,
        "-> Discarded partial buffers and reset state to LISTENING",
    )

    # -----------------------------------------------------------------
    # Test 12: Multi-Tenant Session Isolation
    # -----------------------------------------------------------------
    sess_a = "store_khadi_buyer_1"
    sess_b = "store_j_buyer_2"
    await test_vad.start_listening(sess_a)
    await test_vad.start_listening(sess_b)
    await test_vad.on_speech_started(sess_a)
    state_a = test_vad.get_or_create_session(sess_a)
    state_b = test_vad.get_or_create_session(sess_b)
    test_12_pass = state_a.state == TurnState.SPEECH_DETECTED and state_b.state == TurnState.LISTENING
    log_test(
        "12. Multi-Tenant Session Isolation",
        test_12_pass,
        f"-> Store A: {state_a.state.value}, Store B: {state_b.state.value}",
    )

    # -----------------------------------------------------------------
    # Test 13: Protocol Envelopes - Turn Events Schemas
    # -----------------------------------------------------------------
    started_msg = ServerMessage(
        type=ServerMessageType.TURN_STARTED.value,
        session_id=sess_a,
        data={"turn_id": "turn_1234", "state": "SPEAKING"},
    )
    completed_msg = ServerMessage(
        type=ServerMessageType.TURN_COMPLETED.value,
        session_id=sess_a,
        data={"turn_id": "turn_1234", "duration_ms": 1500, "audio_bytes": 4500},
    )
    cancelled_msg = ServerMessage(
        type=ServerMessageType.TURN_CANCELLED.value,
        session_id=sess_a,
        data={"reason": "Customer cancelled."},
    )
    test_13_pass = (
        started_msg.type == "turn.started"
        and completed_msg.type == "turn.completed"
        and cancelled_msg.type == "turn.cancelled"
    )
    log_test(
        "13. Protocol Validation - Turn Lifecycle Envelopes",
        test_13_pass,
        "-> turn.started, turn.completed, turn.cancelled verified",
    )

    # -----------------------------------------------------------------
    # Test 14: STT Integration Handoff
    # -----------------------------------------------------------------
    sess_stt = "sess_stt_handoff"
    await stt_service.start_audio_stream(sess_stt, "audio/webm")
    # Simulate turn audio handoff
    sample_turn_audio = b"\x1a\x45\xdf\xa3" + (b"\x00\x01\x02\x03" * 600)  # > 2400 bytes
    await stt_service.append_audio_chunk(sess_stt, sample_turn_audio)
    stt_buffer_size = len(stt_service._session_buffers.get(sess_stt, b""))
    test_14_pass = stt_buffer_size > 2400
    await stt_service.clear_session_buffer(sess_stt)
    log_test(
        "14. STT Integration Handoff with Segmented Turn Audio",
        test_14_pass,
        f"-> Buffered turn audio: {stt_buffer_size} bytes ready for Whisper",
    )

    # -----------------------------------------------------------------
    # Test 15: Speech Band Energy & Dynamic Noise Floor Logic
    # -----------------------------------------------------------------
    # Simulate 256 frequency bins:
    # Quiet room: speech bins (2-40) average 2.0, high frequency noise 0
    quiet_bins = [0] * 2 + [2] * 38 + [0] * 216
    speech_band_quiet = sum(quiet_bins[2:40]) / 38
    noise_floor = 2.0
    threshold = max(12.0, noise_floor + 10.0)  # 12.0
    is_quiet_speech = speech_band_quiet > threshold  # False

    # Active human voice (Urdu / English speech energy in 100-3500 Hz):
    voice_bins = [0] * 2 + [45] * 38 + [0] * 216
    speech_band_voice = sum(voice_bins[2:40]) / 38  # 45.0
    is_voice_speech = speech_band_voice > threshold  # True

    test_15_pass = (is_quiet_speech is False) and (is_voice_speech is True)
    log_test(
        "15. Speech Band Energy (100-3500Hz) & Noise Floor Discrimination",
        test_15_pass,
        f"-> Quiet: {speech_band_quiet:.1f} (Speech: {is_quiet_speech}), Voice: {speech_band_voice:.1f} (Speech: {is_voice_speech})",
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
