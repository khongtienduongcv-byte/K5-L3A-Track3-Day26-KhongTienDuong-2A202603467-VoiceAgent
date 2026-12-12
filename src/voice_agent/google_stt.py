"""STT tiếng Việt độ trễ thấp (~0.7s) qua Google Web Speech (SpeechRecognition).

Không cần API key, không bị giới hạn quota ngày; dùng tốt khi cần nhận dạng tiếng Việt ổn định
cho thí nghiệm và demo trực tiếp.
"""

from __future__ import annotations

import asyncio
import io
from collections.abc import AsyncGenerator
from typing import Any

import speech_recognition as sr
from loguru import logger
from pipecat.frames.frames import ErrorFrame, Frame, TranscriptionFrame
from pipecat.services.stt_service import SegmentedSTTService
from pipecat.utils.time import time_now_iso8601

LANG_LOCALE = {
    "vi": "vi-VN",
    "en": "en-US",
}


def transcribe_wav_google(wav_bytes: bytes, language: str = "vi") -> str:
    """Nhận dạng buffer WAV tiếng Việt bằng Google Web Speech; trả rỗng nếu không nghe rõ."""
    recognizer = sr.Recognizer()
    locale = LANG_LOCALE.get(language, language)
    with sr.AudioFile(io.BytesIO(wav_bytes)) as source:
        audio = recognizer.record(source)
    try:
        return recognizer.recognize_google(audio, language=locale).strip()
    except sr.UnknownValueError:
        return ""


class GoogleWebSTTService(SegmentedSTTService):
    """Pipecat SegmentedSTTService dùng Google Web Speech (không cần API key)."""

    def __init__(self, *, language: str = "vi", **kwargs: Any):
        super().__init__(**kwargs)
        self._language = language

    async def run_stt(self, audio: bytes) -> AsyncGenerator[Frame | None, None]:
        try:
            await self.start_ttfb_metrics()
            await self.start_processing_metrics()
            text = await asyncio.to_thread(transcribe_wav_google, audio, self._language)
            await self.stop_ttfb_metrics()
            await self.stop_processing_metrics()
            if text:
                logger.debug("Google Web STT: [{}]", text)
                yield TranscriptionFrame(
                    text=text,
                    user_id=self._user_id,
                    timestamp=time_now_iso8601(),
                )
        except Exception as exc:
            logger.error("Google Web STT error: {}: {}", type(exc).__name__, exc)
            yield ErrorFrame(error=f"Google Web STT error: {type(exc).__name__}: {exc}")
