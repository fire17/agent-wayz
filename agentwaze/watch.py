"""What each agent of a crew is doing this moment, read from its own session, so that nobody has to stop and report. Taken are the short description
an agent gives to an action, the name of the file it reads or writes, and the first sentence of what it writes in between. Commands, files' contents and results stay where they are."""
from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path

from . import board

ROOT = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"
VERBS = {"Bash": "Running a command", "Read": "Reading", "Edit": "Editing", "Write": "Writing", "Grep": "Searching", "Glob": "Looking for files", "WebSearch": "Searching the web", "WebFetch": "Reading a page", "Agent": "Handing over", "Task": "Handing over", "Workflow": "Sending many out at once", "AskUserQuestion": "Asking you something"}


class Watch:
    def __init__(self, root: Path = ROOT):
        self.root, self.files, self.seen = root, {}, {}

    def file(self, session: str) -> Path | None:
        if not re.fullmatch(r"[0-9a-f-]{36}", session or ""):
            return None
        if session not in self.files:
            hit = next(self.root.glob(f"*/{session}.jsonl"), None)
            if not hit:
                return None
            self.files[session] = hit
        return self.files[session]

    def now(self, session: str) -> dict | None:
        """{text, t}: its latest action, or None. Reads only the end of the file, and only when it grew."""
        f = self.file(session)
        try:
            size = f.stat().st_size if f else 0
        except OSError:
            return None
        if not size:
            return None
        old = self.seen.get(session)
        if old and old[0] == size:
            return old[1]
        with open(f, "rb") as fh:
            fh.seek(max(0, size - 300_000))
            rows = fh.read().splitlines()
        found, plain, looked = None, None, 0
        for line in reversed(rows):
            if b'"assistant"' not in line:
                continue
            try:
                d = board.row(line)
            except ValueError:
                continue
            text, telling = self.say(d)
            if text:
                got = {"text": text, "t": stamp(d.get("timestamp", ""))}
                if telling:                              # its own words say more than "running a command"; the time is that of the latest action
                    found = {**got, "t": plain["t"] if plain else got["t"]}
                    break
                plain = plain or got
            looked += 1
            if looked > 25:
                break
        found = found or plain or (old[1] if old else None)
        self.seen[session] = (size, found)
        return found

    @staticmethod
    def say(d: dict) -> tuple[str, bool]:
        """What this row says it is doing, and whether that says something."""
        if d.get("type") != "assistant" or d.get("isSidechain"):
            return "", False
        blocks = [b for b in (d.get("message") or {}).get("content") or [] if isinstance(b, dict)]
        for b in reversed(blocks):
            if b.get("type") == "tool_use":
                i, name = b.get("input") or {}, b.get("name", "")
                if name == "StructuredOutput":
                    return "Handing in what it found", True
                if i.get("description") and not name.startswith("mcp__"):      # there a description may be what it writes to somebody
                    return str(i["description"])[:140], True
                if i.get("file_path") and re.search(r"/(tasks|tool-results)/", str(i["file_path"])):
                    return "Reading the results", True
                if i.get("file_path"):
                    return f"{VERBS.get(name, name)} {Path(str(i['file_path'])).name}"[:140], True
                return VERBS.get(name, "Working"), False
            if b.get("type") == "text" and re.search(r"\w", b.get("text") or ""):
                line = re.sub(r"[*`#>_]+", "", b["text"].strip().split("\n")[0]).strip()
                return re.split(r"(?<=[.!?:])\s", line)[0][:140], True
        return "", False


def typed(d: dict) -> dict:
    """What the person typed while the agent was at work is kept as an attachment, not as a message. Here it becomes a message like the others. What agents and programs sent that way stays as it is."""
    a = d.get("attachment") if d.get("type") == "attachment" else None
    if not isinstance(a, dict) or a.get("type") != "queued_command" or a.get("commandMode", "prompt") != "prompt" or a.get("isMeta") or not isinstance(o := a.get("origin"), dict) or o.get("kind") != "human":
        return d
    return {**d, "type": "user", "origin": o, "promptSource": "queued", "message": {"role": "user", "content": a.get("prompt")}}


def stamp(iso: str) -> float:
    from datetime import datetime
    try:
        return datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return time.time()
