"""Positive selection of public conversation events from one local, append-only JSONL file."""
from __future__ import annotations

import hashlib
import os
import re
import stat
from pathlib import Path

from . import board, oldtalk, watch

IDS = {"claude": "CLAUDE_CODE_SESSION_ID", "codex": "CODEX_THREAD_ID"}
UUID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
TOOLS = {
    **watch.VERBS, "exec": "Running code", "exec_command": "Running a command",
    "write_stdin": "Checking a running command", "apply_patch": "Editing files",
    "update_plan": "Updating the plan", "web_search": "Searching the web",
    "wait": "Waiting for a result", "spawn_agent": "Starting a helper",
    "NotebookEdit": "Editing a notebook", "TodoWrite": "Updating the task list",
}
# Never copy tool arguments, descriptions, output, unknown tool names or hidden blocks.
HIDDEN = re.compile(r"(?is)<(?:thinking|think|analysis|reasoning|system-reminder|task-notification|"
                    r"cross-session-message|teammate-message|environment_context|codex_delegation|"
                    r"INSTRUCTIONS)\b[^>]*>.*?(?:</(?:thinking|think|analysis|reasoning|system-reminder|"
                    r"task-notification|cross-session-message|teammate-message|environment_context|"
                    r"codex_delegation|INSTRUCTIONS)>|\Z)")
KEYS = re.compile(
    r"(?i)(?:\bbearer\s+[a-z0-9._~+/=-]+|\bbasic\s+[a-z0-9._~+/=-]{16,}|--(?:token|password|api-key|secret)\s+[^\r\n]+|"
    r"\b(?:sk-|gh[pousr]_|github_pat_|xox[baprs]-|AKIA|AIza)[\w-]{8,}|"
    r"\beyJ[\w-]+\.[\w-]+\.[\w-]+|"
    r"\b[\w-]*(?:api[_-]?key|token|password|passwd|secret|access[_-]?key|authorization|cookie)"
    r"""[\w-]*["']?\s*(?:[:=]|\bis\b)\s*[^\r\n]+|"""
    r"-----BEGIN [^-]*PRIVATE KEY-----[\s\S]*?(?:-----END [^-]*PRIVATE KEY-----|\Z)|"
    r"\b\w+://[^/\s@]+:[^/\s@]+@|[?&](?:key|sig|signature|code)=[^&\s]+)"
)


def clean(text: str) -> str:
    return KEYS.sub("[redacted]", HIDDEN.sub("", text))


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def identity(runtime: str) -> tuple[str, str]:
    options = [k for k, env in IDS.items() if os.getenv(env)]
    if not runtime and len(options) == 1:
        runtime = options[0]
    sid = os.getenv(IDS.get(runtime, "WAZE_INVALID"), "")
    if runtime not in IDS or not UUID.fullmatch(sid):
        raise board.Refused("no unambiguous current session. Select --runtime claude or --runtime codex "
                            "with its own session ID in the environment, or use waze follow --manual with stdin")
    return runtime, sid


def locate(runtime: str, sid: str, saved: str = "") -> Path:
    if not UUID.fullmatch(sid) or runtime not in IDS:
        raise board.Refused("invalid session identity")
    if runtime == "claude":
        root = Path(os.getenv("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"
        pattern = f"*/{sid}.jsonl"
    else:
        root = Path(os.getenv("CODEX_HOME") or Path.home() / ".codex") / "sessions"
        pattern = f"*/*/*/rollout-*-{sid}.jsonl"
    root = root.expanduser().absolute()
    if saved:
        rel = Path(saved)
        if rel.is_absolute() or ".." in rel.parts or len(rel.parts) != len(pattern.split("/")) or not rel.match(pattern):
            raise board.Refused("invalid transcript location")
        hits = [root / rel]
    else:
        hits = list(root.glob(pattern))
    if len(hits) != 1 or hits[0].resolve() != root.resolve() / hits[0].relative_to(root):
        raise board.Refused("expected one regular transcript for this session. Retry after it flushes or use waze follow --manual")
    return hits[0]


def action(name):
    return f"{TOOLS[name]} ({name})" if name in TOOLS else "Using a tool"


def claude(d: dict, sid: str):
    d = watch.typed(d)
    if d.get("type") not in ("user", "assistant") or any(d.get(k) for k in
            ("isMeta", "isCompactSummary", "isSidechain", "isApiErrorMessage", "agentId")):
        return
    if d.get("sessionId") != sid or d.get("session_id", sid) != sid:
        return
    msg = d.get("message") or {}
    if d["type"] == "user":
        text = oldtalk.words_of(d)
        if text and not oldtalk.SKIP.match(text) and not text.lstrip().startswith((
                "[Agent Wayz]", "Another Claude session sent a message:",
                "This session is being continued from a previous conversation that ran out of context.")):
            yield "message", text, d.get("uuid")
    elif msg.get("role") == "assistant":
        for i, block in enumerate(msg.get("content", [])):
            if not isinstance(block, dict):
                continue
            if block.get("type") == "tool_use":
                yield "tool", action(block.get("name")), block.get("id")
            if block.get("type") == "text":
                key = f"{d['uuid']}/{i}" if d.get("uuid") else None
                yield "reply", block.get("text"), key


DELEGATED = re.compile(r"<codex_delegation>\s*<source_thread_id>(" + UUID.pattern +
                       r")</source_thread_id>\s*<input>(.*?)</input>\s*</codex_delegation>", re.S)


def codex(d: dict, sid: str):
    p = d.get("payload") or {}
    if not isinstance(p, dict) or p.get("thread_id", sid) != sid or d.get("thread_id", sid) != sid:
        return
    k = p.get("type")
    # event_msg carries actual user input. The response_item user copy may also
    # contain IDE context, instructions, skills, images and environment metadata.
    if d.get("type") == "event_msg" and k == "user_message":
        if not p.get("is_meta") and not p.get("is_sidechain"):
            yield "message", p.get("message"), p.get("id")
    if d.get("type") != "response_item":
        return
    # The desktop app delivers delegated briefs on this exact typed channel.
    # Never search for tags in arbitrary command results or copy the source ID.
    if (k == "function_call_output" and p.get("namespace") == "codex_app"
            and p.get("name") in ("create_thread", "send_message_to_thread")
            and isinstance(p.get("output"), str) and (m := DELEGATED.fullmatch(p["output"].strip()))
            and not re.search(r"</?(?:input|source_thread_id|codex_delegation)>", m[2])):
        yield "delegated", m[2].replace(m[1], "[source]"), p.get("id")
    if k == "message" and p.get("role") == "assistant" and p.get("phase") in (None, "commentary", "final_answer"):
        for i, b in enumerate(p.get("content") or []):
            if isinstance(b, dict) and b.get("type") == "output_text":
                yield "reply", b.get("text"), f"{p['id']}/{i}" if p.get("id") else None
    if k in ("function_call", "custom_tool_call", "web_search_call", "local_shell_call"):
        yield "tool", action({"web_search_call": "web_search", "local_shell_call": "exec_command"}.get(k, p.get("name"))), p.get("call_id") or p.get("id")


def edge(f, offset: int) -> str:
    start = max(0, offset - 4096)
    f.seek(start)
    return hashlib.sha256(f.read(offset - start)).hexdigest()


def scan(state: dict, path: Path):
    """Read to a fixed boundary. Update the caller's *draft* cursor after complete lines only."""
    runtime, sid = state["runtime"], state["sid"]
    offset = state.get("offset", 0)
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
        info = os.fstat(f.fileno())
        inode = [info.st_dev, info.st_ino]
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1
                or inode != state.setdefault("file", inode) or info.st_size < offset
                or offset and edge(f, offset) != state["edge"]):
            raise board.Refused("transcript is unsafe, replaced or truncated. Tracking paused. Check the original session")
        if offset == info.st_size:
            return
        f.seek(offset)
        while offset < info.st_size:
            line = f.readline(info.st_size - offset)
            if not line.endswith(b"\n"):
                break
            try:
                d = board.row(line)
                if runtime == "codex":
                    if not offset or d.get("type") == "session_meta":
                        if d.get("type") != "session_meta" or d["payload"]["id"] != sid:
                            raise board.Refused("Codex session header does not match this thread")
                        state["verified"] = True
                    parts = codex(d, sid)
                else:
                    if d.get("sessionId") == sid and not d.get("isSidechain"):
                        state["verified"] = True
                    parts = claude(d, sid)
                for i, (kind, text, key) in enumerate(parts):
                    if isinstance(text, str) and (safe := clean(text)).strip():
                        uid = digest(f"{kind}:{key or (offset, i)}")
                        yield uid, watch.stamp(d.get("timestamp") or ""), kind, safe
            except board.Refused:
                raise
            except (ValueError, KeyError, AttributeError, TypeError, RecursionError):
                raise board.Refused(f"invalid transcript record at byte {offset}. No records skipped") from None
            offset = f.tell()
        state.update(offset=offset, edge=edge(f, offset))
