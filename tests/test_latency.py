from __future__ import annotations

import pytest

from voice_agent.cli import main as cli_main
from voice_agent.latency import (
    TURN_LATENCY_EVENT,
    TurnLatencyTracker,
    extract_latencies,
    percentile,
    summarize_latencies,
)
from voice_agent.transcript import TranscriptLogger, read_transcript


def test_percentile_linear_interpolation():
    vals = [1.0, 2.0, 3.0, 4.0, 5.0]
    assert percentile(vals, 0) == 1.0
    assert percentile(vals, 50) == 3.0
    assert percentile(vals, 90) == pytest.approx(4.6)
    assert percentile(vals, 100) == 5.0
    assert percentile([2.5], 90) == 2.5


def test_summarize_latencies_handles_empty_and_values():
    assert summarize_latencies([]) is None
    summary = summarize_latencies([1.2, 1.8, 2.4, 1.6, 2.0])
    assert summary is not None
    assert summary.count == 5
    assert summary.mean_s == pytest.approx(1.8)
    assert summary.p50_s == pytest.approx(1.8)
    assert summary.p90_s == pytest.approx(2.24)
    assert summary.min_s == 1.2
    assert summary.max_s == 2.4


def test_turn_latency_tracker_writes_jsonl(tmp_path):
    log = TranscriptLogger("sess01", log_dir=tmp_path)
    tracker = TurnLatencyTracker(log)

    # Bot bắt đầu nói trước khi user ngừng nói (ví dụ câu chào) -> bỏ qua.
    assert tracker.on_bot_started(ts=100.0) is None

    tracker.on_user_stopped(ts=200.0)
    assert tracker.on_bot_started(ts=201.45) == pytest.approx(1.45)
    # Frame lặp cùng lượt -> không ghi trùng.
    assert tracker.on_bot_started(ts=201.60) is None

    tracker.on_user_stopped(ts=210.0)
    assert tracker.on_bot_started(ts=212.10) == pytest.approx(2.1)

    rows = read_transcript(log.path)
    assert len(rows) == 2
    assert all(r["event"] == TURN_LATENCY_EVENT for r in rows)
    assert extract_latencies(rows) == [1.45, 2.1]


def test_cli_latency_command_reports_mean_and_p90(tmp_path, capsys):
    log1 = TranscriptLogger("a1", log_dir=tmp_path)
    t1 = TurnLatencyTracker(log1)
    t1.on_user_stopped(10.0)
    t1.on_bot_started(11.5)
    t1.on_user_stopped(20.0)
    t1.on_bot_started(22.5)

    log2 = TranscriptLogger("a2", log_dir=tmp_path)
    t2 = TurnLatencyTracker(log2)
    t2.on_user_stopped(30.0)
    t2.on_bot_started(32.0)

    pattern = str(tmp_path / "transcript-*.jsonl")
    rc = cli_main(["latency", pattern])
    out = capsys.readouterr().out
    assert rc == 0
    assert "mean=2.000s" in out
    assert "p90=2.400s" in out
    assert "Tổng hợp (2 file, 3 lượt)" in out


def test_cli_latency_missing_files_returns_error(tmp_path, capsys):
    rc = cli_main(["latency", str(tmp_path / "khong-ton-tai-*.jsonl")])
    assert rc == 1
    assert "Không tìm thấy" in capsys.readouterr().out


async def test_latency_observer_captures_pipecat_frames(tmp_path):
    import asyncio
    from types import SimpleNamespace

    from pipecat.frames.frames import BotStartedSpeakingFrame, UserStoppedSpeakingFrame

    from voice_agent.latency import build_latency_observer

    log = TranscriptLogger("obs_live", log_dir=tmp_path)
    obs = build_latency_observer(log)

    await obs.on_push_frame(SimpleNamespace(frame=UserStoppedSpeakingFrame()))
    await asyncio.sleep(0.05)
    await obs.on_push_frame(SimpleNamespace(frame=BotStartedSpeakingFrame()))

    rows = read_transcript(log.path)
    latencies = extract_latencies(rows)
    assert len(latencies) == 1
    assert latencies[0] >= 0.04
