"""Đo độ trễ hội thoại tự động (Bài nâng cao C).

Ghi nhận thời điểm ``UserStoppedSpeakingFrame`` và ``BotStartedSpeakingFrame`` cho từng lượt,
tính latency (giây) và lưu vào transcript JSONL. Phần thống kê (mean, p50, p90) viết thuần Python
để chạy và test offline không cần Pipecat.
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .transcript import TranscriptLogger, read_transcript

TURN_LATENCY_EVENT = "turn_latency"


@dataclass(frozen=True)
class LatencySummary:
    count: int
    mean_s: float
    p50_s: float
    p90_s: float
    min_s: float
    max_s: float


def percentile(values: list[float], pct: float) -> float:
    """Tính phân vị (0..100) bằng nội suy tuyến tính trên danh sách đã sắp xếp."""
    if not values:
        raise ValueError("Danh sách latency rỗng")
    if not 0.0 <= pct <= 100.0:
        raise ValueError(f"pct phải nằm trong [0, 100], nhận {pct}")
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    rank = (pct / 100.0) * (len(ordered) - 1)
    lo = math.floor(rank)
    hi = math.ceil(rank)
    if lo == hi:
        return ordered[lo]
    weight = rank - lo
    return ordered[lo] * (1.0 - weight) + ordered[hi] * weight


def summarize_latencies(values: list[float]) -> LatencySummary | None:
    """Tóm tắt danh sách latency (giây). Trả về ``None`` nếu danh sách rỗng."""
    clean = [float(v) for v in values if v is not None and float(v) >= 0.0]
    if not clean:
        return None
    return LatencySummary(
        count=len(clean),
        mean_s=round(sum(clean) / len(clean), 3),
        p50_s=round(percentile(clean, 50.0), 3),
        p90_s=round(percentile(clean, 90.0), 3),
        min_s=round(min(clean), 3),
        max_s=round(max(clean), 3),
    )


def extract_latencies(records: list[dict[str, Any]]) -> list[float]:
    """Trích các giá trị ``latency_s`` hợp lệ từ các bản ghi transcript JSONL."""
    out: list[float] = []
    for row in records:
        if row.get("event") == TURN_LATENCY_EVENT or "latency_s" in row:
            raw = row.get("latency_s")
            if isinstance(raw, (int, float)) and raw >= 0:
                out.append(float(raw))
    return out


def extract_latencies_from_files(paths: list[Path]) -> dict[Path, list[float]]:
    """Đọc nhiều file transcript JSONL và gom danh sách latency theo từng file."""
    return {path: extract_latencies(read_transcript(path)) for path in paths}


class TurnLatencyTracker:
    """Máy trạng thái thuần Python tính latency mỗi lượt từ mốc user ngừng nói → bot bắt đầu nói."""

    def __init__(self, transcript: TranscriptLogger | None = None):
        self._transcript = transcript
        self._user_stopped_ts: float | None = None
        self._turn = 0
        self.samples: list[float] = []

    def on_user_stopped(self, ts: float | None = None) -> None:
        self._user_stopped_ts = time.time() if ts is None else float(ts)

    def on_bot_started(self, ts: float | None = None) -> float | None:
        if self._user_stopped_ts is None:
            return None
        now = time.time() if ts is None else float(ts)
        delta = round(now - self._user_stopped_ts, 3)
        stopped_ts = round(self._user_stopped_ts, 3)
        self._user_stopped_ts = None
        if delta < 0:
            return None
        self._turn += 1
        self.samples.append(delta)
        if self._transcript is not None:
            self._transcript.write(
                "metric",
                f"turn {self._turn} latency={delta:.3f}s",
                event=TURN_LATENCY_EVENT,
                turn=self._turn,
                user_stopped_ts=stopped_ts,
                bot_started_ts=round(now, 3),
                latency_s=delta,
            )
        return delta


def build_latency_observer(transcript: TranscriptLogger):
    """Tạo Pipecat BaseObserver ghi latency từng lượt vào ``transcript``."""
    from loguru import logger
    from pipecat.frames.frames import BotStartedSpeakingFrame, UserStoppedSpeakingFrame
    from pipecat.observers.base_observer import BaseObserver, FramePushed

    class LatencyObserver(BaseObserver):
        def __init__(self) -> None:
            super().__init__()
            self.tracker = TurnLatencyTracker(transcript)
            self._seen_frame_ids: set[int] = set()

        async def on_push_frame(self, data: FramePushed) -> None:
            frame = data.frame
            frame_id = getattr(frame, "id", None)
            if frame_id is not None:
                if frame_id in self._seen_frame_ids:
                    return
                self._seen_frame_ids.add(frame_id)
                if len(self._seen_frame_ids) > 2000:
                    self._seen_frame_ids.clear()

            if isinstance(frame, UserStoppedSpeakingFrame):
                self.tracker.on_user_stopped()
            elif isinstance(frame, BotStartedSpeakingFrame):
                latency_s = self.tracker.on_bot_started()
                if latency_s is not None:
                    logger.info("Turn latency: {:.3f}s", latency_s)

    return LatencyObserver()
