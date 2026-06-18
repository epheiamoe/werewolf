import pytest
import asyncio
from unittest.mock import MagicMock
from src.werewolf.models.game import (
    GameState,
    GameConfig,
    Player,
    Role,
    RoleType,
    Phase,
)
from src.werewolf.agents.player import BasePlayerAgent, LLMPlayerAgent
from src.werewolf.judge.game_judge import Judge
from src.werewolf.tools.definitions import get_tools_for_phase


class MockLLMClient:
    def __init__(self, response: dict = None):
        self.response = response or {
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": "",
                        "tool_calls": [
                            {
                                "id": "call_1",
                                "function": {
                                    "name": "speak",
                                    "arguments": '{"content": "测试发言"}',
                                },
                            }
                        ],
                    }
                }
            ]
        }
        self.call_count = 0

    def chat(self, messages, tools=None, temperature=0.8, max_retries=3):
        self.call_count += 1
        return self.response


class MockPlayerAgent(BasePlayerAgent):
    def __init__(self, player: Player, mock_response: dict = None):
        super().__init__(player)
        self.mock_response = mock_response or {
            "tool_call_id": "call_1",
            "tool_name": "speak",
            "arguments": {"content": "测试发言"},
        }
        self.act_count = 0

    async def act(self, available_tools, game_state):
        self.act_count += 1
        return self.mock_response


class TestJudgeGameSetup:
    def test_judge_initialization(self):
        config = GameConfig(
            player_names=["玩家1", "玩家2", "玩家3"],
            role_distribution={
                RoleType.VILLAGER: 1,
                RoleType.WEREWOLF: 1,
                RoleType.SEER: 1,
            },
        )
        llm_factory = lambda: MockLLMClient()
        judge = Judge(config, llm_factory)
        assert judge.config == config
        assert judge.game_state.phase == Phase.INIT

    @pytest.mark.asyncio
    async def test_setup_game(self):
        config = GameConfig(
            player_names=["玩家1", "玩家2", "玩家3"],
            role_distribution={
                RoleType.VILLAGER: 1,
                RoleType.WEREWOLF: 1,
                RoleType.SEER: 1,
            },
        )
        llm_factory = lambda: MockLLMClient()
        judge = Judge(config, llm_factory)

        await judge.setup_game()

        assert len(judge.game_state.players) == 3
        assert len(judge.agents) == 3
        for player in judge.game_state.players:
            assert player.role is not None


class TestSpeechPhase:
    @pytest.mark.asyncio
    async def test_speech_collection(self):
        config = GameConfig(
            player_names=["玩家1", "玩家2", "玩家3"],
            role_distribution={RoleType.VILLAGER: 2, RoleType.WEREWOLF: 1},
            speech_rounds=1,
        )
        llm_factory = lambda: MockLLMClient()
        judge = Judge(config, llm_factory)
        await judge.setup_game()

        speeches = await judge.process_speech_phase()

        assert len(speeches) == 3
        assert all("player" in s for s in speeches)
        assert all("content" in s for s in speeches)


class TestNightPhase:
    @pytest.mark.asyncio
    async def test_werewolf_kill_action(self):
        config = GameConfig(
            player_names=["狼人1", "平民1", "预言家"],
            role_distribution={
                RoleType.WEREWOLF: 1,
                RoleType.VILLAGER: 1,
                RoleType.SEER: 1,
            },
        )

        mock_response = {
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": "",
                        "tool_calls": [
                            {
                                "id": "call_wolf",
                                "function": {
                                    "name": "kill",
                                    "arguments": '{"target": 2}',
                                },
                            }
                        ],
                    }
                }
            ]
        }
        llm_factory = lambda: MockLLMClient(response=mock_response)
        judge = Judge(config, llm_factory)
        await judge.setup_game()

        judge.game_state.phase = Phase.NIGHT_WEREWOLF
        await judge.process_night_phase(Phase.NIGHT_WEREWOLF)

        assert len(judge.game_state.night_deaths) > 0


class TestRecording:
    def test_game_recorder_initialization(self):
        from src.werewolf.recording.recorder import GameRecorder

        recorder = GameRecorder()
        assert recorder.game_id is not None
        assert len(recorder.data["events"]) == 0
        assert len(recorder.data["player_messages"]) == 0

    @pytest.mark.asyncio
    async def test_game_recorder_add_event(self):
        from src.werewolf.recording.recorder import GameRecorder

        recorder = GameRecorder()
        await recorder.add_event({"type": "test_event", "data": "test"})
        assert len(recorder.data["events"]) == 1
