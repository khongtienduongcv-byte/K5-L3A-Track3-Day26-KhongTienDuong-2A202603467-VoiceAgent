"""STT và TTS service cho Google Gemini API (hỗ trợ xoay nhiều API key chống rate limit).

Dùng trực tiếp ``httpx.AsyncClient`` (đã có sẵn qua pipecat-ai) và truyền key qua header
``x-goog-api-key`` để không bao giờ lộ key trong URL hoặc log.
"""

from __future__ import annotations

import asyncio
import base64
import io
import wave
from collections.abc import AsyncGenerator
from typing import Any

import httpx
from loguru import logger
from pipecat.frames.frames import (
    ErrorFrame,
    Frame,
    TranscriptionFrame,
    TTSAudioRawFrame,
)
from pipecat.services.stt_service import SegmentedSTTService
from pipecat.services.tts_service import TTSService
from pipecat.utils.time import time_now_iso8601

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta"
GEMINI_TTS_SAMPLE_RATE = 24000
DEFAULT_GEMINI_VOICE = "Aoede"
GEMINI_VOICES = frozenset(
    {
        "Aoede",
        "Charon",
        "Fenrir",
        "Kore",
        "Leda",
        "Orus",
        "Puck",
        "Zephyr",
        "Sulafat",
    }
)


class KeyRotator:
    """Xoay vòng round-robin qua nhiều API key, ưu tiên đổi key khác khi gặp HTTP 429/503."""

    def __init__(self, api_keys: tuple[str, ...] | list[str]):
        cleaned = tuple(k.strip() for k in api_keys if k and k.strip())
        if not cleaned:
            raise ValueError("Cần ít nhất một Gemini API key")
        self._keys = cleaned
        self._index = 0

    def __len__(self) -> int:
        return len(self._keys)

    def next_order(self) -> list[str]:
        """Trả về thứ tự thử key bắt đầu từ con trỏ hiện tại rồi tiến con trỏ 1 bước."""
        start = self._index
        self._index = (self._index + 1) % len(self._keys)
        return [self._keys[(start + i) % len(self._keys)] for i in range(len(self._keys))]


def decode_audio_to_pcm(
    raw_bytes: bytes, default_rate: int = GEMINI_TTS_SAMPLE_RATE
) -> tuple[bytes, int, int]:
    """Tách PCM thô từ WAV (nếu có header RIFF), trả về ``(pcm_bytes, sample_rate, channels)``."""
    if raw_bytes[:4] == b"RIFF":
        with wave.open(io.BytesIO(raw_bytes), "rb") as wf:
            return wf.readframes(wf.getnframes()), wf.getframerate(), wf.getnchannels()
    return raw_bytes, default_rate, 1


async def _post_gemini_with_rotation(
    client: httpx.AsyncClient,
    rotator: KeyRotator,
    model: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    url = f"{GEMINI_API_BASE}/models/{model}:generateContent"
    last_error = "Không có key hợp lệ"
    for attempt in range(2):
        for key in rotator.next_order():
            try:
                resp = await client.post(
                    url,
                    json=payload,
                    headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                )
            except httpx.HTTPError as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                logger.warning("Gemini {} lỗi mạng ({}), xoay key", model, type(exc).__name__)
                continue
            if resp.status_code == 200:
                return resp.json()
            last_error = f"HTTP {resp.status_code}: {resp.text[:200]}"
            if resp.status_code in (429, 500, 503):
                logger.warning("Gemini {} gặp {}, xoay sang key tiếp theo", model, resp.status_code)
                continue
            raise RuntimeError(f"Gemini {model} thất bại: {last_error}")
        if attempt == 0:
            await asyncio.sleep(2.0)
    raise RuntimeError(f"Gemini {model} thất bại: {last_error}")


class GeminiSTTService(SegmentedSTTService):
    """Nhận dạng giọng nói theo đoạn VAD bằng Gemini multimodal audio."""

    def __init__(
        self,
        *,
        api_keys: tuple[str, ...],
        model: str = "gemini-3.5-flash-lite",
        language: str = "vi",
        **kwargs: Any,
    ):
        super().__init__(**kwargs)
        self._rotator = KeyRotator(api_keys)
        self._model = model
        self._language = language
        self._client = httpx.AsyncClient(timeout=12.0)

    async def cleanup(self) -> None:
        await self._client.aclose()
        await super().cleanup()

    async def run_stt(self, audio: bytes) -> AsyncGenerator[Frame | None, None]:
        try:
            await self.start_ttfb_metrics()
            await self.start_processing_metrics()
            lang_label = "tiếng Việt" if self._language == "vi" else self._language
            payload = {
                "contents": [
                    {
                        "parts": [
                            {
                                "text": (
                                    f"Chép lại chính xác nguyên văn lời nói {lang_label} trong "
                                    "đoạn âm thanh sau. Chỉ trả về đúng lời người nói, không "
                                    "thêm chú thích. Nếu chỉ có im lặng hoặc tạp âm, trả về rỗng."
                                )
                            },
                            {
                                "inlineData": {
                                    "mimeType": "audio/wav",
                                    "data": base64.b64encode(audio).decode("ascii"),
                                }
                            },
                        ]
                    }
                ],
                "generationConfig": {"temperature": 0.0},
            }
            data = await _post_gemini_with_rotation(
                self._client, self._rotator, self._model, payload
            )
            await self.stop_ttfb_metrics()
            await self.stop_processing_metrics()

            candidates = data.get("candidates") or []
            parts = candidates[0].get("content", {}).get("parts", []) if candidates else []
            text = " ".join(str(p.get("text", "")).strip() for p in parts if p.get("text")).strip()
            if text:
                logger.debug("Gemini STT: [{}]", text)
                yield TranscriptionFrame(
                    text=text,
                    user_id=self._user_id,
                    timestamp=time_now_iso8601(),
                )
        except Exception as exc:
            logger.error("Gemini STT error: {}", exc)
            yield ErrorFrame(error=f"Gemini STT error: {exc}")


class GeminiTTSService(TTSService):
    """Tổng hợp giọng nói bằng Gemini TTS (24 kHz mono PCM)."""

    def __init__(
        self,
        *,
        api_keys: tuple[str, ...],
        model: str = "gemini-3.8-flash-lite-tts",
        voice: str = DEFAULT_GEMINI_VOICE,
        sample_rate: int = GEMINI_TTS_SAMPLE_RATE,
        **kwargs: Any,
    ):
        super().__init__(
            sample_rate=sample_rate,
            push_start_frame=True,
            push_stop_frames=True,
            **kwargs,
        )
        self._rotator = KeyRotator(api_keys)
        self._model = model
        self._voice = voice if voice in GEMINI_VOICES else DEFAULT_GEMINI_VOICE
        self._client = httpx.AsyncClient(timeout=30.0)

    async def cleanup(self) -> None:
        await self._client.aclose()
        await super().cleanup()

    async def run_tts(self, text: str, context_id: str) -> AsyncGenerator[Frame, None]:
        cleaned = text.strip()
        if not cleaned:
            return
        try:
            await self.start_ttfb_metrics()
            payload = {
                "contents": [{"parts": [{"text": cleaned}]}],
                "generationConfig": {
                    "responseModalities": ["AUDIO"],
                    "speechConfig": {
                        "voiceConfig": {
                            "prebuiltVoiceConfig": {"voiceName": self._voice},
                        }
                    },
                },
            }
            data = await _post_gemini_with_rotation(
                self._client, self._rotator, self._model, payload
            )
            parts = data["candidates"][0]["content"]["parts"]
            inline = next(p["inlineData"] for p in parts if "inlineData" in p)
            raw_bytes = base64.b64decode(inline["data"])
            pcm, rate, channels = decode_audio_to_pcm(
                raw_bytes, default_rate=self.sample_rate or GEMINI_TTS_SAMPLE_RATE
            )

            await self.start_tts_usage_metrics(cleaned)
            await self.stop_ttfb_metrics()

            chunk_size = self.chunk_size or max(1, rate * channels * 2 // 10)
            for i in range(0, len(pcm), chunk_size):
                chunk = pcm[i : i + chunk_size]
                if chunk:
                    yield TTSAudioRawFrame(chunk, rate, channels, context_id=context_id)
        except Exception as exc:
            logger.error("Gemini TTS error: {}", exc)
            yield ErrorFrame(error=f"Gemini TTS error: {exc}")
