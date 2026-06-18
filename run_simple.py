#!/usr/bin/env python3
"""
Werewolf - A multiplayer werewolf game with LLM agents
"""

import sys
import asyncio
import argparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.werewolf.models.game import GameConfig, RoleType, Phase
from src.werewolf.judge.game_judge import Judge
from src.werewolf.agents.llm_client import LLMClient
from src.werewolf.recording.recorder import GameRecorder


class WerewolfCLI:
    def __init__(self):
        self.judge = None
        self.recorder = GameRecorder()

    async def start(self, config: GameConfig):
        def llm_factory():
            return LLMClient()

        self.judge = Judge(config, llm_factory)
        self.judge.register_event_handler(self.recorder.add_event)

        print("=" * 50)
        print("Werewolf Game Starting")
        print("=" * 50)

        await self.judge.setup_game()

        print("\n[Game Started]")
        for player in self.judge.game_state.players:
            role = player.role.role_type.value if player.role else "unknown"
            print(f"  Player {player.id} ({player.name}): {role}")

        max_days = 10
        current_day = 0

        while not self.judge.game_state.check_game_over() and current_day < max_days:
            current_day += 1
            print(f"\n{'=' * 50}")
            print(f"Day {current_day}")
            print(f"{'=' * 50}")

            print("\n[NIGHT] All players close your eyes...")
            await asyncio.sleep(0.5)

            night_phases = [
                (Phase.NIGHT_GUARD, "Guard"),
                (Phase.NIGHT_WEREWOLF, "Werewolf"),
                (Phase.NIGHT_SEER, "Seer"),
                (Phase.NIGHT_WITCH, "Witch"),
            ]

            for phase, name in night_phases:
                self.judge.game_state.phase = phase
                print(f"\n[NIGHT] {name}'s turn...")
                await self.judge.process_night_phase(phase)
                await asyncio.sleep(0.3)

            deaths = await self.judge.execute_night_deaths()
            if deaths:
                print(f"\n[NIGHT RESULT] Died tonight: {deaths}")
            else:
                print(f"\n[NIGHT RESULT] No deaths tonight")

            if self.judge.game_state.check_game_over():
                break

            print(f"\n[DAY {current_day}] The sun rises...")
            alive_players = self.judge.game_state.get_alive_players()
            print(f"[DAY {current_day}] Alive players: {[p.id for p in alive_players]}")

            for round_idx in range(config.speech_rounds):
                print(f"\n[SPEECH Round {round_idx + 1}]")
                await self.judge.process_speech_phase()
                await asyncio.sleep(0.2)

            print("\n[VOTE] Voting time...")
            self.judge.game_state.phase = Phase.DAY_VOTE
            eliminated = await self.judge.process_vote_phase()

            if eliminated:
                print(f"\n[VOTE RESULT] Player {eliminated} was eliminated!")
                await self.judge.eliminate_player(eliminated)
            else:
                print("\n[VOTE RESULT] Tie! No elimination.")

            await asyncio.sleep(0.3)

        print(f"\n{'=' * 50}")
        print("GAME OVER")
        print(f"{'=' * 50}")

        winner = self.judge.game_state.winner
        if winner:
            winner_name = "Werewolves" if winner.value == "werewolf" else "Villagers"
            print(f"Winner: {winner_name}")
        else:
            print("Game ended abnormally")

        filename = self.recorder.save()
        print(f"\nGame recorded to: {filename}")

        return winner


async def main():
    parser = argparse.ArgumentParser(description="Werewolf - LLM-powered werewolf game")
    parser.add_argument("--players", type=int, default=6, help="Number of players")
    parser.add_argument(
        "--werewolves", type=int, default=2, help="Number of werewolves"
    )
    parser.add_argument(
        "--speech-rounds", type=int, default=1, help="Speech rounds per day"
    )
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

    print(f"Configuration:")
    print(f"  Players: {player_count}")
    print(f"  Werewolves: {werewolf_count}")
    print(f"  Roles: {role_dist}")
    print(f"  Speech rounds: {args.speech_rounds}")

    cli = WerewolfCLI()
    await cli.start(config)


if __name__ == "__main__":
    asyncio.run(main())
