#!/usr/bin/env python3
"""
Werewolf CLI - Command line interface that shows AI thinking
"""

import sys
import asyncio
import argparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

if sys.platform == "win32":
    import io

    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

from src.werewolf.models.game import GameConfig, RoleType, Phase
from src.werewolf.judge.game_judge import Judge
from src.werewolf.agents.llm_client import LLMClient
from src.werewolf.recording.recorder import GameRecorder


class WerewolfCLI:
    def __init__(self, verbose=True):
        self.judge = None
        self.recorder = GameRecorder()
        self.verbose = verbose
        self.player_agents = {}

    async def start(self, config: GameConfig):
        def llm_factory():
            return LLMClient()

        self.judge = Judge(config, llm_factory)
        self.judge.register_event_handler(self.recorder.add_event)

        print("=" * 60)
        print("Werewolf Game Starting - AI Thinking Visible")
        print("=" * 60)

        await self.judge.setup_game()

        print("\n" + "=" * 60)
        print("Game Started - Role Distribution")
        print("=" * 60)
        for player in self.judge.game_state.players:
            role = player.role.role_type.value if player.role else "unknown"
            camp = player.role.camp.value if player.role else "?"
            print(f"  Player {player.id} ({player.name}): {role} [{camp}]")
            self.player_agents[player.id] = self.judge.agents[player.id]

        max_days = 10
        current_day = 0

        while not self.judge.game_state.check_game_over() and current_day < max_days:
            current_day += 1
            print(f"\n{'=' * 60}")
            print(f"Day {current_day}")
            print(f"{'=' * 60}")

            print("\n[NIGHT] All players close your eyes...")
            await asyncio.sleep(0.3)

            night_phases = [
                (Phase.NIGHT_GUARD, "Guard", self.show_guard_action),
                (Phase.NIGHT_WEREWOLF, "Werewolf", self.show_werewolf_action),
                (Phase.NIGHT_SEER, "Seer", self.show_seer_action),
                (Phase.NIGHT_WITCH, "Witch", self.show_witch_action),
            ]

            for phase, name, action_shower in night_phases:
                self.judge.game_state.phase = phase
                print(f"\n--- {name} ---")

                await self.judge.process_night_phase(phase)
                action_shower()
                await asyncio.sleep(0.2)

            deaths = await self.judge.execute_night_deaths()
            if deaths:
                print(f"\n[DAWN] Daybreak! Deaths: {deaths}")
                self.show_death_details(deaths)
            else:
                print(f"\n[DAWN] Daybreak! Peaceful night")

            if self.judge.game_state.check_game_over():
                break

            alive = self.judge.game_state.get_alive_players()
            print(f"\nAlive: {[p.id for p in alive]}")

            for r in range(config.speech_rounds):
                print(f"\n{'=' * 60}")
                print(f"Speech Round {r + 1}")
                print(f"{'=' * 60}")
                await self.judge.process_speech_phase()
                self.show_speeches()

            print(f"\n{'=' * 60}")
            print("VOTING")
            print(f"{'=' * 60}")
            self.judge.game_state.phase = Phase.DAY_VOTE
            eliminated = await self.judge.process_vote_phase()
            self.show_votes()

            if eliminated:
                print(f"\n[ELIMINATED] Player {eliminated} voted out!")
                self.show_elimination(eliminated)
                await self.judge.eliminate_player(eliminated)
            else:
                print("\n[TIE] No elimination")

            await asyncio.sleep(0.3)

        print(f"\n{'=' * 60}")
        print("GAME OVER")
        print(f"{'=' * 60}")
        winner = self.judge.game_state.winner
        if winner:
            winner_name = "Werewolves" if winner.value == "werewolf" else "Villagers"
            print(f"Winner: {winner_name}")

        filename = self.recorder.save()
        print(f"\nGame saved to: {filename}")

    def show_guard_action(self):
        guards = [
            p
            for p in self.judge.game_state.players
            if p.role and p.role.role_type == RoleType.GUARD and p.alive
        ]
        for guard in guards:
            self.show_ai_thinking(guard.id, "Guard")

    def show_werewolf_action(self):
        wolves = [
            p
            for p in self.judge.game_state.players
            if p.role and p.role.role_type == RoleType.WEREWOLF and p.alive
        ]

        # 显示狼人协商内容
        if wolves:
            wolf_ids = [w.id for w in wolves]
            print(f"\n  [Werewolf] 狼人协商:")
            for wolf in wolves:
                agent = self.judge.agents.get(wolf.id)
                if agent:
                    for msg in agent.messages[-10:]:
                        if (
                            msg.role == "tool"
                            and msg.name == "speak"
                            and "协商发言" in msg.content
                        ):
                            content = msg.content.replace("协商发言: ", "")[:150]
                            print(f"    {wolf.name}: {content}")

        for wolf in wolves:
            self.show_ai_thinking(wolf.id, "Werewolf")

    def show_seer_action(self):
        seers = [
            p
            for p in self.judge.game_state.players
            if p.role and p.role.role_type == RoleType.SEER and p.alive
        ]
        for seer in seers:
            self.show_ai_thinking(seer.id, "Seer")

    def show_witch_action(self):
        witches = [
            p
            for p in self.judge.game_state.players
            if p.role and p.role.role_type == RoleType.WITCH and p.alive
        ]
        for witch in witches:
            self.show_ai_thinking(witch.id, "Witch")

    def show_ai_thinking(self, player_id: int, role: str):
        agent = self.judge.agents.get(player_id)
        if not agent:
            return

        player = self.judge.game_state.get_player_by_id(player_id)
        player_name = player.name if player else f"Player{player_id}"

        print(f"\n  [{role}] {player_name} thinking:")

        for msg in agent.messages[-4:]:
            if msg.role == "assistant" and msg.content:
                content = msg.content[:200].replace("\n", " ")
                if content:
                    print(f"    THINKING: {content[:150]}")

    def show_death_details(self, deaths):
        for death_id in deaths:
            player = self.judge.game_state.get_player_by_id(death_id)
            if player:
                agent = self.judge.agents.get(death_id)
                if agent:
                    print(f"\n  Deceased {player.name}'s last thoughts:")
                    for msg in agent.messages[-3:]:
                        if msg.role == "assistant" and msg.content:
                            content = msg.content[:150].replace("\n", " ")
                            if content:
                                print(f"    LAST: {content[:100]}...")

    def show_speeches(self):
        if not self.judge.game_state.speech_records:
            return

        last_round = self.judge.game_state.speech_records[-1]
        speeches = last_round.get("speeches", [])

        for speech in speeches:
            player_id = speech.get("player")
            content = speech.get("content", "")
            player = self.judge.game_state.get_player_by_id(player_id)
            name = player.name if player else f"Player{player_id}"
            role = player.role.role_type.value if player and player.role else "?"

            print(f"\n  [{role}] {name}:")

            agent = self.judge.agents.get(player_id)
            if agent:
                for msg in agent.messages[-5:-2]:
                    if msg.role == "assistant" and msg.content:
                        thinking = msg.content[:200].replace("\n", " ")
                        if thinking:
                            print(f"    Thinking: {thinking[:100]}...")

            if content:
                print(f"    Says: {content[:200]}")

    def show_votes(self):
        pass

    def show_elimination(self, player_id):
        player = self.judge.game_state.get_player_by_id(player_id)
        if player:
            role = player.role.role_type.value if player.role else "?"
            print(f"\n  Eliminated player {player.name} was [{role}]")

            agent = self.judge.agents.get(player_id)
            if agent:
                print(f"\n  Full thought process of this player:")
                for i, msg in enumerate(agent.messages):
                    if msg.role == "assistant" and msg.content:
                        content = msg.content[:300].replace("\n", " ")
                        if content:
                            print(f"    [{i}] THOUGHT: {content[:200]}...")
                    elif msg.role == "tool":
                        content = msg.content[:100]
                        print(f"    [{i}] ACTION: {content}")


async def main():
    parser = argparse.ArgumentParser(description="Werewolf - AI Thinking Visible")
    parser.add_argument("--players", type=int, default=6)
    parser.add_argument("--werewolves", type=int, default=2)
    parser.add_argument("--speech-rounds", type=int, default=1)
    args = parser.parse_args()

    player_count = args.players
    werewolf_count = args.werewolves
    other_roles = player_count - werewolf_count

    role_dist = {RoleType.WEREWOLF: werewolf_count}

    if other_roles >= 3:
        role_dist[RoleType.SEER] = 1
        role_dist[RoleType.WITCH] = 1
        role_dist[RoleType.GUARD] = 1
        role_dist[RoleType.VILLAGER] = other_roles - 3
    elif other_roles >= 2:
        role_dist[RoleType.SEER] = 1
        role_dist[RoleType.VILLAGER] = other_roles - 1
    else:
        role_dist[RoleType.VILLAGER] = other_roles

    config = GameConfig(
        player_names=[f"Player{i}" for i in range(1, player_count + 1)],
        role_distribution=role_dist,
        speech_rounds=args.speech_rounds,
        mode="llm",
    )

    print(f"Config: {player_count} players, {werewolf_count} werewolves")
    print(f"Roles: {role_dist}")

    cli = WerewolfCLI(verbose=True)
    await cli.start(config)


if __name__ == "__main__":
    asyncio.run(main())
