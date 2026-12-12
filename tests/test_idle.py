from __future__ import annotations

import pytest

from voice_agent.config import ConfigError, load_config
from voice_agent.idle import IdleTurnController


def test_idle_controller_prompts_then_ends():
    ctrl = IdleTurnController(language="vi")

    first = ctrl.on_idle()
    assert first.should_end is False
    assert first.attempt == 1
    assert "câu hỏi" in first.message.lower()

    second = ctrl.on_idle()
    assert second.should_end is True
    assert second.attempt == 2
    assert "hẹn gặp lại" in second.message.lower()


def test_idle_controller_resets_when_user_speaks():
    ctrl = IdleTurnController(language="vi")
    assert ctrl.on_idle().should_end is False
    ctrl.on_user_active()
    again = ctrl.on_idle()
    assert again.should_end is False
    assert again.attempt == 1


def test_idle_controller_english_and_validation():
    ctrl = IdleTurnController(language="en")
    assert "questions" in ctrl.on_idle().message.lower()
    assert ctrl.on_idle().should_end is True
    with pytest.raises(ValueError):
        IdleTurnController(max_prompts=0)


def test_user_idle_timeout_config_validation(base_env):
    cfg = load_config({**base_env, "USER_IDLE_TIMEOUT_SECS": "20"})
    cfg.validate()
    assert cfg.user_idle_timeout_secs == 20.0
    assert cfg.summary()["idle_timeout"] == "20.0s"

    off_cfg = load_config({**base_env, "USER_IDLE_TIMEOUT_SECS": "0"})
    off_cfg.validate()
    assert off_cfg.summary()["idle_timeout"] == "off"

    with pytest.raises(ConfigError, match="USER_IDLE_TIMEOUT_SECS"):
        load_config({**base_env, "USER_IDLE_TIMEOUT_SECS": "-1"}).validate()

    with pytest.raises(ConfigError, match="USER_IDLE_TIMEOUT_SECS"):
        load_config({**base_env, "USER_IDLE_TIMEOUT_SECS": "999"}).validate()


def test_pipecat_user_aggregator_accepts_idle_timeout_and_handler(base_env):
    from pipecat.processors.aggregators.llm_context import LLMContext
    from pipecat.processors.aggregators.llm_response_universal import (
        LLMContextAggregatorPair,
        LLMUserAggregatorParams,
    )

    cfg = load_config({**base_env, "USER_IDLE_TIMEOUT_SECS": "12"})
    context = LLMContext()
    user_agg, _ = LLMContextAggregatorPair(
        context,
        user_params=LLMUserAggregatorParams(user_idle_timeout=cfg.user_idle_timeout_secs),
    )
    called = []

    @user_agg.event_handler("on_user_turn_idle")
    async def on_idle(aggregator):
        called.append(aggregator)

    assert user_agg._params.user_idle_timeout == 12.0
