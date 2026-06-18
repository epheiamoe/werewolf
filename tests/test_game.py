import pytest
from src.werewolf.models.game import (
    GameState,
    GameConfig,
    Player,
    Role,
    RoleType,
    Camp,
    Phase,
    Message,
)
from src.werewolf.tools.definitions import (
    get_tools_for_phase,
    validate_tool_call,
    execute_tool,
    TOOL_DEFINITIONS,
)


class TestRole:
    def test_role_from_type_villager(self):
        role = Role.from_type(RoleType.VILLAGER)
        assert role.camp == Camp.VILLAGER
        assert role.role_type == RoleType.VILLAGER
        assert len(role.skills) == 0

    def test_role_from_type_werewolf(self):
        role = Role.from_type(RoleType.WEREWOLF)
        assert role.camp == Camp.WEREWOLF
        assert role.role_type == RoleType.WEREWOLF
        assert len(role.skills) == 1
        assert role.skills[0].name == "杀人"

    def test_role_from_type_seer(self):
        role = Role.from_type(RoleType.SEER)
        assert role.camp == Camp.VILLAGER
        assert role.role_type == RoleType.SEER
        assert len(role.skills) == 1
        assert role.skills[0].name == "查验"

    def test_role_from_type_witch(self):
        role = Role.from_type(RoleType.WITCH)
        assert role.camp == Camp.VILLAGER
        assert role.role_type == RoleType.WITCH
        assert len(role.skills) == 2
        skill_names = [s.name for s in role.skills]
        assert "解药" in skill_names
        assert "毒药" in skill_names

    def test_role_from_type_guard(self):
        role = Role.from_type(RoleType.GUARD)
        assert role.camp == Camp.VILLAGER
        assert role.role_type == RoleType.GUARD
        assert len(role.skills) == 1
        assert role.skills[0].name == "守护"

    def test_role_from_type_hunter(self):
        role = Role.from_type(RoleType.HUNTER)
        assert role.camp == Camp.VILLAGER
        assert role.role_type == RoleType.HUNTER
        assert len(role.skills) == 1
        assert role.skills[0].name == "开枪"


class TestPlayer:
    def test_player_initialization(self):
        role = Role.from_type(RoleType.WEREWOLF)
        player = Player(id=1, name="测试玩家", role=role)
        assert player.id == 1
        assert player.name == "测试玩家"
        assert player.alive is True
        assert player.role == role
        assert player.can_use_skill("杀人") is True

    def test_player_use_skill(self):
        role = Role.from_type(RoleType.WITCH)
        player = Player(id=1, name="测试玩家", role=role)
        assert player.can_use_skill("解药") is True
        assert player.can_use_skill("毒药") is True
        player.use_skill("解药")
        assert player.can_use_skill("解药") is False
        assert player.can_use_skill("毒药") is True


class TestGameState:
    def test_game_state_initialization(self):
        state = GameState()
        assert state.phase == Phase.INIT
        assert state.round == 0
        assert state.day == 0
        assert len(state.players) == 0

    def test_get_alive_players(self):
        role = Role.from_type(RoleType.VILLAGER)
        players = [
            Player(id=1, name="玩家1", role=role, alive=True),
            Player(id=2, name="玩家2", role=role, alive=True),
            Player(id=3, name="玩家3", role=role, alive=False),
        ]
        state = GameState(players=players)
        alive = state.get_alive_players()
        assert len(alive) == 2
        assert alive[0].id == 1
        assert alive[1].id == 2

    def test_get_alive_player_ids(self):
        role = Role.from_type(RoleType.VILLAGER)
        players = [
            Player(id=1, name="玩家1", role=role, alive=True),
            Player(id=2, name="玩家2", role=role, alive=False),
            Player(id=3, name="玩家3", role=role, alive=True),
        ]
        state = GameState(players=players)
        alive_ids = state.get_alive_player_ids()
        assert alive_ids == [1, 3]

    def test_get_player_by_id(self):
        role = Role.from_type(RoleType.VILLAGER)
        players = [
            Player(id=1, name="玩家1", role=role),
            Player(id=2, name="玩家2", role=role),
        ]
        state = GameState(players=players)
        player = state.get_player_by_id(1)
        assert player is not None
        assert player.name == "玩家1"
        player = state.get_player_by_id(999)
        assert player is None

    def test_werewolf_count(self):
        players = [
            Player(id=1, name="玩家1", role=Role.from_type(RoleType.WEREWOLF)),
            Player(id=2, name="玩家2", role=Role.from_type(RoleType.WEREWOLF)),
            Player(id=3, name="玩家3", role=Role.from_type(RoleType.VILLAGER)),
        ]
        state = GameState(players=players)
        assert state.werewolf_count() == 2

    def test_villager_count(self):
        players = [
            Player(id=1, name="玩家1", role=Role.from_type(RoleType.WEREWOLF)),
            Player(id=2, name="玩家2", role=Role.from_type(RoleType.VILLAGER)),
            Player(id=3, name="玩家3", role=Role.from_type(RoleType.SEER)),
        ]
        state = GameState(players=players)
        assert state.villager_count() == 2

    def test_check_game_over_no_werewolves(self):
        players = [
            Player(
                id=1, name="玩家1", role=Role.from_type(RoleType.WEREWOLF), alive=False
            ),
            Player(id=2, name="玩家2", role=Role.from_type(RoleType.VILLAGER)),
            Player(id=3, name="玩家3", role=Role.from_type(RoleType.SEER)),
        ]
        state = GameState(players=players)
        assert state.check_game_over() is True
        assert state.winner == Camp.VILLAGER

    def test_check_game_over_werewolves_win(self):
        players = [
            Player(id=1, name="玩家1", role=Role.from_type(RoleType.WEREWOLF)),
            Player(id=2, name="玩家2", role=Role.from_type(RoleType.WEREWOLF)),
            Player(id=3, name="玩家3", role=Role.from_type(RoleType.VILLAGER)),
        ]
        state = GameState(players=players)
        assert state.check_game_over() is True
        assert state.winner == Camp.WEREWOLF


class TestToolDefinitions:
    def test_tool_definitions_exist(self):
        assert "speak" in TOOL_DEFINITIONS
        assert "vote" in TOOL_DEFINITIONS
        assert "kill" in TOOL_DEFINITIONS
        assert "check" in TOOL_DEFINITIONS
        assert "guard" in TOOL_DEFINITIONS
        assert "use_potion" in TOOL_DEFINITIONS

    def test_get_tools_for_phase_speech(self):
        role = Role.from_type(RoleType.VILLAGER)
        player = Player(id=1, name="测试", role=role)
        tools = get_tools_for_phase(Phase.DAY_SPEECH, player)
        assert len(tools) == 1
        assert tools[0]["function"]["name"] == "speak"

    def test_get_tools_for_phase_vote(self):
        role = Role.from_type(RoleType.VILLAGER)
        player = Player(id=1, name="测试", role=role)
        tools = get_tools_for_phase(Phase.DAY_VOTE, player)
        assert len(tools) == 1
        assert tools[0]["function"]["name"] == "vote"

    def test_get_tools_for_phase_werewolf_night(self):
        role = Role.from_type(RoleType.WEREWOLF)
        player = Player(id=1, name="测试", role=role)
        tools = get_tools_for_phase(Phase.NIGHT_WEREWOLF, player)
        assert len(tools) == 1
        assert tools[0]["function"]["name"] == "kill"

    def test_get_tools_for_phase_seer_night(self):
        role = Role.from_type(RoleType.SEER)
        player = Player(id=1, name="测试", role=role)
        tools = get_tools_for_phase(Phase.NIGHT_SEER, player)
        assert len(tools) == 1
        assert tools[0]["function"]["name"] == "check"

    def test_get_tools_for_phase_guard_night(self):
        role = Role.from_type(RoleType.GUARD)
        player = Player(id=1, name="测试", role=role)
        tools = get_tools_for_phase(Phase.NIGHT_GUARD, player)
        assert len(tools) == 1
        assert tools[0]["function"]["name"] == "guard"

    def test_get_tools_for_phase_witch_night(self):
        role = Role.from_type(RoleType.WITCH)
        player = Player(id=1, name="测试", role=role)
        tools = get_tools_for_phase(Phase.NIGHT_WITCH, player)
        assert len(tools) == 1
        assert tools[0]["function"]["name"] == "use_potion"


class TestValidateToolCall:
    def test_validate_speak_valid(self):
        role = Role.from_type(RoleType.VILLAGER)
        player = Player(id=1, name="测试", role=role)
        state = GameState(players=[player])
        valid, error = validate_tool_call(
            "speak", {"content": "测试"}, Phase.DAY_SPEECH, player, state
        )
        assert valid is True

    def test_validate_speak_wrong_phase(self):
        role = Role.from_type(RoleType.VILLAGER)
        player = Player(id=1, name="测试", role=role)
        state = GameState(players=[player])
        valid, error = validate_tool_call(
            "speak", {"content": "测试"}, Phase.DAY_VOTE, player, state
        )
        assert valid is False
        assert "不是发言阶段" in error

    def test_validate_vote_valid(self):
        role = Role.from_type(RoleType.VILLAGER)
        players = [
            Player(id=1, name="玩家1", role=role),
            Player(id=2, name="玩家2", role=role),
        ]
        state = GameState(players=players)
        valid, error = validate_tool_call(
            "vote", {"target": 2}, Phase.DAY_VOTE, players[0], state
        )
        assert valid is True

    def test_validate_vote_dead_player(self):
        role = Role.from_type(RoleType.VILLAGER)
        players = [
            Player(id=1, name="玩家1", role=role),
            Player(id=2, name="玩家2", role=role, alive=False),
        ]
        state = GameState(players=players)
        valid, error = validate_tool_call(
            "vote", {"target": 2}, Phase.DAY_VOTE, players[0], state
        )
        assert valid is False
        assert "不存在或已死亡" in error

    def test_validate_kill_valid(self):
        role = Role.from_type(RoleType.WEREWOLF)
        players = [
            Player(id=1, name="玩家1", role=role),
            Player(id=2, name="玩家2", role=role),
        ]
        state = GameState(players=players)
        valid, error = validate_tool_call(
            "kill", {"target": 2}, Phase.NIGHT_WEREWOLF, players[0], state
        )
        assert valid is True

    def test_validate_kill_not_werewolf(self):
        role = Role.from_type(RoleType.VILLAGER)
        players = [
            Player(id=1, name="玩家1", role=role),
            Player(id=2, name="玩家2", role=role),
        ]
        state = GameState(players=players)
        valid, error = validate_tool_call(
            "kill", {"target": 2}, Phase.NIGHT_WEREWOLF, players[0], state
        )
        assert valid is False
        assert "不是狼人" in error

    def test_validate_kill_self(self):
        role = Role.from_type(RoleType.WEREWOLF)
        players = [
            Player(id=1, name="玩家1", role=role),
            Player(id=2, name="玩家2", role=role),
        ]
        state = GameState(players=players)
        valid, error = validate_tool_call(
            "kill", {"target": 1}, Phase.NIGHT_WEREWOLF, players[0], state
        )
        assert valid is False
        assert "不能自杀" in error

    def test_validate_guard_valid(self):
        role = Role.from_type(RoleType.GUARD)
        players = [
            Player(id=1, name="玩家1", role=role),
            Player(id=2, name="玩家2", role=role),
        ]
        state = GameState(players=players)
        valid, error = validate_tool_call(
            "guard", {"target": 2}, Phase.NIGHT_GUARD, players[0], state
        )
        assert valid is True

    def test_validate_guard_same_target_twice(self):
        role = Role.from_type(RoleType.GUARD)
        players = [
            Player(id=1, name="玩家1", role=role),
            Player(id=2, name="玩家2", role=role),
        ]
        state = GameState(players=players, last_guard_target=2)
        valid, error = validate_tool_call(
            "guard", {"target": 2}, Phase.NIGHT_GUARD, players[0], state
        )
        assert valid is False
        assert "不能连续两晚守护同一人" in error

    def test_validate_use_potion_antidote_valid(self):
        role = Role.from_type(RoleType.WITCH)
        players = [
            Player(id=1, name="玩家1", role=role),
            Player(id=2, name="玩家2", role=role),
        ]
        state = GameState(players=players)
        valid, error = validate_tool_call(
            "use_potion",
            {"type": "antidote", "target": 2},
            Phase.NIGHT_WITCH,
            players[0],
            state,
        )
        assert valid is True

    def test_validate_use_potion_antidote_self(self):
        role = Role.from_type(RoleType.WITCH)
        players = [
            Player(id=1, name="玩家1", role=role),
            Player(id=2, name="玩家2", role=role),
        ]
        state = GameState(players=players)
        valid, error = validate_tool_call(
            "use_potion",
            {"type": "antidote", "target": 1},
            Phase.NIGHT_WITCH,
            players[0],
            state,
        )
        assert valid is False
        assert "不能自救" in error


class TestExecuteTool:
    def test_execute_speak(self):
        role = Role.from_type(RoleType.VILLAGER)
        player = Player(id=1, name="测试", role=role)
        state = GameState()
        result = execute_tool("speak", {"content": "测试发言"}, player, state)
        assert result["success"] is True
        assert result["content"] == "测试发言"

    def test_execute_kill(self):
        role = Role.from_type(RoleType.WEREWOLF)
        player = Player(id=1, name="狼人", role=role)
        victim = Player(id=2, name="受害者")
        state = GameState(players=[player, victim])
        result = execute_tool("kill", {"target": 2}, player, state)
        assert result["success"] is True
        assert 2 in state.night_deaths

    def test_execute_check_werewolf(self):
        role_seer = Role.from_type(RoleType.SEER)
        role_wolf = Role.from_type(RoleType.WEREWOLF)
        seer = Player(id=1, name="预言家", role=role_seer)
        wolf = Player(id=2, name="狼人", role=role_wolf)
        state = GameState(players=[seer, wolf])
        result = execute_tool("check", {"target": 2}, seer, state)
        assert result["success"] is True
        assert result["is_werewolf"] is True

    def test_execute_check_villager(self):
        role_seer = Role.from_type(RoleType.SEER)
        role_villager = Role.from_type(RoleType.VILLAGER)
        seer = Player(id=1, name="预言家", role=role_seer)
        villager = Player(id=2, name="平民", role=role_villager)
        state = GameState(players=[seer, villager])
        result = execute_tool("check", {"target": 2}, seer, state)
        assert result["success"] is True
        assert result["is_werewolf"] is False

    def test_execute_guard(self):
        role = Role.from_type(RoleType.GUARD)
        player = Player(id=1, name="守卫", role=role)
        state = GameState(players=[player])
        result = execute_tool("guard", {"target": 2}, player, state)
        assert result["success"] is True
        assert player.guard_target == 2

    def test_execute_use_potion_antidote(self):
        role = Role.from_type(RoleType.WITCH)
        witch = Player(id=1, name="女巫", role=role)
        victim = Player(id=2, name="受害者")
        state = GameState(players=[witch, victim], night_deaths=[2])
        result = execute_tool(
            "use_potion", {"type": "antidote", "target": 2}, witch, state
        )
        assert result["success"] is True
        assert 2 not in state.night_deaths
        assert state.witch_antidote_used is True

    def test_execute_use_potion_poison(self):
        role = Role.from_type(RoleType.WITCH)
        witch = Player(id=1, name="女巫", role=role)
        target = Player(id=2, name="目标")
        state = GameState(players=[witch, target])
        result = execute_tool(
            "use_potion", {"type": "poison", "target": 2}, witch, state
        )
        assert result["success"] is True
        assert 2 in state.night_deaths
