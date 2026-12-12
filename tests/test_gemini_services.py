from __future__ import annotations

import io
import wave

import pytest

from voice_agent.config import load_config
from voice_agent.gemini_services import (
    DEFAULT_GEMINI_VOICE,
    GeminiSTTService,
    GeminiTTSService,
    KeyRotator,
    decode_audio_to_pcm,
)
from voice_agent.latency import build_latency_observer
from voice_agent.services import build_llm, build_stt, build_tts
from voice_agent.transcript import TranscriptLogger


def test_key_rotator_cycles_round_robin():
    rot = KeyRotator(("k1", "k2", "k3"))
    assert len(rot) == 3
    assert rot.next_order() == ["k1", "k2", "k3"]
    assert rot.next_order() == ["k2", "k3", "k1"]
    assert rot.next_order() == ["k3", "k1", "k2"]

    with pytest.raises(ValueError):
        KeyRotator(())


def test_decode_audio_to_pcm_unwraps_wav_and_keeps_raw():
    buf = io.BytesIO()
    raw_pcm = b"\x01\x02\x03\x04" * 20
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(24000)
        wf.writeframes(raw_pcm)

    pcm, rate, ch = decode_audio_to_pcm(buf.getvalue())
    assert pcm == raw_pcm
    assert rate == 24000
    assert ch == 1

    pcm2, rate2, ch2 = decode_audio_to_pcm(raw_pcm, default_rate=16000)
    assert pcm2 == raw_pcm and rate2 == 16000 and ch2 == 1


def test_gemini_service_factory_and_key_rotation(base_env):
    env = {
        **base_env,
        "STT_PROVIDER": "gemini",
        "LLM_PROVIDER": "gemini",
        "TTS_PROVIDER": "gemini",
        "TTS_VOICE": "Kore",
        "GEMINI_API_KEY": "test-key-1, test-key-2",
    }
    cfg = load_config(env)
    cfg.validate()
    assert cfg.api_keys_for("gemini") == ("test-key-1", "test-key-2")
    assert "2 keys" in cfg.summary()["GEMINI_API_KEY"]

    stt = build_stt(cfg)
    llm = build_llm(cfg, "system")
    tts = build_tts(cfg)
    assert isinstance(stt, GeminiSTTService)
    assert type(llm).__name__ == "OpenAILLMService"
    assert isinstance(tts, GeminiTTSService)
    assert tts._voice == "Kore"


def test_gemini_tts_falls_back_unknown_voice(base_env):
    env = {
        **base_env,
        "TTS_PROVIDER": "gemini",
        "TTS_VOICE": "marin",
        "GEMINI_API_KEY": "test-key-1",
    }
    cfg = load_config(env)
    tts = build_tts(cfg)
    assert isinstance(tts, GeminiTTSService)
    assert tts._voice == DEFAULT_GEMINI_VOICE


def test_build_latency_observer_instantiates(tmp_path):
    log = TranscriptLogger("obs01", log_dir=tmp_path)
    obs = build_latency_observer(log)
    assert hasattr(obs, "tracker")


def test_openrouter_llm_factory(base_env):
    env = {
        **base_env,
        "LLM_PROVIDER": "openrouter",
        "OPENROUTER_API_KEY": "sk-or-test-key",
    }
    cfg = load_config(env)
    cfg.validate()
    llm = build_llm(cfg, "system")
    assert "openrouter.ai" in str(llm._client.base_url)


async def test_gemini_tts_and_stt_run_with_mocked_http(monkeypatch):
    import base64

    from pipecat.frames.frames import TranscriptionFrame, TTSAudioRawFrame

    import voice_agent.gemini_services as gs

    buf = io.BytesIO()
    raw_pcm = b"\x10\x20" * 1200
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(24000)
        wf.writeframes(raw_pcm)
    wav_b64 = base64.b64encode(buf.getvalue()).decode("ascii")

    async def fake_post(client, rotator, model, payload):
        if "tts" in model:
            part = {"inlineData": {"mimeType": "audio/wav", "data": wav_b64}}
            return {"candidates": [{"content": {"parts": [part]}}]}
        return {"candidates": [{"content": {"parts": [{"text": "xin chào học vụ"}]}}]}

    monkeypatch.setattr(gs, "_post_gemini_with_rotation", fake_post)

    tts = GeminiTTSService(api_keys=("k1",), model="gemini-3.8-flash-lite-tts", voice="Aoede")
    tts_frames = [f async for f in tts.run_tts("Xin chào", context_id="ctx1")]
    await tts.cleanup()
    assert tts_frames and all(isinstance(f, TTSAudioRawFrame) for f in tts_frames)
    assert b"".join(f.audio for f in tts_frames) == raw_pcm

    stt = GeminiSTTService(api_keys=("k1",), model="gemini-3.5-flash-lite", language="vi")
    stt_frames = [f async for f in stt.run_stt(buf.getvalue())]
    await stt.cleanup()
    assert len(stt_frames) == 1
    assert isinstance(stt_frames[0], TranscriptionFrame)
    assert stt_frames[0].text == "xin chào học vụ"


async def test_gtts_service_factory_and_run_tts(base_env, monkeypatch):
    from pipecat.frames.frames import TTSAudioRawFrame

    import voice_agent.gtts_service as gtts_mod

    env = {**base_env, "TTS_PROVIDER": "gtts"}
    cfg = load_config(env)
    cfg.validate()
    assert "gtts" not in cfg.required_providers()
    tts = build_tts(cfg)
    assert isinstance(tts, gtts_mod.GttsTTSService)

    fake_pcm = b"\x01\x02" * 600
    monkeypatch.setattr(gtts_mod, "synthesize_gtts_mp3", lambda text, lang, slow: b"fake-mp3")
    monkeypatch.setattr(gtts_mod, "mp3_to_pcm16", lambda raw, rate: fake_pcm)

    frames = [f async for f in tts.run_tts("Xin chào", context_id="c1")]
    assert frames and all(isinstance(f, TTSAudioRawFrame) for f in frames)
    assert b"".join(f.audio for f in frames) == fake_pcm


async def test_google_stt_factory_and_run_stt(base_env, monkeypatch):
    from pipecat.frames.frames import TranscriptionFrame

    import voice_agent.google_stt as gstt_mod

    env = {**base_env, "STT_PROVIDER": "google"}
    cfg = load_config(env)
    cfg.validate()
    assert "google" not in cfg.required_providers()
    stt = build_stt(cfg)
    assert isinstance(stt, gstt_mod.GoogleWebSTTService)

    monkeypatch.setattr(gstt_mod, "transcribe_wav_google", lambda wav, lang: "học phí bao nhiêu")
    frames = [f async for f in stt.run_stt(b"fake-wav")]
    assert len(frames) == 1
    assert isinstance(frames[0], TranscriptionFrame)
    assert frames[0].text == "học phí bao nhiêu"
