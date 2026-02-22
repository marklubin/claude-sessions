# claude-sessions

A global session viewer for [Claude Code](https://docs.anthropic.com/en/docs/claude-code). See all your sessions across every project in one place, then resume any session or start a new one — without navigating to the project directory first.

## Install

```bash
# Run directly (no install needed)
uvx --from git+https://github.com/marklubin/claude-sessions claude-sessions

# Or install globally
uv tool install git+https://github.com/marklubin/claude-sessions
```

## Usage

```
claude-sessions [--limit N]
```

Displays a table of all Claude Code sessions sorted by most recently modified:

```
                            Claude Sessions
┏━━━━┳━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━┳━━━━━━┳━━━━━━┳━━━━━━━━┓
┃  # ┃ Status   ┃ Project          ┃ Summary             ┃  Age ┃ Msgs ┃ Branch ┃
┡━━━━╇━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━╇━━━━━━╇━━━━━━╇━━━━━━━━┩
│  1 │ ACTIVE   │ ~/myproject      │ Implementing auth   │  12s │   23 │ main   │
│  2 │ recent   │ ~/other-project  │ Fixing CI pipeline  │   4h │    8 │ fix/ci │
│  3 │ stale    │ ~/old-project    │ Refactoring utils   │   5d │   15 │        │
└────┴──────────┴──────────────────┴─────────────────────┴──────┴──────┴────────┘
```

Pick a session number to resume it (launches `claude --resume <id>` in the correct project directory), press `n` to start a new session in a project, or `q` to quit.

### Options

| Flag | Description |
|---|---|
| `--limit N`, `-l N` | Max sessions to display (default: 20) |

### Status indicators

| Status | Meaning |
|---|---|
| **ACTIVE** | Session JSONL file modified within the last 60 seconds |
| **recent** | Modified within the last 24 hours |
| **stale** | Older than 24 hours |

## How it works

Claude Code stores per-project session indexes at `~/.claude/projects/*/sessions-index.json`. This tool scans all of them, flattens the entries, and presents a unified view sorted by recency. It reads `projectPath` from each entry to know where to `cd` before launching `claude`.

## Requirements

- Python >= 3.10
- [uv](https://docs.astral.sh/uv/) (for `uvx` usage)
- [Claude Code](https://docs.anthropic.com/en/docs/claude-code) installed and on your `PATH`

## License

MIT
