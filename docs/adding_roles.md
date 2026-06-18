# 添加新角色指南

本文档说明如何为狼人杀游戏添加新角色。

## 步骤 1: 定义角色数据

在 `src/werewolf/config/roles.json` 中添加新角色定义：

```json
{
  "type": "新角色英文名",
  "camp": "villager 或 werewolf",
  "description": "角色描述",
  "skills": [
    {
      "name": "技能名称",
      "type": "skill_type_identifier",
      "phase": "触发阶段",
      "max_uses": 使用次数 (-1表示无限),
      "description": "技能描述"
    }
  ]
}
```

## 步骤 2: 在 RoleType 枚举中添加新角色

编辑 `src/werewolf/models/game.py`:

```python
class RoleType(str, Enum):
    # ... 现有角色 ...
    NEW_ROLE = "new_role"
```

## 步骤 3: 在 Role.from_type() 中添加创建逻辑

编辑 `src/werewolf/models/game.py` 中的 `Role.from_type()` 方法：

```python
elif role_type == RoleType.NEW_ROLE:
    skills = [
        Skill("技能名", SkillType.xxx, Phase.xxx, ...),
    ]
```

## 步骤 4: 添加技能类型（如果需要）

在 `SkillType` 枚举中添加新的技能类型：

```python
class SkillType(str, Enum):
    # ... 现有类型 ...
    NEW_SKILL = "new_skill"
```

## 步骤 5: 在工具定义中添加工具

编辑 `src/werewolf/tools/definitions.py`：

1. 在 `TOOL_DEFINITIONS` 中添加工具定义
2. 在 `get_tools_for_phase()` 中添加该角色的工具返回逻辑
3. 在 `validate_tool_call()` 中添加验证逻辑
4. 在 `execute_tool()` 中添加执行逻辑

## 步骤 6: 在法官中处理新技能

如果新角色有特殊游戏逻辑，编辑 `src/werewolf/judge/game_judge.py` 中的相应阶段处理方法。

## 示例：添加白痴角色

白痴是一个好人角色，被投票出局时不会死亡，但会失去投票能力。

1. 在 `roles.json` 中添加定义
2. 在 `RoleType` 中添加 `IDiot = "idiot"`
3. 在 `Role.from_type()` 中添加创建逻辑，添加一个 `reveal` 技能
4. 在工具定义中添加 `reveal` 工具
5. 在 `game_judge.py` 的投票处理中添加白痴特殊逻辑
