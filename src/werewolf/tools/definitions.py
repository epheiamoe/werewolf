from __future__ import annotations
from typing import List, Dict, Any, Optional, Callable, TYPE_CHECKING
from ..models.game import Phase, Player

if TYPE_CHECKING:
    from ..models.game import GameState


TOOL_DEFINITIONS = {
    "speak": {
        "type": "function",
        "function": {
            "name": "speak",
            "description": "在发言阶段发表自己的意见和看法",
            "parameters": {
                "type": "object",
                "properties": {
                    "content": {"type": "string", "description": "发言内容"}
                },
                "required": ["content"],
            },
        },
    },
    "vote": {
        "type": "function",
        "function": {
            "name": "vote",
            "description": "投票放逐一名玩家",
            "parameters": {
                "type": "object",
                "properties": {
                    "target": {"type": "integer", "description": "目标玩家编号"}
                },
                "required": ["target"],
            },
        },
    },
    "kill": {
        "type": "function",
        "function": {
            "name": "kill",
            "description": "狼人选择杀害一名玩家",
            "parameters": {
                "type": "object",
                "properties": {
                    "target": {"type": "integer", "description": "目标玩家编号"}
                },
                "required": ["target"],
            },
        },
    },
    "check": {
        "type": "function",
        "function": {
            "name": "check",
            "description": "预言家查验一名玩家的身份",
            "parameters": {
                "type": "object",
                "properties": {
                    "target": {"type": "integer", "description": "目标玩家编号"}
                },
                "required": ["target"],
            },
        },
    },
    "guard": {
        "type": "function",
        "function": {
            "name": "guard",
            "description": "守卫守护一名玩家（不能连续两晚守护同一人）",
            "parameters": {
                "type": "object",
                "properties": {
                    "target": {"type": "integer", "description": "目标玩家编号"}
                },
                "required": ["target"],
            },
        },
    },
    "use_potion": {
        "type": "function",
        "function": {
            "name": "use_potion",
            "description": "女巫使用解药或毒药",
            "parameters": {
                "type": "object",
                "properties": {
                    "type": {
                        "type": "string",
                        "description": "药水类型: antidote(解药) 或 poison(毒药)",
                        "enum": ["antidote", "poison"],
                    },
                    "target": {"type": "integer", "description": "目标玩家编号"},
                },
                "required": ["type", "target"],
            },
        },
    },
}


def get_tools_for_phase(phase: Phase, player: Player) -> List[Dict[str, Any]]:
    tools = []

    if phase in [Phase.DAY_SPEECH]:
        tools.append(TOOL_DEFINITIONS["speak"])
    elif phase == Phase.DAY_VOTE:
        tools.append(TOOL_DEFINITIONS["vote"])
    elif phase == Phase.NIGHT_WEREWOLF:
        if player.role and player.role.role_type.value == "werewolf":
            tools.append(TOOL_DEFINITIONS["kill"])
    elif phase == Phase.NIGHT_SEER:
        if player.role and player.role.role_type.value == "seer":
            tools.append(TOOL_DEFINITIONS["check"])
    elif phase == Phase.NIGHT_GUARD:
        if player.role and player.role.role_type.value == "guard":
            tools.append(TOOL_DEFINITIONS["guard"])
    elif phase == Phase.NIGHT_WITCH:
        if player.role and player.role.role_type.value == "witch":
            tools.append(TOOL_DEFINITIONS["use_potion"])

    return tools


def validate_tool_call(
    tool_name: str,
    arguments: Dict[str, Any],
    phase: Phase,
    player: Player,
    game_state: "GameState",
) -> tuple[bool, str]:
    alive_ids = game_state.get_alive_player_ids()
    target = arguments.get("target")

    if tool_name == "speak":
        if phase != Phase.DAY_SPEECH:
            return False, "当前不是发言阶段"
        return True, ""

    if tool_name == "vote":
        if phase != Phase.DAY_VOTE:
            return False, "当前不是投票阶段"
        if target not in alive_ids:
            return False, "目标玩家不存在或已死亡"
        return True, ""

    if tool_name == "kill":
        if phase != Phase.NIGHT_WEREWOLF:
            return False, "当前不是狼人杀人阶段"
        if player.role.role_type.value != "werewolf":
            return False, "你不是狼人"
        if target not in alive_ids:
            return False, "目标玩家不存在或已死亡"
        if target == player.id:
            return False, "不能自杀"
        return True, ""

    if tool_name == "check":
        if phase != Phase.NIGHT_SEER:
            return False, "当前不是预言家查验阶段"
        if player.role.role_type.value != "seer":
            return False, "你不是预言家"
        if target not in alive_ids:
            return False, "目标玩家不存在或已死亡"
        if target == player.id:
            return False, "不能查验自己"
        return True, ""

    if tool_name == "guard":
        if phase != Phase.NIGHT_GUARD:
            return False, "当前不是守卫守护阶段"
        if player.role.role_type.value != "guard":
            return False, "你不是守卫"
        if target not in alive_ids:
            return False, "目标玩家不存在或已死亡"
        if target == player.id:
            return False, "不能守护自己"
        if game_state.last_guard_target == target:
            return False, "不能连续两晚守护同一人"
        return True, ""

    if tool_name == "use_potion":
        if phase != Phase.NIGHT_WITCH:
            return False, "当前不是女巫用药阶段"
        if player.role.role_type.value != "witch":
            return False, "你不是女巫"
        if target not in alive_ids:
            return False, "目标玩家不存在或已死亡"

        potion_type = arguments.get("type")
        if potion_type == "antidote":
            if not player.can_use_skill("解药"):
                return False, "解药已用完"
        elif potion_type == "poison":
            if not player.can_use_skill("毒药"):
                return False, "毒药已用完"
        else:
            return False, "无效的药水类型"

        if potion_type == "antidote" and target == player.id:
            return False, "不能自救"

        return True, ""

    return False, f"未知工具: {tool_name}"


def execute_tool(
    tool_name: str, arguments: Dict[str, Any], player: Player, game_state: "GameState"
) -> Dict[str, Any]:
    if tool_name == "speak":
        return {"success": True, "content": arguments.get("content", "")}

    if tool_name == "vote":
        return {"success": True, "target": arguments.get("target")}

    if tool_name == "kill":
        target_id = arguments.get("target")
        game_state.night_deaths.append(target_id)
        return {
            "success": True,
            "target": target_id,
            "message": f"狼人选择杀害了玩家 {target_id}",
        }

    if tool_name == "check":
        target_id = arguments.get("target")
        target_player = game_state.get_player_by_id(target_id)
        if target_player and target_player.role:
            is_werewolf = target_player.role.camp.value == "werewolf"
            return {"success": True, "target": target_id, "is_werewolf": is_werewolf}
        return {"success": False, "error": "无法查验该玩家"}

    if tool_name == "guard":
        target_id = arguments.get("target")
        player.guard_target = target_id
        return {
            "success": True,
            "target": target_id,
            "message": f"守卫守护了玩家 {target_id}",
        }

    if tool_name == "use_potion":
        potion_type = arguments.get("type")
        target_id = arguments.get("target")

        if potion_type == "antidote":
            player.use_skill("解药")
            game_state.witch_antidote_used = True
            if target_id in game_state.night_deaths:
                game_state.night_deaths.remove(target_id)
            return {
                "success": True,
                "type": "antidote",
                "target": target_id,
                "message": f"女巫使用了解药，救了玩家 {target_id}",
            }
        elif potion_type == "poison":
            player.use_skill("毒药")
            game_state.night_deaths.append(target_id)
            return {
                "success": True,
                "type": "poison",
                "target": target_id,
                "message": f"女巫使用了毒药，毒杀了玩家 {target_id}",
            }

        return {"success": False, "error": "无效的药水类型"}

    return {"success": False, "error": f"未知工具: {tool_name}"}
