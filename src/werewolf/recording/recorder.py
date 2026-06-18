import json
import os
from typing import Dict, Any, List, Optional
from datetime import datetime
from ..models.game import GameState, Message, Player


class GameRecorder:
    def __init__(self, game_id: Optional[str] = None):
        self.game_id = game_id or datetime.now().strftime("%Y%m%d_%H%M%S")
        self.data: Dict[str, Any] = {
            "game_id": self.game_id,
            "created_at": datetime.now().isoformat(),
            "events": [],
            "player_messages": {},
        }

    async def add_event(self, event: Dict[str, Any]):
        self.data["events"].append(
            {"timestamp": datetime.now().isoformat(), "event": event}
        )

    def add_player_message(self, player_id: int, message: Message):
        if player_id not in self.data["player_messages"]:
            self.data["player_messages"][str(player_id)] = []
        self.data["player_messages"][str(player_id)].append(
            {
                "role": message.role,
                "content": message.content,
                "tool_calls": message.tool_calls,
                "tool_call_id": message.tool_call_id,
                "name": message.name,
            }
        )

    def set_game_config(self, config: Dict[str, Any]):
        self.data["config"] = config

    def set_final_state(self, game_state: GameState):
        self.data["final_state"] = {
            "phase": game_state.phase.value,
            "winner": game_state.winner.value if game_state.winner else None,
            "day": game_state.day,
            "round": game_state.round,
        }

    def save(self, directory: str = "recordings") -> str:
        os.makedirs(directory, exist_ok=True)
        filename = os.path.join(directory, f"game_{self.game_id}.json")
        with open(filename, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2)
        return filename

    @classmethod
    def load(cls, filepath: str) -> "GameRecorder":
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
        recorder = cls(game_id=data.get("game_id"))
        recorder.data = data
        return recorder


class GameReplayController:
    def __init__(self, recorder: GameRecorder):
        self.recorder = recorder
        self.current_event_index = 0
        self.is_playing = False
        self.playback_speed = 1.0

    def get_events(self) -> List[Dict[str, Any]]:
        return self.recorder.data.get("events", [])

    def get_event_at(self, index: int) -> Optional[Dict[str, Any]]:
        events = self.get_events()
        if 0 <= index < len(events):
            return events[index]
        return None

    def get_player_messages_at(
        self, player_id: int, up_to_index: int
    ) -> List[Dict[str, Any]]:
        messages = self.recorder.data.get("player_messages", {}).get(str(player_id), [])
        return messages[: up_to_index + 1]

    def next_event(self) -> Optional[Dict[str, Any]]:
        if self.current_event_index < len(self.get_events()) - 1:
            self.current_event_index += 1
            return self.get_event_at(self.current_event_index)
        return None

    def previous_event(self) -> Optional[Dict[str, Any]]:
        if self.current_event_index > 0:
            self.current_event_index -= 1
            return self.get_event_at(self.current_event_index)
        return None

    def jump_to_event(self, index: int):
        if 0 <= index < len(self.get_events()):
            self.current_event_index = index

    def get_current_event(self) -> Optional[Dict[str, Any]]:
        return self.get_event_at(self.current_event_index)

    def get_total_events(self) -> int:
        return len(self.get_events())
