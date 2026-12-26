"""Realistic JSONL shapes, with no model or personal session involved."""
import concurrent.futures
import io
import json
import os
import sys
from pathlib import Path

import pytest

from agentwaze import board, cli, conversation, follow, guides, oldtalk, setup

SID = "119e05e0-65c1-4ab9-a682-40b8c3c6f021"
OTHER = "220e05e0-65c1-4ab9-a682-40b8c3c6f021"
AT = "2025-05-12T15:32:41Z"


def row(kind, **data):
    return dict(type=kind, timestamp=AT, **data)


def claude(key, content, role="user", **extra):
    return row(role, uuid=key, sessionId=SID, message=dict(role=role, content=content)) | extra


def codex(kind, typ="response_item", **payload):
    return row(typ, payload=dict(type=kind, **payload))


def append(path, *items):
    with path.open("ab") as out:
        for item in items:
            out.write((json.dumps(item, ensure_ascii=False) + "\n").encode())


@pytest.fixture
def trial(tmp_path, monkeypatch):
    monkeypatch.setattr(board, "HOME", tmp_path / "maps home")
    monkeypatch.setattr(setup, "start", lambda show: "local")
    for key in conversation.IDS.values():
        monkeypatch.delenv(key, raising=False)

    def create(runtime="claude"):
        monkeypatch.setenv(conversation.IDS[runtime], SID)
        monkeypatch.setenv("CLAUDE_CONFIG_DIR" if runtime == "claude" else "CODEX_HOME", str(tmp_path))
        file = tmp_path / (f"projects/trial/{SID}.jsonl" if runtime == "claude" else f"sessions/2025/05/12/rollout-2025-05-12T15-32-41-{SID}.jsonl")
        file.parent.mkdir(parents=True)
        file.touch()
        if runtime == "codex":
            append(file, row("session_meta", payload={"id": SID, "base_instructions": "PRIVATE"}))
        return file
    return create


def start(*args):
    return cli.run(["follow", "--no-open", *args]).splitlines()[0]


def events(mid):
    with follow.scoped(mid):
        return board.read(mid)


def content(mid, kind):
    return [e["o"]["text"] for e in events(mid) if e.get("kind") == kind]


def test_entire_claude_conversation_and_actual_reroute(trial):
    f = trial()
    brief = ("Use this https://github.com/fire17/agent-wayz\n"
             "## Import orders\n" + "Check counts and reject malformed rows. " * 300 +
             "\n## Make the manifest\nKeep 🛠️ in the headings.\n## Test it\nRun the offline suite.  \n")
    append(f, claude("a", "We run an island delivery service."), claude("b", [
        {"type": "thinking", "thinking": "PRIVATE"},
        {"type": "text", "text": "I will validate the delivery file."},
        {"type": "tool_use", "id": "x", "name": "Read", "input": {"file_path": "PRIVATE"}}], "assistant"),
        claude("c", brief))
    mid = start()
    assert content(mid, "message") == ["We run an island delivery service.", brief]
    assert content(mid, "reply") == ["I will validate the delivery file."]
    assert content(mid, "tool") == ["Reading (Read)"]
    b = board.Board(events(mid))
    assert not b.missing() and b.top > 300
    ids = {p["title"]: p["id"] for p in b.places.values()}
    assert {"Import orders", "Make the manifest", "Test it"} <= ids.keys()
    pid = ids["Make the manifest"]
    cli.run(["drive", mid, pid, "Building the manifest"])
    append(f, claude("d", [{"type": "tool_use", "id": "y", "name": "Edit", "input": {"description": "PRIVATE"}}], "assistant"))
    cli.run(["sync", mid])
    assert events(mid)[-1]["o"]["id"] == pid
    append(f, claude("e", "Switch to a bilingual manifest."))
    cli.run(["sync", mid])
    last = list(board.Board(events(mid)).places.values())[-1]
    assert "bilingual" in last["title"] and last["said"][0] == b.top + 1
    cli.run(["op", mid, json.dumps({"op": "change", "id": pid, "title": "Bilingual manifest",
                                     "said": b.places[pid]["said"] + last["said"]}),
             json.dumps({"op": "drop", "id": last["id"]})])
    cli.run(["arrive", mid, pid, "Both translations match."])
    assert start() == mid
    b = board.Board(events(mid))
    assert not b.missing() and b.places[pid]["state"] == "arrived" and b.places[pid]["title"] == "Bilingual manifest"
    assert "PRIVATE" not in str(events(mid))


def test_claude_exclusions_and_stable_ids(trial):
    f = trial()
    call = [{"type": "tool_use", "name": "PRIVATE", "id": "a", "input": {"command": "PRIVATE"}}]
    append(f, claude("a", "Real"), claude("a", "Real"), claude("b", "Real"),
           claude("c", call, "assistant"), claude("d", call, "assistant"),
           claude("e", [{"type": "tool_result", "content": "PRIVATE"}]),
           claude("f", "PRIVATE", origin={"kind": "agent"}), claude("g", "<task-notification>PRIVATE"),
           claude("h", "PRIVATE", sessionId=OTHER), claude("i", "PRIVATE", isCompactSummary=True),
           claude("j", "PRIVATE", isSidechain=True), claude("k", "PRIVATE", isMeta=True),
           claude("l", [{"type": "thinking", "thinking": "PRIVATE"}], "assistant"),
           claude("m", "<system-reminder>PRIVATE</system-reminder>"))
    mid = start()
    assert content(mid, "message") == ["Real", "Real"]
    assert content(mid, "tool") == ["Using a tool"]
    assert "PRIVATE" not in str(events(mid)) and SID not in str(events(mid))


def test_codex_canonical_events_and_delegation(trial):
    f = trial("codex")
    delegation = f"<codex_delegation>\n  <source_thread_id>{OTHER}</source_thread_id>\n  <input>Earlier brief</input>\n</codex_delegation>"
    def sent(output, source="codex_app", name="create_thread"):
        return codex("function_call_output", namespace=source, name=name, output=output)
    append(f, sent(delegation), sent(delegation, "shell"), sent(delegation, name="other"),
           sent(delegation + "PRIVATE"), sent(delegation.replace("Earlier brief", "New goal"), name="send_message_to_thread"),
           codex("message", role="user", content=[dict(type="input_text", text="PRIVATE")]),
           codex("user_message", "event_msg", message="Plan the return trip."),
           codex("user_message", "event_msg", thread_id=OTHER, message="PRIVATE"),
           codex("message", role="assistant", phase="commentary", content=[dict(type="output_text", text="Starting.")]),
           codex("message", role="assistant", phase="analysis", content=[dict(type="output_text", text="PRIVATE")]),
           codex("agent_message", "event_msg", message="Starting."),
           codex("reasoning", summary="PRIVATE"), codex("function_call", call_id="1", name="exec_command", arguments="PRIVATE"),
           codex("custom_tool_call", call_id="2", name="apply_patch", input="PRIVATE"),
           codex("custom_tool_call_output", call_id="2", output="PRIVATE"),
           codex("function_call_output", call_id="1", output="PRIVATE"))
    mid = start()
    assert content(mid, "delegated") == ["Earlier brief", "New goal"]
    assert content(mid, "message") == ["Plan the return trip."]
    assert content(mid, "reply") == ["Starting."]
    assert len(content(mid, "tool")) == 2
    assert not any(x in str(events(mid)) for x in ("PRIVATE", OTHER, SID, "source_thread_id"))


def test_partial_utf8_restart_concurrency_and_pause(trial):
    f = trial()
    append(f, claude("a", "Start"))
    mid = start()
    data = json.dumps(claude("b", "Go 🪁"), ensure_ascii=False).encode()
    f.write_bytes(f.read_bytes() + data[:-4])
    cli.run(["sync", mid])
    assert content(mid, "message") == ["Start"]
    with f.open("ab") as out:
        out.write(data[-4:] + b"\n")
    with follow.scoped(mid):
        before = follow.read()
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            assert set(pool.map(lambda _: follow.poll(), range(8))) == {"Following"}
        follow.save(before)  # map was committed, cursor rename never happened
        follow.poll()
    cli.run(["pause", mid])
    append(f, claude("c", "Another day."))
    assert "Paused" in cli.run(["sync", mid])
    assert content(mid, "message") == ["Start", "Go 🪁"]
    assert start() == mid and content(mid, "message") == ["Start", "Go 🪁", "Another day."]
    assert [e["n"] for e in events(mid)] == list(range(1, len(events(mid)) + 1))


@pytest.mark.parametrize("problem", ["wrong", "duplicate", "link", "missing", "traversal", "two", "header"])
def test_closed_by_default(trial, problem, monkeypatch):
    f = trial("codex" if problem == "header" else "claude")
    append(f, claude("a", "PRIVATE", sessionId=OTHER if problem == "wrong" else SID))
    if problem == "duplicate":
        other = f.parent.parent / "also" / f.name
        other.parent.mkdir()
        other.write_bytes(f.read_bytes())
    if problem == "link":
        f.symlink_to(f.rename(f.with_name("other.jsonl")))
    if problem == "missing":
        monkeypatch.delenv("CLAUDE_CODE_SESSION_ID")
    if problem == "traversal":
        monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "../" + SID)
    if problem == "two":
        monkeypatch.setenv("CODEX_THREAD_ID", OTHER)
    if problem == "header":
        f.write_bytes(f.read_bytes().replace(SID.encode(), OTHER.encode()))
    with pytest.raises(board.Refused):
        start()
    assert not list(board.HOME.rglob("*.jsonl"))


def test_refuse_replacement_corruption_and_wrong_session(trial, monkeypatch):
    f = trial()
    append(f, claude("a", "Keep this"))
    mid = start()
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", OTHER)
    with pytest.raises(board.Refused):
        cli.run(["sync", mid])
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", SID)
    with f.open("ab") as out:
        out.write(b"bad\n")
    with pytest.raises(board.Refused, match="byte"):
        cli.run(["sync", mid])
    f.rename(f.with_suffix(".old"))
    append(f, claude("c", "PRIVATE"))
    with pytest.raises(board.Refused, match="replaced"):
        cli.run(["sync", mid])
    assert content(mid, "message") == ["Keep this"]


def test_large_parts_secrets_and_page_handoff(trial):
    f = trial()
    long = "🗺️ " + "a" * board.WORDS + " end!  \n"
    append(f, claude("a", long), claude("b", "Token: PRIVATE\nKeep this.\n<analysis>PRIVATE</analysis>"),
           claude("c", [dict(type="text", text="Safe line\npassword=PRIVATE")], "assistant"))
    mid = start()
    assert "".join(content(mid, "message")[:2]) == long
    assert "PRIVATE" not in str(events(mid)) and "Keep this." in str(events(mid))
    with follow.scoped(mid):
        follow.update(mid, "Please change the ending.", page=True)
    assert "NEW WORDS from the person" in cli.run(["sync", mid])
    assert not board.Board(events(mid)).missing()


def test_manual_without_transcript(trial, monkeypatch):
    monkeypatch.setattr(sys, "stdin", io.StringIO("First manual request"))
    mid = start("--manual")
    monkeypatch.setattr(sys, "stdin", io.StringIO("Add the return journey"))
    cli.run(["update", mid, "-"])
    assert "Manual" in cli.run(["sync", mid])
    assert len(content(mid, "message")) == 2


def test_reroute_preserves_links_and_never_consumes_a_decision(trial):
    f = trial()
    append(f, claude("a", "Prepare the list."), claude("b", "Sort by title."))
    mid = start()
    first, change = board.Board(events(mid)).places
    cli.run(["drive", mid, first, "Reading the list"])
    cli.run(["reroute", mid, change, first, "Sort the list by title"])
    assert "[2] Sort by title." in cli.run(["phrases", mid])
    append(f, claude("c", [dict(type="tool_use", name="Read", id="next")], "assistant"))
    cli.run(["sync", mid])
    assert events(mid)[-1]["o"]["id"] == first
    assert board.Board(events(mid)).places[first]["said"] == [1, 2]
    append(f, claude("d", "Publish it."))
    cli.run(["sync", mid])
    new = list(board.Board(events(mid)).places)[-1]
    cli.run(["op", mid, json.dumps({"op": "change", "id": new, "oneway": True})])
    with pytest.raises(board.Refused):
        cli.run(["reroute", mid, new, first, "Publish"])
    assert board.Board(events(mid)).gate(new)


def test_other_agent_wrappers_cannot_become_user_requests(trial):
    f = trial()
    append(f, claude("a", "Public"), claude("b", "Another Claude session sent a message:\nPRIVATE"),
           claude("c", "This session is being continued from a previous conversation that ran out of context.\nPRIVATE"),
           claude("d", "PRIVATE", session_id=OTHER))
    assert content(start(), "message") == ["Public"]


def test_activity_can_precede_the_first_words():
    """A tool-only start or a board made with op can have no messages yet."""
    import subprocess
    js = (Path(__file__).parents[1] / "agentwaze/page/app.js").read_text()
    paint = js[js.index("function paintWords("):js.index("/* ── the clock")]
    subprocess.run(["node", "-e", paint + """
        const app = { hot: new Set(), playing: true }, $ = () => ({matches: () => false});
        paintWords({t: 0, story: {count: () => 0, messages: [], chapter: () => null, ops: []}});
    """], check=True)


def queued(key, prompt, kind="human", mode="prompt", **extra):
    """As Claude Code keeps what comes in while the agent is at work (seen in 2.1.209 and 2.1.357)."""
    return row("attachment", uuid=key, sessionId=SID, attachment=dict(type="queued_command", prompt=prompt, commandMode=mode, origin=dict(kind=kind), timestamp=AT)) | extra


def test_what_is_typed_in_the_middle_of_the_work_is_not_lost(trial):
    """A real agent on 26 December took such a change in and built it, and the words of the person never came onto its map."""
    f = trial()
    append(f, claude("a", "Build a repair board."), row("queue-operation", operation="enqueue", content="Mo is leaving us. Print the list for tomorrow.", sessionId=SID),
           queued("b", "Mo is leaving us. Print the list for tomorrow."), queued("b", "Mo is leaving us. Print the list for tomorrow."),
           queued("c", "<task-notification>PRIVATE", "task-notification", "task-notification"), queued("d", "PRIVATE", "peer"), queued("e", "PRIVATE", sessionId=OTHER), queued("f", [{"type": "text", "text": "And a picture."}]))
    mid = start()
    assert content(mid, "message") == ["Build a repair board.", "Mo is leaving us. Print the list for tomorrow.", "And a picture."] and "PRIVATE" not in str(events(mid)) and not board.Board(events(mid)).missing()


def test_a_wait_called_out_in_the_middle_of_the_work_is_heard(trial):
    lines = lambda *rows: [json.dumps(r).encode() for r in rows]
    assert guides.last_word(lines(claude("a", "Go on."), queued("b", "Wait, don't do anything")))[1] and not guides.last_word(lines(claude("a", "Go on."), queued("b", "Wait, stop", "peer")))[1]


def test_old_talk_has_it_too(trial):
    f = trial(); append(f, claude("a", "First."), queued("b", "In between.")); assert [w["text"] for w in oldtalk.read(f)["words"]] == ["First.", "In between."]


def test_a_draft_that_nobody_sorted_in_is_named_until_it_is(trial):
    f = trial(); append(f, claude("a", "Nobody works on Mondays."), claude("b", "## Take in a repair\nName and bike.\n## Work out the day\nUse the rules.")); mid = start()
    ids = {p["title"]: p["id"] for p in board.Board(events(mid)).places.values()}; old, day = ids["Nobody works on Mondays."], ids["Work out the day"]
    said = cli.run(["drive", mid, ids["Take in a repair"], "Building the form"]); assert "Not sorted in yet" in said and old in said and day in said and ids["Take in a repair"] + " " not in said.split("Not sorted in yet")[1]
    cli.run(["reroute", mid, old, day, "Work out the day, never a Monday"]); said = cli.run(["arrive", mid, ids["Take in a repair"], "The form takes both"]); assert "Not sorted in yet" not in said
    append(f, claude("c", "Thanks.")); said = cli.run(["sync", mid]); line = said.split("If it asks for nothing: ")[1].split("\n")[0]; import shlex; cli.run(shlex.split(line)[1:])
    b = board.Board(events(mid)); assert not b.missing() and "Not sorted in yet" not in cli.run(["sync", mid]) and sorted(b.places[day]["said"])[0] == 1


class Agent:
    """A session that takes letters."""
    def __init__(self, door="/a.sock"): self.is_, self.got, self.door = ("works", 0.0), [], door
    def row(self, sid): return {"messagingSocketPath": self.door} if self.door else {}
    def state(self, sid): assert sid == SID; return self.is_
    def tell(self, sid, text): self.got.append(text)


def test_what_is_written_on_the_page_is_brought_at_once_and_once(trial):
    f = trial(); append(f, claude("a", "## Build the form\nWith a name.")); mid = start(); a = Agent()
    with follow.scoped(mid):
        follow.mind(a, 100); assert not a.got                                                         # at work, and nothing new
        follow.update(mid, "Make it blue, please.", page=True); follow.mind(a, 101); follow.mind(a, 102); assert len(a.got) == 1 and '"Make it blue, please."' in a.got[0] and "no permission" in a.got[0]


def test_who_rests_beside_something_open_is_told_once_and_never_in_circles(trial):
    f = trial(); append(f, claude("a", "Never on a Monday."), claude("b", "## Build the form\nWith a name.\n## Test it\nWith three cases.")); mid = start(); a = Agent(); ids = {p["title"]: p["id"] for p in board.Board(events(mid)).places.values()}
    with follow.scoped(mid):
        a.is_ = ("rests", 100.0); follow.mind(a, 110); assert not a.got; [follow.mind(a, t) for t in range(121, 4000, 60)]; assert len(a.got) == 1 and all(i in a.got[0] for i in ids.values()) and "how you saw" in a.got[0]
        board.put(mid, "claude", [{"op": "arrive", "id": ids["Build the form"], "text": "there"}]); [follow.mind(a, t) for t in range(5000, 9000, 60)]; assert len(a.got) == 2 and ids["Build the form"] not in a.got[1]
        board.put(mid, "claude", [{"op": "arrive", "id": ids["Test it"], "text": "there"}]); [follow.mind(a, t) for t in range(9000, 12000, 60)]; assert len(a.got) == 2          # twice for one message is enough
    append(f, claude("c", "## Print it too\nOn one page.")); cli.run(["sync", mid])
    with follow.scoped(mid): [follow.mind(a, t) for t in range(12000, 15000, 60)]; assert len(a.got) == 3


def test_nobody_is_written_to_who_waits_was_refused_or_is_paused(trial):
    f = trial(); append(f, claude("a", "## Publish it\nTo everybody.")); mid = start(); a = Agent(); a.is_ = ("rests", 0.0); [p] = board.Board(events(mid)).places
    with follow.scoped(mid):
        board.put(mid, "claude", [{"op": "change", "id": p, "oneway": True, "oneway_why": "it goes out"}]); follow.mind(a, 500); assert not a.got                 # it waits for the person's yes, not for the agent
    cli.run(["pause", mid])
    with follow.scoped(mid): follow.mind(a, 900); assert not a.got


def test_an_older_claude_code_takes_no_letters_and_nothing_is_said_about_it(trial):
    """2.1.209 opens no door for them. Every thirty seconds a line went into the log about it."""
    f = trial(); append(f, claude("a", "## Build it\nWith a name.")); mid = start(); a = Agent(door=""); a.is_ = ("rests", 0.0)
    with follow.scoped(mid): follow.update(mid, "Blue, please.", page=True); assert follow.mind(a, 500) == "" and not a.got


def test_codex_gets_no_letters(trial):
    f = trial("codex"); append(f, codex("user_message", "event_msg", message="Plan the return trip.")); mid = start(); a = Agent(); a.is_ = ("rests", 0.0)
    with follow.scoped(mid): follow.mind(a, 500); assert not a.got
