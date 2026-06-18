from textual.app import App, ComposeResult
from textual.widgets import Header, Footer, ListView, ListItem, Static, Input, Button
from textual.containers import Container, Horizontal, Vertical
from textual.binding import Binding
from typing import Dict, Any, List, Optional, Callable
import threading
import asyncio

from ..models.game import GameState, Player, Phase, RoleType, GameConfig
from ..judge.game_judge import Judge
from ..agents.llm_client import LLMClient
from ..recording.recorder import GameRecorder


class WerewolfTUI(App):
    CSS = """
    Screen {
        layout: vertical;
    }

    #header-area {
        height: 3;
    }

    #main-area {
        height: 1fr;
        layout: horizontal;
    }

    #left-panel {
        width: 25%;
        height: 100%;
    }

    #right-panel {
        width: 75%;
        height: 100%;
        layout: vertical;
    }

    #top-right {
        height: 50%;
    }

    #bottom-right {
        height: 50%;
    }

    #bottom-area {
        height: 5;
    }

    Button {
        margin: 1;
    }

    ListView {
        height: 100%;
        border: solid green;
    }

    #player-list {
        border: solid cyan;
    }

    #ai-log {
        border: solid yellow;
    }

    #event-log {
        border: solid red;
    }
    """

    BINDINGS = [
        Binding("q", "quit", "退出"),
        Binding("s", "start_game", "开始游戏"),
        Binding("r", "refresh", "刷新"),
    ]

    def __init__(self, llm_factory: Callable = None):
        super().__init__()
        self.llm_factory = llm_factory or (lambda: LLMClient())
        self.judge: Optional[Judge] = None
        self.recorder: Optional[GameRecorder] = None
        self.game_running = False
        self.player_list: Optional[ListView] = None
        self.ai_log: Optional[ListView] = None
        self.event_log: Optional[ListView] = None
        self.msg_log: Optional[ListView] = None

    def compose(self) -> ComposeResult:
        yield Header(id="header-area")
        with Container(id="main-area"):
            with Vertical(id="left-panel"):
                yield Static("[b]玩家列表[/b]")
                yield ListView(id="player-list")
            with Vertical(id="right-panel"):
                with Vertical(id="top-right"):
                    yield Static("[b]AI 思考与行动[/b]")
                    yield ListView(id="ai-log")
                with Vertical(id="bottom-right"):
                    yield Static("[b]游戏事件[/b]")
                    yield ListView(id="event-log")
        with Horizontal(id="bottom-area"):
            yield Button("开始游戏", id="start-btn", variant="success")
            yield Button("查看消息", id="view-msg-btn", variant="primary")
            yield Input(placeholder="输入命令...", id="cmd-input")
        yield Footer()

    def on_mount(self):
        self.title = "狼人杀 Werewolf"
        self.player_list = self.query_one("#player-list", ListView)
        self.ai_log = self.query_one("#ai-log", ListView)
        self.event_log = self.query_one("#event-log", ListView)
        self.msg_log = self.ai_log
        self.log("欢迎来到狼人杀!")
        self.log("按 S 或点击'开始游戏'按钮开始")

    def log(self, msg: str):
        if self.event_log:
            self.event_log.append(ListItem(Static(msg[:200])))

    def log_ai(self, msg: str):
        if self.ai_log:
            self.ai_log.append(ListItem(Static(msg[:300])))

    def on_button_pressed(self, event):
        if event.button.id == "start-btn":
            self.start_game()
        elif event.button.id == "view-msg-btn":
            self.toggle_message_view()

    def toggle_message_view(self):
        if self.msg_log == self.ai_log:
            self.msg_log = self.event_log
            self.log("切换到事件视图")
        else:
            self.msg_log = self.ai_log
            self.log("切换到AI日志视图")

    def on_input_submitted(self, event):
        cmd = event.value.strip()
        if cmd.startswith("/"):
            self.handle_command(cmd)
        event.value = ""

    def handle_command(self, cmd: str):
        if cmd == "/start":
            self.start_game()
        elif cmd == "/log ai":
            self.msg_log = self.ai_log
            self.log("切换到AI日志")
        elif cmd == "/log event":
            self.msg_log = self.event_log
            self.log("切换到事件日志")
        elif cmd == "/players":
            self.update_player_list()
        elif cmd == "/help":
            self.log("命令: /start /log ai /log event /players /help")
        else:
            self.log(f"未知命令: {cmd}")

    def start_game(self):
        if self.game_running:
            self.log("游戏已在运行!")
            return

        self.log("正在初始化游戏...")
        self.game_running = True

        try:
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

            self.judge = Judge(config, self.llm_factory)
            self.recorder = GameRecorder()

            def on_event(event: Dict[str, Any]):
                self.call_from_thread(self.handle_event, event)

            self.judge.register_event_handler(on_event)
            self.log("游戏初始化完成!")

            t = threading.Thread(target=self.run_game_thread, daemon=True)
            t.start()

        except Exception as e:
            self.log(f"错误: {str(e)}")
            self.game_running = False

    def run_game_thread(self):
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            if self.judge:
                loop.run_until_complete(self.judge.run_game())
        finally:
            loop.close()
            self.game_running = False

    def handle_event(self, event: Dict[str, Any]):
        ev_type = event.get("type", "unknown")

        if ev_type == "game_start":
            self.update_player_list()
            players = event.get("players", [])
            self.log(f"=== 游戏开始! {len(players)} 名玩家 ===")

        elif ev_type == "phase_change":
            phase = event.get("phase", "")
            day = event.get("day", 1)
            self.log(f"--- 第{day}天 {phase} ---")

        elif ev_type == "night_phase":
            phase = event.get("phase", "")
            player_id = event.get("player")
            players_info = event.get("players", [])
            if player_id:
                self.log(f"[夜晚] {phase}: 玩家{player_id}行动")
            elif players_info:
                self.log(f"[夜晚] {phase}: {players_info}")

        elif ev_type == "night_deaths":
            deaths = event.get("players", [])
            if deaths:
                self.log(f"[夜间死亡] {deaths}")
            else:
                self.log("[夜间] 无人死亡")

        elif ev_type == "speech_summary":
            summary = event.get("summary", {})
            round_num = summary.get("round", 0)
            speeches = summary.get("speeches", [])
            self.log(f"=== 第{round_num}轮发言 ===")
            for s in speeches:
                pid = s.get("player", "?")
                content = s.get("content", "")[:80]
                self.log_ai(f"玩家{pid}: {content}")

        elif ev_type == "vote_result":
            votes = event.get("votes", {})
            max_votes = event.get("max_votes", 0)
            self.log(f"[投票结果] {votes}, 最高:{max_votes}票")

        elif ev_type == "player_eliminated":
            pid = event.get("player", "?")
            self.log(f"[淘汰] 玩家{pid}被投票出局!")

        elif ev_type == "game_over":
            winner = event.get("winner", "?")
            self.log(f"=== 游戏结束! 胜利: {winner} ===")

        elif ev_type == "hunter_death":
            pid = event.get("player", "?")
            self.log(f"[猎人] 玩家{pid}死亡，可以开枪!")

        else:
            self.log(f"[{ev_type}]")

        if self.recorder:
            self.recorder.add_event(event)

    def update_player_list(self):
        if not self.player_list or not self.judge:
            return

        self.player_list.clear()
        for p in self.judge.game_state.players:
            status = "存活" if p.alive else "死亡"
            role = p.role.role_type.value if p.role else "?"
            agent = self.judge.agents.get(p.id)
            if agent:
                msg_count = len(agent.messages)
                self.player_list.append(
                    ListItem(
                        Static(f"[{p.id}] {p.name} {role} {status} (消息:{msg_count})")
                    )
                )

    def action_start_game(self):
        self.start_game()

    def action_refresh(self):
        self.update_player_list()
        self.log("已刷新")


def run_game(llm_factory: Callable = None):
    app = WerewolfTUI(llm_factory=llm_factory)
    app.run()
