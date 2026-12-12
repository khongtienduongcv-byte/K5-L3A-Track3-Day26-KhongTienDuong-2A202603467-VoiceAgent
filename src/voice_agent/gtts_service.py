"""TTS tiếng Việt độ trễ thấp (~0.4s) bằng gTTS + giải mã MP3→PCM 24kHz qua PyAV.

Không cần API key, không giới hạn quota ngày — phù hợp cho demo và đo thực nghiệm liên tục.
"""

from __future__ import annotations

import asyncio
import io
from collections.abc import AsyncGenerator
from typing import Any

import av
from gtts import gTTS
from loguru import logger
from pipecat.frames.frames import ErrorFrame, Frame, TTSAudioRawFrame
from pipecat.services.tts_service import TTSService

GTTS_SAMPLE_RATE = 24000


def mp3_to_pcm16(mp3_bytes: bytes, sample_rate: int = GTTS_SAMPLE_RATE) -> bytes:
    """Giải mã buffer MP3 thành PCM 16-bit mono ``sample_rate`` Hz bằng PyAV."""
    resampler = av.AudioResampler(format="s16", layout="mono", rate=sample_rate)
    pcm = bytearray()
    with av.open(io.BytesIO(mp3_bytes), format="mp3") as container:
        for frame in container.decode(audio=0):
            for out_frame in resampler.resample(frame):
                pcm.extend(bytes(out_frame.planes[0]))
    return bytes(pcm)


def synthesize_gtts_mp3(text: str, language: str = "vi", slow: bool = False) -> bytes:
    buf = io.BytesIO()
    gTTS(text=text, lang=language, slow=slow).write_to_fp(buf)
    return buf.getvalue()


class GttsTTSService(TTSService):
    """Pipecat TTSService dùng gTTS tiếng Việt, phát trực tiếp 24 kHz mono PCM."""

    def __init__(
        self,
        *,
        language: str = "vi",
        speed: float = 1.0,
        sample_rate: int = GTTS_SAMPLE_RATE,
        **kwargs: Any,
    ):
        super().__init__(
            sample_rate=sample_rate,
            push_start_frame=True,
            push_stop_frames=True,
            **kwargs,
        )
        self._language = language
        self._slow = speed < 0.85

    async def run_tts(self, text: str, context_id: str) -> AsyncGenerator[Frame, None]:
        cleaned = text.strip()
        if not cleaned:
            return
        try:
            await self.start_ttfb_metrics()
            rate = self.sample_rate or GTTS_SAMPLE_RATE
            mp3_bytes = await asyncio.to_thread(
                synthesize_gtts_mp3, cleaned, self._language, self._slow
            )
            pcm = await asyncio.to_thread(mp3_to_pcm16, mp3_bytes, rate)

            await self.start_tts_usage_metrics(cleaned)
            await self.stop_ttfb_metrics()

            chunk_size = self.chunk_size or max(1, rate * 2 // 10)
            for i in range(0, len(pcm), chunk_size):
                chunk = pcm[i : i + chunk_size]
                if chunk:
                    yield TTSAudioRawFrame(chunk, rate, 1, context_id=context_id)
        except Exception as exc:
            logger.error("gTTS error: {}", exc)
            yield ErrorFrame(error=f"gTTS error: {exc}")
