"""Global session viewer for Claude Code."""

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from rich.console import Console
from rich.table import Table

CLAUDE_DIR = Path.home() / ".claude" / "projects"
ACTIVE_THRESHOLD = 60  # seconds
RECENT_THRESHOLD = 86400  # 24 hours

console = Console()


def load_sessions() -> list[dict]:
    """Scan all project session indexes and return flattened session list."""
    sessions = []
    if not CLAUDE_DIR.is_dir():
        return sessions

    for index_file in CLAUDE_DIR.glob("*/sessions-index.json"):
        try:
            data = json.loads(index_file.read_text())
        except (json.JSONDecodeError, OSError) as exc:
            console.print(f"[dim]Warning: skipping {index_file}: {exc}[/dim]", style="yellow")
            continue

        for entry in data.get("entries", []):
            if entry.get("isSidechain"):
                continue
            entry["_project"] = entry.get("projectPath", "unknown")
            entry["_index_dir"] = index_file.parent

            # Active detection: check JSONL mtime
            jsonl = index_file.parent / f"{entry['sessionId']}.jsonl"
            try:
                entry["_jsonl_mtime"] = jsonl.stat().st_mtime if jsonl.exists() else 0
            except OSError as exc:
                console.print(f"[dim]Warning: stat failed for {jsonl}: {exc}[/dim]", style="yellow")
                entry["_jsonl_mtime"] = 0

            sessions.append(entry)

    return sessions


def status_label(session: dict, now: float) -> tuple[str, str]:
    """Return (label, style) based on session freshness."""
    age = now - session["_jsonl_mtime"]
    if session["_jsonl_mtime"] > 0 and age < ACTIVE_THRESHOLD:
        return "ACTIVE", "bold green"
    if session["_jsonl_mtime"] > 0 and age < RECENT_THRESHOLD:
        return "recent", "cyan"
    return "stale", "dim"


def format_age(iso_str: str) -> str:
    """Human-readable age from ISO timestamp."""
    try:
        from datetime import datetime, timezone

        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        delta = datetime.now(timezone.utc) - dt
        secs = int(delta.total_seconds())
        if secs < 60:
            return f"{secs}s"
        if secs < 3600:
            return f"{secs // 60}m"
        if secs < 86400:
            return f"{secs // 3600}h"
        return f"{secs // 86400}d"
    except (ValueError, TypeError):
        return "?"


def shorten_path(path: str) -> str:
    """Replace home dir prefix with ~."""
    home = str(Path.home())
    if path.startswith(home):
        return "~" + path[len(home):]
    return path


def display_sessions(sessions: list[dict], limit: int) -> list[dict]:
    """Display session table and return the displayed subset."""
    now = time.time()

    # Sort by modified descending
    sessions.sort(key=lambda s: s.get("modified", ""), reverse=True)
    shown = sessions[:limit]

    table = Table(title="Claude Sessions", show_lines=False)
    table.add_column("#", style="bold", width=4, justify="right")
    table.add_column("Status", width=8)
    table.add_column("Project", style="blue", max_width=30)
    table.add_column("Summary", max_width=50)
    table.add_column("Age", width=6, justify="right")
    table.add_column("Msgs", width=5, justify="right")
    table.add_column("Branch", style="magenta", max_width=20)

    for i, s in enumerate(shown, 1):
        label, style = status_label(s, now)
        summary = s.get("summary") or s.get("firstPrompt") or ""
        if len(summary) > 50:
            summary = summary[:47] + "..."
        table.add_row(
            str(i),
            f"[{style}]{label}[/{style}]",
            shorten_path(s["_project"]),
            summary,
            format_age(s.get("modified", "")),
            str(s.get("messageCount", "?")),
            s.get("gitBranch") or "",
        )

    console.print(table)

    if len(sessions) > limit:
        console.print(f"[dim]Showing {limit} of {len(sessions)} sessions. Use --limit to see more.[/dim]")

    return shown


def pick_and_launch(shown: list[dict]) -> None:
    """Prompt user to pick a session or start new, then launch claude."""
    console.print()
    console.print("[bold]Enter a number to resume, 'n' to start new session, or 'q' to quit:[/bold]")

    try:
        choice = input("> ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        console.print()
        return

    if choice == "q" or choice == "":
        return

    if choice == "n":
        # Show unique projects for selection
        projects = sorted({s["_project"] for s in shown})
        console.print()
        for i, p in enumerate(projects, 1):
            console.print(f"  {i}. {shorten_path(p)}")
        console.print()
        console.print("[bold]Pick a project number (or enter a path):[/bold]")
        try:
            proj_choice = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            console.print()
            return

        target_dir = None
        try:
            idx = int(proj_choice) - 1
            if 0 <= idx < len(projects):
                target_dir = projects[idx]
        except ValueError:
            if proj_choice:
                target_dir = os.path.expanduser(proj_choice)

        if not target_dir or not Path(target_dir).is_dir():
            console.print(f"[red]Invalid project directory: {target_dir}[/red]")
            return

        _launch_claude(target_dir)
        return

    try:
        idx = int(choice) - 1
        if not (0 <= idx < len(shown)):
            console.print("[red]Invalid selection.[/red]")
            return
    except ValueError:
        console.print("[red]Invalid input.[/red]")
        return

    session = shown[idx]
    target_dir = session["_project"]
    session_id = session["sessionId"]

    if not Path(target_dir).is_dir():
        console.print(f"[red]Project directory missing: {target_dir}[/red]")
        return

    _launch_claude(target_dir, session_id)


def _launch_claude(target_dir: str, session_id: str | None = None) -> None:
    """Launch claude in the target directory, optionally resuming a session."""
    cmd = ["claude"]
    if session_id:
        cmd += ["--resume", session_id]

    console.print(f"[green]Launching in {shorten_path(target_dir)}...[/green]")
    os.chdir(target_dir)
    os.execvp("claude", cmd)


def main() -> None:
    parser = argparse.ArgumentParser(description="Global session viewer for Claude Code")
    parser.add_argument("--limit", "-l", type=int, default=20, help="Max sessions to display (default: 20)")
    args = parser.parse_args()

    sessions = load_sessions()
    if not sessions:
        console.print("[yellow]No Claude sessions found.[/yellow]")
        sys.exit(0)

    shown = display_sessions(sessions, args.limit)
    pick_and_launch(shown)


if __name__ == "__main__":
    main()
