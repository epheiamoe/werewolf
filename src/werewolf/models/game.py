from enum import Enum
from typing import List, Optional, Dict, Any
from dataclasses import dataclass, field


class Camp(str, Enum):
    VILLAGER = "villager"
    WEREWOLF = "werewolf"


class RoleType(str, Enum):
    VILLAGER = "villager"
    WEREWOLF = "werewolf"
    SEER = "seer"
    WITCH = "witch"
    GUARD = "guard"
    HUNTER = "hunter"


class Phase(str, Enum):
    INIT = "init"
    NIGHT_WEREWOLF = "night_werewolf"
    NIGHT_SEER = "night_seer"
    NIGHT_WITCH = "night_witch"
    NIGHT_GUARD = "night_guard"
    DAY_SPEECH = "day_speech"
    DAY_VOTE = "day_vote"
    DAY_SPEECH_SUMMARY = "day_speech_summary"
    GAME_OVER = "game_over"


class SkillType(str, Enum):
    KILL = "kill"
    CHECK = "check"
    USE_ANTIDOTE = "use_antidote"
    USE_POISON = "use_poison"
    GUARD = "guard"
    SHOOT = "shoot"


@dataclass
class Skill:
    name: str
    skill_type: SkillType
    phase: Phase
    max_uses: int = 1
    description: str = ""


@dataclass
class Role:
    role_type: RoleType
    camp: Camp
    skills: List[Skill] = field(default_factory=list)
    description: str = ""

    @classmethod
    def from_type(cls, role_type: RoleType) -> "Role":
        skills = []
        if role_type == RoleType.WEREWOLF:
            skills = [
                Skill(
                    "杀人",
                    SkillType.KILL,
                    Phase.NIGHT_WEREWOLF,
                    description="每晚选择一名玩家杀害",
                )
            ]
        elif role_type == RoleType.SEER:
            skills = [
                Skill(
                    "查验",
                    SkillType.CHECK,
                    Phase.NIGHT_SEER,
                    description="每晚可以查验一名玩家的身份",
                )
            ]
        elif role_type == RoleType.WITCH:
            skills = [
                Skill(
                    "解药",
                    SkillType.USE_ANTIDOTE,
                    Phase.NIGHT_WITCH,
                    description="使用解药救当晚被杀的人",
                ),
                Skill(
                    "毒药",
                    SkillType.USE_POISON,
                    Phase.NIGHT_WITCH,
                    description="使用毒药毒杀一名玩家",
                ),
            ]
        elif role_type == RoleType.GUARD:
            skills = [
                Skill(
                    "守护",
                    SkillType.GUARD,
                    Phase.NIGHT_GUARD,
                    description="每晚守护一名玩家，不能连续守护同一人",
                )
            ]
        elif role_type == RoleType.HUNTER:
            skills = [
                Skill(
                    "开枪",
                    SkillType.SHOOT,
                    Phase.DAY_VOTE,
                    description="死亡时开枪带走一名玩家",
                )
            ]
        elif role_type == RoleType.VILLAGER:
            skills = []

        camp_map = {
            RoleType.VILLAGER: Camp.VILLAGER,
            RoleType.WEREWOLF: Camp.WEREWOLF,
            RoleType.SEER: Camp.VILLAGER,
            RoleType.WITCH: Camp.VILLAGER,
            RoleType.GUARD: Camp.VILLAGER,
            RoleType.HUNTER: Camp.VILLAGER,
        }

        descriptions = {
            RoleType.VILLAGER: "平民，没有任何特殊技能。",
            RoleType.WEREWOLF: "狼人，每晚可以杀害一名玩家。",
            RoleType.SEER: "预言家，每晚可以查验一名玩家的身份。",
            RoleType.WITCH: "女巫，拥有解药和毒药各一瓶。",
            RoleType.GUARD: "守卫，每晚可以守护一名玩家。",
            RoleType.HUNTER: "猎人，死亡时可以开枪带走一名玩家。",
        }

        return cls(
            role_type=role_type,
            camp=camp_map[role_type],
            skills=skills,
            description=descriptions.get(role_type, ""),
        )


@dataclass
class Player:
    id: int
    name: str
    role: Optional[Role] = None
    alive: bool = True
    skill_status: Dict[str, int] = field(default_factory=dict)
    guard_target: Optional[int] = None
    is_human: bool = False

    def __post_init__(self):
        if self.role:
            for skill in self.role.skills:
                self.skill_status[skill.name] = skill.max_uses

    def use_skill(self, skill_name: str) -> bool:
        if self.skill_status.get(skill_name, 0) > 0:
            self.skill_status[skill_name] -= 1
            return True
        return False

    def can_use_skill(self, skill_name: str) -> bool:
        return self.skill_status.get(skill_name, 0) > 0


@dataclass
class Message:
    role: str
    content: str
    tool_calls: Optional[List[Dict[str, Any]]] = None
    tool_call_id: Optional[str] = None
    name: Optional[str] = None


@dataclass
class GameConfig:
    player_names: List[str]
    role_distribution: Dict[RoleType, int]
    speech_rounds: int = 4
    mode: str = "llm"


@dataclass
class GameState:
    phase: Phase = Phase.INIT
    round: int = 0
    day: int = 0
    players: List[Player] = field(default_factory=list)
    player_messages: Dict[int, List[Message]] = field(default_factory=dict)
    night_deaths: List[int] = field(default_factory=list)
    last_guard_target: Optional[int] = None
    witch_antidote_used: bool = False
    hunter_can_shoot: bool = False
    hunter_target: Optional[int] = None
    speech_records: List[Dict[str, Any]] = field(default_factory=list)
    events: List[Dict[str, Any]] = field(default_factory=list)
    winner: Optional[Camp] = None
    config: Optional[GameConfig] = None

    def get_alive_players(self) -> List[Player]:
        return [p for p in self.players if p.alive]

    def get_alive_player_ids(self) -> List[int]:
        return [p.id for p in self.get_alive_players()]

    def get_player_by_id(self, player_id: int) -> Optional[Player]:
        for p in self.players:
            if p.id == player_id:
                return p
        return None

    def werewolf_count(self) -> int:
        return sum(
            1
            for p in self.players
            if p.role and p.role.camp == Camp.WEREWOLF and p.alive
        )

    def villager_count(self) -> int:
        return sum(
            1
            for p in self.players
            if p.role and p.role.camp == Camp.VILLAGER and p.alive
        )

    def check_game_over(self) -> bool:
        werewolves = self.werewolf_count()
        villagers = self.villager_count()

        if werewolves == 0:
            self.winner = Camp.VILLAGER
            self.phase = Phase.GAME_OVER
            return True
        if werewolves > villagers:
            self.winner = Camp.WEREWOLF
            self.phase = Phase.GAME_OVER
            return True
        return False
