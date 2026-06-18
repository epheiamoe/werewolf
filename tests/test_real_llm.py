import pytest
import asyncio
import os
from src.werewolf.models.game import (
    GameState,
    GameConfig,
    Player,
    Role,
    RoleType,
    Phase,
)
from src.werewolf.agents.llm_client import LLMClient
from src.werewolf.judge.game_judge import Judge


LLM_API_KEY_FILE = "LLM_API_KEY.md"


def skip_if_no_api_key():
    if not os.path.exists(LLM_API_KEY_FILE):
        return True
    with open(LLM_API_KEY_FILE, "r", encoding="utf-8") as f:
        content = f.read()
        return "sk-" not in content


class TestRealLLM:
    @pytest.mark.skipif(skip_if_no_api_key(), reason="No API key available")
    @pytest.mark.asyncio
    async def test_llm_client_basic(self):
        client = LLMClient()
        messages = [{"role": "user", "content": "Say 'hello' in one word"}]
        response = client.chat(messages, temperature=0.1)
        assert "error" not in response
        assert "choices" in response
        content = response["choices"][0]["message"]["content"].lower()
        assert "hello" in content

    @pytest.mark.skipif(skip_if_no_api_key(), reason="No API key available")
    @pytest.mark.asyncio
    async def test_llm_with_tool_calling(self):
        client = LLMClient()
        messages = [{"role": "user", "content": "Use the speak tool to say 'test'"}]
        tools = [
            {
                "type": "function",
                "function": {
                    "name": "speak",
                    "description": "Speak a message",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "content": {
                                "type": "string",
                                "description": "Content to speak",
                            }
                        },
                        "required": ["content"],
                    },
                },
            }
        ]
        response = client.chat(messages, tools=tools)
        assert "error" not in response
        assert "choices" in response
        choice = response["choices"][0]["message"]
        assert "tool_calls" in choice

    @pytest.mark.skipif(skip_if_no_api_key(), reason="No API key available")
    @pytest.mark.asyncio
    async def test_mini_game(self):
        config = GameConfig(
            player_names=["玩家1", "玩家2", "玩家3", "玩家4", "玩家5"],
            role_distribution={
                RoleType.WEREWOLF: 2,
                RoleType.VILLAGER: 2,
                RoleType.SEER: 1,
            },
            speech_rounds=1,
            mode="llm",
        )

        def llm_factory():
            return LLMClient()

        judge = Judge(config, llm_factory)

        event_count = 0

        async def event_counter(event):
            nonlocal event_count
            event_count += 1

        judge.register_event_handler(event_counter)

        max_steps = 10
        step = 0

        async def limited_run():
            nonlocal step
            await judge.setup_game()
            step += 1
            if step >= max_steps:
                return
            night_phases = [Phase.NIGHT_WEREWOLF, Phase.NIGHT_SEER]
            for night_phase in night_phases:
                judge.game_state.phase = night_phase
                await judge.process_night_phase(night_phase)
                step += 1
                if step >= max_steps:
                    return

        await limited_run()

        assert len(judge.game_state.players) == 5
        assert event_count > 0
