"""One local map for the lifetime of a conversation, including the minutes before installation."""
from __future__ import annotations

import contextlib
import json
import os
import re
import secrets
import shutil
import time
from pathlib import Path

from . import board, conversation, crew, setup

BINDING = "follow.json"
MAP = re.compile(r"own-[0-9a-f]{20}")
HEADING = re.compile(r"(?m)^[ \t]*(?:#{1,5}|[-*•]|\d{1,3}[.)])\s+")
LINK = re.compile(r"(?i)(?:use (?:this|agent wayz)\s*:?\s*)?https?://github\.com/fire17/agent-wayz/?(?:\.git)?")


def sections(text: str, phrases: list[dict]):
    """Start from the writer's headings, numbered requirements or paragraphs.
    Keep a bounded number of stops even for long checklists. The agent edits the draft."""
    if not phrases:
        yield "Review message", []
        return
    heads = [m.start() for m in HEADING.finditer(text)]
    starts = heads if heads else [m.end() for m in re.finditer(r"\n\s*\n", text)]
    groups, i = [], 0
    for p in phrases:
        boundary = False
        while i < len(starts) and starts[i] <= p["a"]:
            boundary = True
            i += 1
        if not groups or boundary or not starts and len(groups[-1]) >= max(6, (len(phrases) + 7) // 8):
            groups.append([])
        groups[-1].append(p)
    if len(groups) > 1 and not LINK.sub("", text[:groups[1][0]["a"]]).strip(" \n:.-"):
        groups[0:2] = [groups[0] + groups[1]]
    stride = (len(groups) + 11) // 12
    for i in range(0, len(groups), stride):
        group = [p for g in groups[i:i + stride] for p in g]
        label = LINK.sub("", text[group[0]["a"]:group[-1]["b"]]).strip()
        label = HEADING.sub("", label, 1).strip(" *#\t\n")
        yield board.short(label.split("\n")[0], 64) or "Review request", [p["n"] for p in group]


class Batch:
    """Build the map under the same lock as manual edits. A stable source key makes retries idempotent."""
    def __init__(self, state):
        self.mid, self.name = state["mid"], state["name"]
        self.events = board.read(self.mid)
        self.seen = {e["source"] for e in self.events if "source" in e}
        self.b = board.Board(self.events)
        self.last = self.events[-1]["t"] if self.events else 0
        self.out = []
        self.focus = ""
        for e in self.events:
            self.target(e)

    def target(self, e):
        o = e["o"]
        if ((o["op"] in ("drive", "step") and e["by"] == self.name)
                or (o.get("draft") and o["op"] == "place" and not self.focus)
                or o.get("rerouted")):
            self.focus = o["id"]
        elif o["op"] == "said" or o["op"] in ("wait", "back", "arrive", "block", "drop") and o["id"] == self.focus:
            self.focus = ""

    def add(self, op, *, by=None, **fields):
        by = by or self.name
        if op["op"] == "said" and not re.search(r"\w", op["text"]):
            o = {**op, "phrases": []}       # emoji or a continuation made of whitespace
        elif op["op"] == "note" and fields.get("kind") == "reply":
            o = op                           # complete visible message, including leading whitespace
        else:
            o = self.b.check(op, by=by)
        e = dict(n=self.b.n + 1, t=self.last, by=by, o=o, **fields)
        self.b.take(e)
        self.target(e)
        self.out.append(e)
        return o

    def emit(self, uid, at, kind, text):
        if uid in self.seen:
            return
        self.seen.add(uid)
        self.last = max(self.last, round(at, 3))
        if not self.b.n:
            self.add(dict(op="crew", name=self.name, does="Working in this conversation"))
        fields = dict(source=uid, kind=kind, at=at)
        if kind in ("message", "page", "delegated"):
            person = kind == "page"
            parts = (len(text) + board.WORDS - 1) // board.WORDS
            for i in range(parts):
                piece = text[i * board.WORDS:(i + 1) * board.WORDS]
                op = dict(op="said", text=piece, who="Delegated task" if kind == "delegated" else board.YOU)
                if parts > 1:
                    op["part"] = [i + 1, parts]
                if not person:
                    op["direct"] = self.name
                said = self.add(op, by=board.YOU if person else self.name, **fields)
                for title, nums in sections(piece, said["phrases"]):
                    if not self.b.title:
                        self.add(dict(op="map", title=title, goal="Follow the request through delivery"))
                    pid = f"r{self.b.n + 1}"
                    while pid in self.b.places or pid in self.b.past or pid in self.b.areas:
                        pid += "x"
                    self.add(dict(op="place", id=pid, title=title, said=nums, draft=True))
        else:
            place = self.focus if self.focus in self.b.places else ""
            self.add(dict(op="note", text=text, id=place), **fields)

    def commit(self):
        if not self.out:
            return
        # One visible change including derived places. A crash before the cursor
        # rename can replay this batch, never half of a message and its places.
        path = board.file_of(self.mid)
        tmp = path.with_suffix(".pending")
        tmp.unlink(missing_ok=True)
        if path.exists():
            shutil.copyfile(path, tmp)
        board._append(tmp, self.out)
        tmp.replace(path)


def save(state):
    p = board.HOME / BINDING
    tmp = p.with_suffix(".new")
    tmp.write_text(json.dumps(state), encoding="utf-8")
    tmp.chmod(0o600)
    tmp.replace(p)


def read():
    return json.loads((board.HOME / BINDING).read_text(encoding="utf-8"))


def ingest(state, path=None):
    if state.get("paused") or state["runtime"] == "manual":
        return
    old = state.get("offset")
    batch = None
    try:
        path = path or conversation.locate(state["runtime"], state["sid"], state.get("path", ""))
        state["path"] = str(Path(*path.parts[-(2 if state["runtime"] == "claude" else 4):]))
        for event in conversation.scan(state, path):
            if batch is None:
                batch = Batch(state)
            batch.emit(*event)
        if not state.get("verified"):
            raise board.Refused("no matching session header or messages yet. Retry after the next message")
    except OSError:
        raise board.Refused("cannot read this session. Check access or use waze follow --manual with stdin") from None
    if batch:
        batch.commit()
    if old != state.get("offset"):
        save(state)


def poll():
    state = read()
    with board.alone(state["mid"]):
        state = read()
        ingest(state)
        return "Paused" if state.get("paused") else "Manual" if state["runtime"] == "manual" else "Following"


def update(mid, text, page=False):
    text = conversation.clean(text)
    if not text.strip():
        raise board.Refused("no visible words to add")
    with board.alone(mid):
        state = read()
        if mid != state["mid"]:
            raise board.Refused("wrong map for this conversation")
        batch = Batch(state)
        batch.emit(secrets.token_hex(32), time.time(), "page" if page else "message", text)
        batch.commit()


def report(mid):
    ev = board.read(mid)
    b = board.Board(ev)
    count = lambda k: sum(e.get("kind") == k and e["o"].get("part", [1])[0] == 1 for e in ev)
    status = [f'{count("message")} chat messages, {count("delegated")} delegated, {count("page")} page messages, {count("reply")} replies, '
              f'{count("tool")} tool calls, {b.top} phrases, {len(b.missing())} uncovered.']
    if not count("message") and not count("delegated"):
        status.append(f"No user text captured. Check the runtime and supply missing visible requests with waze update {mid} - via stdin.")
    for p in b.places.values():
        nums = p["said"]
        span = f" [{nums[0]}–{nums[-1]}]" if nums else ""
        status.append(f'{p["id"]} {p["state"]}{span} {p["title"]}')
    return "\n".join(status)


def loose(mid):
    """Drafts that nobody has looked at yet, with the exact way to sort each one in. Said after every report, because what is forgotten here stays open for good."""
    ev = board.read(mid)
    b, seen = board.Board(ev), {e["o"].get("id") for e in ev if e["o"]["op"] not in ("place", "note")}
    left = [p for p in b.places.values() if p.get("draft") and p["state"] == "open" and p["id"] not in seen]
    if not left:
        return []
    p = left[0]
    return [f"Not sorted in yet, still as it was said: {', '.join(q['id'] + ' ' + board.quoted(board.short(q['title'], 60)) for q in left[:5])}{f' and {len(left) - 5} more' if len(left) > 5 else ''}. "
            f"If it says how something is to be done, put it with the waypoint it is about: waze reroute {mid} {p['id']} WAYPOINT \"TITLE\". If it is work of its own, give it a name and drive it. "
            f"If it asks for nothing: waze op {mid} '{json.dumps(dict(op='aside', at=p['said'], why='background'))}' '{json.dumps(dict(op='drop', id=p['id']))}'"]


REST = 20                    # seconds at rest until what is still open is worth a word
REMINDS = 2                  # at most so often for one message of the person: each letter costs the agent a turn


def mind(sessions, now=None) -> str:
    """Once a second, beside the reading. What the person writes on the page is brought to the agent at once, and an agent that rests beside something open is told, once.
    Only for Claude Code, whose sessions take letters. A letter gives no permission for anything. Returns what was sent."""
    now, state = now or time.time(), read()
    if state["runtime"] != "claude" or state.get("paused"):
        return ""
    is_, since = sessions.state(state["sid"])
    if is_ == "gone" or not (sessions.row(state["sid"]) or {}).get("messagingSocketPath"):       # closed, or a Claude Code that takes no letters yet: there the agent reads the page when it looks
        return ""
    mid, told = state["mid"], dict(state.get("told") or {})
    ev = board.read(mid)
    b = board.Board(ev)
    new = [e for e in ev if e.get("kind") == "page" and e["n"] > told.get("page", 0)]
    left = [p for p in b.places.values() if p["state"] in ("open", "driving") and not b.refused(p["id"]) and not b.gate(p["id"]) and not p.get("question")]
    mark = " ".join(f"{p['id']}/{p['state']}" for p in left)
    if new:
        said = "\n".join(board.quoted(e["o"]["text"]) for e in new)
        text, told["page"] = f"[Agent Wayz] Your user wrote on the page of this conversation's map:\n{said}\n\nIt is on the map already. Take it in as you would here: waze sync {mid}", new[-1]["n"]
    elif left and is_ == "rests" and now - since > REST and mark != told.get("open") and (told.get("of") != b.top or told.get("times", 0) < REMINDS):
        rows = "\n".join(f"- {p['id']} {board.quoted(board.short(p['title'], 90))}" for p in left[:12]) + (f"\n- and {len(left) - 12} more" if len(left) > 12 else "")
        text = (f"[Agent Wayz] You are resting, and on the map of this conversation this is still open:\n{rows}\n\nFor each, whichever is true:\n- it is done: waze arrive {mid} ID \"what there is now, and how you saw that it works\"\n"
                f"- it is a rule or background, not a step: put it with the waypoint that keeps it: waze reroute {mid} ID WAYPOINT \"TITLE\". If that one is reached already: waze arrive {mid} ID \"how you saw that it is kept\"\n"
                f"- it is not done: do it now, or say why not: waze block {mid} ID \"why\", or waze wait {mid} ID \"what for\"\nThen rest. Only what you saw counts as done.")
        told.update(open=mark, of=b.top, times=told.get("times", 0) + 1 if told.get("of") == b.top else 1)
    else:
        return ""
    sessions.tell(state["sid"], text + "\n\n" + crew.NO_PERMISSION)
    with board.alone(mid):
        save({**read(), "told": told})
    return text


@contextlib.contextmanager
def scoped(mid: str):
    old = board.HOME
    try:
        board.HOME = old / "following" / mid
        yield
    finally:
        board.HOME = old


def start(runtime, name, manual, show):
    if manual is None:
        runtime, sid = conversation.identity(runtime)
        path = conversation.locate(runtime, sid)
    else:
        runtime, sid, path = "manual", secrets.token_hex(16), None
    mid = "own-" + conversation.digest(runtime + sid)[:20]
    with scoped(mid):
        board.folder()
        with board.alone(mid):
            if (board.HOME / BINDING).exists():
                state = read()
                if (state["sid"], state["runtime"]) != (sid, runtime):
                    raise board.Refused("this map belongs to another conversation")
            else:
                state = dict(mid=mid, runtime=runtime, sid=sid, name=name or runtime)
            state["paused"] = False
            ingest(state, path)
            if manual is None and not board.file_of(mid).exists():
                raise board.Refused("no visible events yet. Retry after the next message or use waze follow --manual")
            save(state)
        if manual is not None:
            update(mid, manual)
        with board.alone("start"):
            url = setup.start(show).splitlines()[0]
        return f"{mid}\n{url}\n{runtime} · {state['name']}\n{report(mid)}"


def reroute(mid, new, target, title):
    """Fold a follow-up into an open stop. Never discard work, decisions or dependency edges."""
    if new == target or not title.strip():
        raise board.Refused("waze reroute MAP NEW-DRAFT EXISTING-STOP 'revised title'")
    with board.alone(mid):
        batch = Batch(read())
        a, b = batch.b.places.get(new), batch.b.places.get(target)
        if not a or not b or not a.get("draft"):
            raise board.Refused("expected a new draft and an existing waypoint")
        if (a["state"] != "open" or a.get("after") or a.get("who") or a.get("meant")
                or any(new in p["after"] or new in (p.get("on") or []) for p in batch.b.places.values())
                or any(e["o"].get("id") == new and e["o"]["op"] not in ("place", "note")
                       or e["o"].get("for") == new for e in batch.events)
                or b["state"] == "arrived" or any(p.get(k) for p in (a, b) for k in ("oneway", "no", "question", "yes"))):
            raise board.Refused("keep these stops separate. Review dependencies, work and decisions first")
        batch.last = max(batch.last, time.time())
        batch.add(dict(op="change", id=target, title=conversation.clean(title), rerouted=True,
                       said=list(dict.fromkeys(b["said"] + a["said"]))))
        batch.add(dict(op="drop", id=new))
        batch.commit()
