from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional, Callable
from ..models.game import Player, Phase, GameState, Message


class BasePlayerAgent(ABC):
    def __init__(self, player: Player):
        self.player = player
        self.messages: List[Message] = []

    @abstractmethod
    async def act(
        self, available_tools: List[Dict[str, Any]], game_state: GameState
    ) -> Optional[Dict[str, Any]]:
        pass

    def add_message(self, message: Message):
        self.messages.append(message)

    def get_messages_for_llm(self) -> List[Dict[str, Any]]:
        result = []
        for msg in self.messages:
            m = {"role": msg.role, "content": msg.content}
            if msg.tool_calls:
                m["tool_calls"] = msg.tool_calls
            if msg.tool_call_id:
                m["tool_call_id"] = msg.tool_call_id
            if msg.name:
                m["name"] = msg.name
            result.append(m)
        return result

    def build_system_prompt(self) -> str:
        role_desc = self.player.role.description if self.player.role else "未知角色"
        return f"""你是狼人杀游戏中的玩家 {self.player.id} ({self.player.name})。
你的角色是：{role_desc}

游戏规则：
1. 狼人杀是一个阵营游戏，好人阵营需要找出并放逐所有狼人，狼人阵营需要杀死所有好人。
2. 夜晚阶段，狼人、预言家、女巫、守卫等角色可以执行各自技能。
3. 白天阶段，所有存活玩家可以发言并投票。
4. 被投票出局或夜间死亡的角色退出游戏。

你的目标：
- 如果你是好人阵营，你需要通过发言和分析找出狼人，并带领好人投票放逐狼人。
- 如果你是狼人阵营，你需要隐藏身份，误导好人，并杀死好人。

请根据你的角色和游戏局势，做出最优决策。"""


class LLMPlayerAgent(BasePlayerAgent):
    def __init__(self, player: Player, llm_client, system_prompt: Optional[str] = None):
        super().__init__(player)
        self.llm_client = llm_client
        self.system_prompt = system_prompt or self.build_system_prompt()

    async def act(
        self, available_tools: List[Dict[str, Any]], game_state: GameState
    ) -> Optional[Dict[str, Any]]:
        if not self.messages:
            system_msg = Message(role="system", content=self.system_prompt)
            self.messages.append(system_msg)

        messages = self.get_messages_for_llm()

        try:
            response = self.llm_client.chat(
                messages, tools=available_tools if available_tools else None
            )
            if "error" in response:
                return {"error": response["error"]}

            choice = response["choices"][0]["message"]
            tool_calls = choice.get("tool_calls", [])

            if tool_calls:
                for tc in tool_calls:
                    func = tc.get("function", {})
                    assistant_msg = Message(
                        role="assistant",
                        content=choice.get("content", "") or "",
                        tool_calls=[tc],
                        tool_call_id=tc.get("id"),
                        name=func.get("name"),
                    )
                    self.messages.append(assistant_msg)

                    arguments = {}
                    try:
                        arguments = eval(func.get("arguments", "{}"))
                    except:
                        arguments = {}

                    return {
                        "tool_call_id": tc.get("id"),
                        "tool_name": func.get("name"),
                        "arguments": arguments,
                    }

            return None
        except Exception as e:
            return {"error": str(e)}


class HumanPlayerAgent(BasePlayerAgent):
    def __init__(self, player: Player):
        super().__init__(player)
        self.pending_action: Optional[Dict[str, Any]] = None

    async def act(
        self, available_tools: List[Dict[str, Any]], game_state: GameState
    ) -> Optional[Dict[str, Any]]:
        return self.pending_action

    def submit_action(
        self, tool_name: str, arguments: Dict[str, Any], tool_call_id: str
    ):
        self.pending_action = {
            "tool_call_id": tool_call_id,
            "tool_name": tool_name,
            "arguments": arguments,
        }

        assistant_msg = Message(
            role="assistant",
            content="",
            tool_calls=[
                {
                    "id": tool_call_id,
                    "function": {"name": tool_name, "arguments": str(arguments)},
                }
            ],
            tool_call_id=tool_call_id,
            name=tool_name,
        )
        self.messages.append(assistant_msg)
