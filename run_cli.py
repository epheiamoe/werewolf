#!/usr/bin/env python3
"""
Werewolf CLI - Simple command-line interface without TUI
"""

import sys
import asyncio
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.werewolf.models.game import GameConfig, RoleType, Phase
from src.werewolf.judge.game_judge import Judge
from src.werewolf.agents.llm_client import LLMClient


class SimpleCLI:
    def __init__(self):
        self.judge = None
        self.running = False

    async def start_game(self, config: GameConfig):
        def llm_factory():
            return LLMClient()

        self.judge = Judge(config, llm_factory)

        async def event_handler(event):
            print(f"[EVENT] {event.get('type', 'unknown')}: {event}")

        self.judge.register_event_handler(event_handler)
        await self.judge.setup_game()

        print("\n=== 游戏开始 ===")
        for player in self.judge.game_state.players:
            role = player.role.role_type.value if player.role else "未知"
            print(f"玩家 {player.id} ({player.name}): {role}")

        print("\n=== 开始游戏循环 ===")
        self.running = True

        while not self.judge.game_state.check_game_over() and self.running:
            try:
                await self.run_one_night()
                if self.judge.game_state.check_game_over():
                    break
                await self.run_one_day()
            except Exception as e:
                print(f"Error during game: {e}")
                import traceback

                traceback.print_exc()
                break

        print("\n=== 游戏结束 ===")
        winner = self.judge.game_state.winner
        if winner:
            print(f"胜利阵营: {winner.value}")
        else:
            print("游戏异常结束")

        return self.judge.game_state.winner

    async def run_one_night(self):
        print("\n--- 夜晚阶段 ---")
        night_phases = [
            Phase.NIGHT_GUARD,
            Phase.NIGHT_WEREWOLF,
            Phase.NIGHT_SEER,
            Phase.NIGHT_WITCH,
        ]

        for night_phase in night_phases:
            self.judge.game_state.phase = night_phase
            phase_name = {
                Phase.NIGHT_GUARD: "守卫行动",
                Phase.NIGHT_WEREWOLF: "狼人行动",
                Phase.NIGHT_SEER: "预言家行动",
                Phase.NIGHT_WITCH: "女巫行动",
            }.get(night_phase, str(night_phase))
            print(f"  {phase_name}...")
            await self.judge.process_night_phase(night_phase)
            await asyncio.sleep(0.1)

        deaths = await self.judge.execute_night_deaths()
        if deaths:
            print(f"  夜间死亡: {deaths}")
        else:
            print("  没有人死亡")

    async def run_one_day(self):
        print("\n--- 白天阶段 ---")
        self.judge.game_state.day += 1
        print(f"  第 {self.judge.game_state.day} 天开始")

        for round_idx in range(self.judge.game_state.config.speech_rounds):
            print(f"  发言轮次 {round_idx + 1}...")
            await self.judge.process_speech_phase()
            await asyncio.sleep(0.1)

        print("  投票阶段...")
        self.judge.game_state.phase = Phase.DAY_VOTE
        eliminated = await self.judge.process_vote_phase()

        if eliminated:
            print(f"  {eliminated} 被投票出局")
            await self.judge.eliminate_player(eliminated)
        else:
            print("  投票平局，无人出局")


async def main():
    config = GameConfig(
        player_names=[f"玩家{i}" for i in range(1, 7)],
        role_distribution={
            RoleType.WEREWOLF: 2,
            RoleType.VILLAGER: 2,
            RoleType.SEER: 1,
            RoleType.WITCH: 1,
            RoleType.GUARD: 1,
        },
        speech_rounds=1,
        mode="llm",
    )

    print("狼人杀游戏启动...")
    print(f"玩家数量: {len(config.player_names)}")
    print(f"角色分配: {config.role_distribution}")

    cli = SimpleCLI()
    await cli.start_game(config)


if __name__ == "__main__":
    asyncio.run(main())
