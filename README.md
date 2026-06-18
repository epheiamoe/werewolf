# Werewolf TUI

A multiplayer werewolf game with LLM agents (Powered by DeepSeek API).

## Installation

```bash
pip install -e .
```

## Usage

### CLI Mode (Recommended)

```bash
python run.py --mode cli --players 6 --werewolves 2 --speech-rounds 1
```

Example output:
```
==================================================
Werewolf Game Starting
==================================================
[Game Started]
  Player 1 (Player1): werewolf
  Player 2 (Player2): villager
  ...
```

### TUI Mode

```bash
python run.py --mode tui
```

Note: TUI mode requires a proper terminal emulator with mouse support.

## Command Line Options

- `--mode cli|tui`: Interface mode (default: cli)
- `--players N`: Number of players (default: 6)
- `--werewolves N`: Number of werewolves (default: 2)
- `--speech-rounds N`: Speech rounds per day (default: 1)

## Game Roles

| Role | Camp | Skill |
|------|------|-------|
| Villager | Villager | None |
| Werewolf | Werewolf | Kill one player at night |
| Seer | Villager | Check one player's identity at night |
| Witch | Villager | One antidote, one poison |
| Guard | Villager | Guard one player at night (cannot guard same player twice) |
| Hunter | Villager | Shoot one player when eliminated |

## Game Flow

1. **Night Phase**: Guard → Werewolf → Seer → Witch
2. **Day Phase**: Announce deaths → Speech rounds → Voting

## Testing

```bash
pytest tests/ -v
```

All 50 tests pass including real LLM API tests.

## Game Recording

Games are automatically recorded to `recordings/` directory as JSON files.

## Project Structure

```
werewolf/
├── run.py                    # Main entry point
├── src/werewolf/
│   ├── models/game.py        # Core data models
│   ├── agents/               # Player agents (LLM/Human)
│   ├── judge/game_judge.py   # Game state machine
│   ├── tools/definitions.py  # Tool definitions
│   ├── recording/recorder.py # Game recording
│   └── tui/app.py           # Textual TUI
├── tests/                    # 50 tests
├── recordings/               # Game recordings
└── docs/adding_roles.md     # Role extension guide
```
