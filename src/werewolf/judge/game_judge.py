import asyncio
import uuid
from typing import List, Dict, Any, Optional, Callable
from ..models.game import (
    GameState,
    GameConfig,
    Phase,
    Player,
    Role,
    RoleType,
    Camp,
    Message,
)
from ..tools.definitions import (
    get_tools_for_phase,
    validate_tool_call,
    execute_tool,
    TOOL_DEFINITIONS,
)
from ..agents.player import BasePlayerAgent, LLMPlayerAgent, HumanPlayerAgent


class Judge:
    def __init__(self, config: GameConfig, llm_factory: Callable):
        self.config = config
        self.llm_factory = llm_factory
        self.game_state = GameState(config=config)
        self.agents: Dict[int, BasePlayerAgent] = {}
        self.event_handlers: List[Callable] = []
        self.speech_round: int = 0
        self.current_speech_targets: List[int] = []

    def register_event_handler(self, handler: Callable):
        self.event_handlers.append(handler)

    async def broadcast_event(self, event: Dict[str, Any]):
        for handler in self.event_handlers:
            await handler(event)
        self.game_state.events.append(event)

    async def setup_game(self):
        players = []
        role_list = []

        for role_type, count in self.config.role_distribution.items():
            for _ in range(count):
                role_list.append(Role.from_type(role_type))

        import random

        random.shuffle(role_list)

        for i, name in enumerate(self.config.player_names):
            role = (
                role_list[i]
                if i < len(role_list)
                else Role.from_type(RoleType.VILLAGER)
            )
            player = Player(
                id=i + 1,
                name=name,
                role=role,
                is_human=(i == 0 and self.config.mode == "human"),
            )
            players.append(player)

        self.game_state.players = players

        for player in players:
            if player.is_human:
                self.agents[player.id] = HumanPlayerAgent(player)
            else:
                llm_client = self.llm_factory()
                self.agents[player.id] = LLMPlayerAgent(player, llm_client)

            self.game_state.player_messages[player.id] = []

        await self.broadcast_event(
            {
                "type": "game_start",
                "players": [
                    {"id": p.id, "name": p.name, "role": p.role.role_type.value}
                    for p in players
                ],
            }
        )

        for player in players:
            role_reveal_msg = Message(
                role="user",
                content=f"游戏开始！你是玩家 {player.id} ({player.name})，你的角色是 {player.role.role_type.value}。{player.role.description}",
            )
            self.agents[player.id].add_message(role_reveal_msg)
            self.game_state.player_messages[player.id].append(role_reveal_msg)

        await self.broadcast_event(
            {"type": "phase_change", "phase": "night_start", "day": 1}
        )
        self.game_state.phase = Phase.NIGHT_WEREWOLF
        self.game_state.day = 1

    async def process_night_phase(self, phase: Phase):
        alive_players = self.game_state.get_alive_players()

        if phase == Phase.NIGHT_WEREWOLF:
            werewolves = [
                p for p in alive_players if p.role.role_type == RoleType.WEREWOLF
            ]
            if werewolves:
                await self.broadcast_event(
                    {
                        "type": "night_phase",
                        "phase": "werewolf_discuss",
                        "players": [p.id for p in werewolves],
                    }
                )

                import random

                # 狼人协商阶段 2-3 轮
                discuss_rounds = 2

                for round_idx in range(discuss_rounds):
                    discuss_msg = Message(
                        role="user",
                        content=f"狼人夜间协商第 {round_idx + 1} 轮：请使用 speak 工具交换情报（昨晚查验信息、身份分析等）。协商结束后，系统将随机指定一名狼人执行杀人。",
                    )

                    for wolf in werewolves:
                        self.agents[wolf.id].add_message(discuss_msg)
                        self.game_state.player_messages[wolf.id].append(discuss_msg)

                    for wolf in werewolves:
                        tools = [
                            {
                                "type": "function",
                                "function": {
                                    "name": "speak",
                                    "description": "狼人之间交换情报",
                                    "parameters": {
                                        "type": "object",
                                        "properties": {
                                            "content": {
                                                "type": "string",
                                                "description": "发言内容",
                                            }
                                        },
                                        "required": ["content"],
                                    },
                                },
                            }
                        ]

                        action = await self.agents[wolf.id].act(tools, self.game_state)

                        content = ""
                        if (
                            action
                            and "tool_name" in action
                            and action["tool_name"] == "speak"
                        ):
                            content = action["arguments"].get("content", "")

                            tool_msg = Message(
                                role="tool",
                                content=f"协商发言: {content}",
                                tool_call_id=action["tool_call_id"],
                                name="speak",
                            )
                            for w in werewolves:
                                self.agents[w.id].add_message(tool_msg)
                                self.game_state.player_messages[w.id].append(tool_msg)

                # 随机选择执行杀人的狼人
                killer = random.choice(werewolves)

                kill_msg = Message(
                    role="user",
                    content=f"你是今晚的杀人执行者（由系统随机指定）。请使用 kill 工具决定今晚杀害的玩家。",
                )
                self.agents[killer.id].add_message(kill_msg)
                self.game_state.player_messages[killer.id].append(kill_msg)

                await self.broadcast_event(
                    {
                        "type": "night_phase",
                        "phase": "werewolf_kill",
                        "players": [p.id for p in werewolves],
                        "killer": killer.id,
                    }
                )

                tools = get_tools_for_phase(phase, killer)
                action = await self.agents[killer.id].act(tools, self.game_state)

                targets = []
                if action and "tool_name" in action:
                    valid, error = validate_tool_call(
                        action["tool_name"],
                        action["arguments"],
                        phase,
                        killer,
                        self.game_state,
                    )
                    if valid:
                        result = execute_tool(
                            action["tool_name"],
                            action["arguments"],
                            killer,
                            self.game_state,
                        )
                        tool_msg = Message(
                            role="tool",
                            content=str(result),
                            tool_call_id=action["tool_call_id"],
                            name=action["tool_name"],
                        )
                        self.agents[killer.id].add_message(tool_msg)
                        self.game_state.player_messages[killer.id].append(tool_msg)
                        if action["tool_name"] == "kill":
                            targets.append(action["arguments"]["target"])
                    else:
                        error_msg = Message(
                            role="user", content=f"非法操作: {error}，请重新选择。"
                        )
                        self.agents[killer.id].add_message(error_msg)

                if not targets:
                    targets = [alive_players[0].id]
                self.game_state.night_deaths = targets

        elif phase == Phase.NIGHT_SEER:
            seers = [p for p in alive_players if p.role.role_type == RoleType.SEER]
            for seer in seers:
                await self.broadcast_event(
                    {"type": "night_phase", "phase": "seer", "player": seer.id}
                )
                tools = get_tools_for_phase(phase, seer)
                action = await self.agents[seer.id].act(tools, self.game_state)

                if action and "tool_name" in action:
                    valid, error = validate_tool_call(
                        action["tool_name"],
                        action["arguments"],
                        phase,
                        seer,
                        self.game_state,
                    )
                    if valid:
                        result = execute_tool(
                            action["tool_name"],
                            action["arguments"],
                            seer,
                            self.game_state,
                        )
                        tool_msg = Message(
                            role="tool",
                            content=str(result),
                            tool_call_id=action["tool_call_id"],
                            name=action["tool_name"],
                        )
                        self.agents[seer.id].add_message(tool_msg)
                        self.game_state.player_messages[seer.id].append(tool_msg)
                    else:
                        error_msg = Message(
                            role="user", content=f"非法操作: {error}，请重新选择。"
                        )
                        self.agents[seer.id].add_message(error_msg)

        elif phase == Phase.NIGHT_GUARD:
            guards = [p for p in alive_players if p.role.role_type == RoleType.GUARD]
            for guard in guards:
                await self.broadcast_event(
                    {"type": "night_phase", "phase": "guard", "player": guard.id}
                )
                tools = get_tools_for_phase(phase, guard)
                action = await self.agents[guard.id].act(tools, self.game_state)

                if action and "tool_name" in action:
                    valid, error = validate_tool_call(
                        action["tool_name"],
                        action["arguments"],
                        phase,
                        guard,
                        self.game_state,
                    )
                    if valid:
                        result = execute_tool(
                            action["tool_name"],
                            action["arguments"],
                            guard,
                            self.game_state,
                        )
                        tool_msg = Message(
                            role="tool",
                            content=str(result),
                            tool_call_id=action["tool_call_id"],
                            name=action["tool_name"],
                        )
                        self.agents[guard.id].add_message(tool_msg)
                        self.game_state.player_messages[guard.id].append(tool_msg)
                        if action["tool_name"] == "guard":
                            self.game_state.last_guard_target = action["arguments"][
                                "target"
                            ]
                    else:
                        error_msg = Message(
                            role="user", content=f"非法操作: {error}，请重新选择。"
                        )
                        self.agents[guard.id].add_message(error_msg)

        elif phase == Phase.NIGHT_WITCH:
            witches = [p for p in alive_players if p.role.role_type == RoleType.WITCH]
            for witch in witches:
                await self.broadcast_event(
                    {"type": "night_phase", "phase": "witch", "player": witch.id}
                )
                tools = get_tools_for_phase(phase, witch)
                action = await self.agents[witch.id].act(tools, self.game_state)

                if action and "tool_name" in action:
                    valid, error = validate_tool_call(
                        action["tool_name"],
                        action["arguments"],
                        phase,
                        witch,
                        self.game_state,
                    )
                    if valid:
                        result = execute_tool(
                            action["tool_name"],
                            action["arguments"],
                            witch,
                            self.game_state,
                        )
                        tool_msg = Message(
                            role="tool",
                            content=str(result),
                            tool_call_id=action["tool_call_id"],
                            name=action["tool_name"],
                        )
                        self.agents[witch.id].add_message(tool_msg)
                        self.game_state.player_messages[witch.id].append(tool_msg)
                    else:
                        error_msg = Message(
                            role="user", content=f"非法操作: {error}，请重新选择。"
                        )
                        self.agents[witch.id].add_message(error_msg)

    async def process_speech_phase(self) -> List[Dict[str, Any]]:
        alive_players = self.game_state.get_alive_players()
        self.speech_round += 1

        await self.broadcast_event(
            {
                "type": "speech_round_start",
                "round": self.speech_round,
                "players": [p.id for p in alive_players],
            }
        )

        speeches = []
        speech_msg = Message(
            role="user",
            content=f"第 {self.speech_round} 轮发言开始，请使用 speak 工具发言。",
        )

        for player in alive_players:
            self.agents[player.id].add_message(speech_msg)
            self.game_state.player_messages[player.id].append(speech_msg)

        for player in alive_players:
            tools = get_tools_for_phase(Phase.DAY_SPEECH, player)
            action = await self.agents[player.id].act(tools, self.game_state)

            content = ""
            tool_call_id = str(uuid.uuid4())

            if action and "tool_name" in action:
                valid, error = validate_tool_call(
                    action["tool_name"],
                    action["arguments"],
                    Phase.DAY_SPEECH,
                    player,
                    self.game_state,
                )
                if valid:
                    result = execute_tool(
                        action["tool_name"],
                        action["arguments"],
                        player,
                        self.game_state,
                    )
                    content = result.get("content", "")

                    tool_msg = Message(
                        role="tool",
                        content=str(result),
                        tool_call_id=action["tool_call_id"],
                        name=action["tool_name"],
                    )
                    self.agents[player.id].add_message(tool_msg)
                    self.game_state.player_messages[player.id].append(tool_msg)
                else:
                    error_msg = Message(
                        role="user", content=f"非法操作: {error}，请重新选择。"
                    )
                    self.agents[player.id].add_message(error_msg)

            speeches.append(
                {"player": player.id, "content": content, "tool_call_id": tool_call_id}
            )

        summary = {
            "round": self.speech_round,
            "speeches": [
                {"player": s["player"], "content": s["content"]} for s in speeches
            ],
        }

        summary_msg = Message(
            role="user", content=f"第 {self.speech_round} 轮发言汇总:\n{summary}"
        )
        for player in alive_players:
            self.agents[player.id].add_message(summary_msg)
            self.game_state.player_messages[player.id].append(summary_msg)

        await self.broadcast_event({"type": "speech_summary", "summary": summary})
        self.game_state.speech_records.append(summary)

        return speeches

    async def process_vote_phase(self) -> Optional[int]:
        alive_players = self.game_state.get_alive_players()

        await self.broadcast_event(
            {"type": "vote_start", "players": [p.id for p in alive_players]}
        )

        votes: Dict[int, int] = {}
        for player in alive_players:
            votes[player.id] = 0

        for player in alive_players:
            tools = get_tools_for_phase(Phase.DAY_VOTE, player)
            action = await self.agents[player.id].act(tools, self.game_state)

            if action and "tool_name" in action:
                valid, error = validate_tool_call(
                    action["tool_name"],
                    action["arguments"],
                    Phase.DAY_VOTE,
                    player,
                    self.game_state,
                )
                if valid:
                    target = action["arguments"]["target"]
                    votes[target] = votes.get(target, 0) + 1

                    result = {"success": True, "target": target}
                    tool_msg = Message(
                        role="tool",
                        content=str(result),
                        tool_call_id=action["tool_call_id"],
                        name=action["tool_name"],
                    )
                    self.agents[player.id].add_message(tool_msg)
                    self.game_state.player_messages[player.id].append(tool_msg)
                else:
                    error_msg = Message(
                        role="user", content=f"非法操作: {error}，请重新选择。"
                    )
                    self.agents[player.id].add_message(error_msg)

        max_votes = max(votes.values()) if votes else 0
        candidates = [pid for pid, v in votes.items() if v == max_votes]

        await self.broadcast_event(
            {"type": "vote_result", "votes": votes, "max_votes": max_votes}
        )

        if len(candidates) == 1:
            return candidates[0]
        return None

    async def execute_night_deaths(self):
        deaths = list(self.game_state.night_deaths)

        guarded = [
            p.guard_target
            for p in self.game_state.players
            if p.guard_target and p.alive
        ]
        for death_id in list(deaths):
            if death_id in guarded:
                deaths.remove(death_id)

        for player in self.game_state.players:
            if player.id in deaths and player.alive:
                player.alive = False

        if deaths:
            await self.broadcast_event({"type": "night_deaths", "players": deaths})
        else:
            await self.broadcast_event({"type": "night_deaths", "players": []})

        self.game_state.night_deaths = []
        return deaths

    async def eliminate_player(self, player_id: int):
        player = self.game_state.get_player_by_id(player_id)
        if not player or not player.alive:
            return

        if player.role.role_type == RoleType.HUNTER:
            await self.broadcast_event(
                {"type": "hunter_death", "player": player_id, "can_shoot": True}
            )
            self.game_state.hunter_can_shoot = True
            self.game_state.hunter_target = player_id
        else:
            player.alive = False
            await self.broadcast_event(
                {"type": "player_eliminated", "player": player_id}
            )

    async def run_game(self):
        await self.setup_game()

        while not self.game_state.check_game_over():
            night_phases = [
                Phase.NIGHT_GUARD,
                Phase.NIGHT_WEREWOLF,
                Phase.NIGHT_SEER,
                Phase.NIGHT_WITCH,
            ]

            for night_phase in night_phases:
                self.game_state.phase = night_phase
                await self.broadcast_event(
                    {"type": "phase_change", "phase": night_phase.value}
                )
                await self.process_night_phase(night_phase)
                await asyncio.sleep(0.1)

            await self.execute_night_deaths()

            if self.game_state.check_game_over():
                break

            self.game_state.day += 1
            await self.broadcast_event(
                {"type": "day_start", "day": self.game_state.day}
            )

            for round_idx in range(self.config.speech_rounds):
                await self.process_speech_phase()

            self.game_state.phase = Phase.DAY_VOTE
            await self.broadcast_event({"type": "phase_change", "phase": "vote"})

            eliminated = await self.process_vote_phase()

            if eliminated:
                await self.eliminate_player(eliminated)

            if self.game_state.check_game_over():
                break

        await self.broadcast_event(
            {
                "type": "game_over",
                "winner": self.game_state.winner.value
                if self.game_state.winner
                else None,
            }
        )

        return self.game_state.winner
