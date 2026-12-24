"""Old talk becomes a map: the words exactly, the places drawn one message after the other, the real actions on the roads they served."""
import json
from pathlib import Path

import pytest

from agentwaze import board, oldtalk, planner


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    h = tmp_path / "home"
    h.mkdir()
    monkeypatch.setattr(board, "HOME", h)
    return h


LONG = ("שלום, " + "מילה " * 700 + "\n\n   " + "and more words, " * 120).rstrip() + "  "


def record(tmp_path: Path) -> Path:
    def line(kind, t, content, **kw):
        return {"type": kind, "timestamp": f"2026-12-20T10:{t:02d}:00.000Z", "uuid": f"u{kind}{t}{len(kw)}", "sessionId": "abcd1234-0000", "cwd": "/w", "message": {"content": content}, **kw}
    rows = [
        {"type": "agent-name", "agentName": "cleaner", "sessionId": "abcd1234-0000"},
        line("user", 0, "Clean the disk, then tell me how much is free.", origin={"kind": "human"}),
        line("assistant", 1, [{"type": "text", "text": "Looking."}, {"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": "du -sh ~ # secret", "description": "Measure the disk"}}]),
        line("user", 1, [{"type": "tool_result", "tool_use_id": "t1", "content": "SECRET OUTPUT"}]),
        line("user", 2, "<task-notification>done</task-notification>", origin={"kind": "task-notification"}),
        line("user", 2, "<system-reminder>x</system-reminder>", isMeta=True),
        line("assistant", 3, [{"type": "tool_use", "id": "t2", "name": "Agent", "input": {"name": "sweeper", "description": "Sweep the caches", "prompt": "PRIVATE PROMPT"}}]),
        line("assistant", 4, [{"type": "text", "text": "Freed 3 GB, the check shows 40 GB free."}]),
        line("user", 5, [{"type": "image", "source": {}}, {"type": "text", "text": LONG}], origin={"kind": "human"}),
        line("user", 6, "<command-message>x</command-message>\n<command-name>/compact</command-name>\n<command-args>keep it</command-args>"),
        line("user", 7, "a sidechain word", isSidechain=True),
    ]
    rows.append(rows[1])                                                       # the same line twice, as a resumed record has it
    f = tmp_path / "abcd1234-0000.jsonl"
    f.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows))
    return f


def pretend(monkeypatch):
    """A planner model that maps every phrase to one place per message, and says the actions served the newest place."""
    calls = []

    def stream(messages):
        calls.append(messages)
        system, ask = messages[0]["content"], messages[-1]["content"]
        if system == oldtalk.ASSIGN:
            last = [json.loads(r)["id"] for r in ask.split("The map:\n")[1].split("\n\n")[0].splitlines()][-1]
            n = ask.split("The actions:\n")[1].split("\n\n")[0].count("\n") + 1
            yield {"id": last, "acts": list(range(1, n + 1)), "end": "arrive", "text": "40 GB free, the agent says so"}
            yield {"id": "nowhere", "acts": [1]}
            return
        open_ = json.loads(ask.split("These phrases are not on the map yet: ")[1].split(".")[0]) if "not on the map yet" in ask else None
        b = board.Board(board.read("draft"))
        open_ = open_ or b.missing()
        k = len(b.places) + 1
        if not b.places:
            yield {"op": "map", "title": "Clean up", "goal": "a clean disk"}
        yield {"op": "place", "id": f"p{k}", "title": f"Step {k}", "said": open_, "after": [f"p{k - 1}"] if k > 1 else []}
    monkeypatch.setattr(planner, "stream", stream)
    return calls


def test_only_the_persons_words_are_taken(tmp_path):
    t = oldtalk.read(record(tmp_path))
    assert [w["text"] for w in t["words"]] == ["Clean the disk, then tell me how much is free.", LONG, "/compact keep it"]
    assert t["words"][1]["pictures"] == 1 and t["agent"] == "cleaner"
    assert [(a["tool"], a["text"], a["who"]) for a in t["acts"]] == [("Bash", "Measure the disk", ""), ("Agent", "Sweep the caches", "sweeper")]
    assert "SECRET" not in json.dumps(t) and "PRIVATE" not in json.dumps(t) and "du -sh" not in json.dumps(t)


def test_a_long_message_is_cut_into_parts_that_join_back_exactly():
    for text in (LONG, "x" * 5000, "short", "a\n\n\nb " * 900):
        got = oldtalk.parts(text)
        assert all(len(p) <= oldtalk.LINE and p == p.strip() for p, _ in got)
        assert "".join(g + p for p, g in got) == text.strip()


def test_old_talk_becomes_a_map_and_every_word_is_there(tmp_path, monkeypatch, home):
    calls = pretend(monkeypatch)
    (home / "settings.json").write_text("{}")
    got = oldtalk.build(record(tmp_path), say=lambda s: None)
    assert got["id"] == "old-abcd1234" and got["missing"] == [] and got["words"] == 3 and got["actions"] == 2
    ev = board.read(got["id"])
    assert [e["t"] for e in ev] == sorted(e["t"] for e in ev), "a replay goes forward in time"
    ops = [e["o"] for e in ev]
    said = [o for o in ops if o["op"] == "said"]
    assert said[0]["text"] == "Clean the disk, then tell me how much is free." and len(said) > 3 and said[-1]["text"] == "/compact keep it"
    drives = [(o["op"], o["id"], o.get("who")) for o in ops if o["op"] in board.DRIVE]
    assert drives == [("drive", "p1", "cleaner"), ("step", "p1", "sweeper"), ("arrive", "p1", "cleaner")]
    assert ev[ops.index(next(o for o in ops if o["op"] == "drive"))]["t"] == oldtalk.when("2026-12-20T10:01:00.000Z"), "a step is at the time it really happened"
    assert {o["name"] for o in ops if o["op"] == "crew"} == {"cleaner", "sweeper"} and not any(o.get("session") for o in ops if o["op"] == "crew"), "nobody of an old talk is woken"
    assert ops[-1]["op"] == "map" and ops[-1]["replay"]["words"] == 3
    b = board.Board(ev)
    assert not b.missing() and b.places["p1"]["state"] == "arrived"
    assert all(m[0]["content"] in (planner.RULES, oldtalk.ASSIGN) for m in calls), "the model is called only through the planner"
    assert not (home / "maps" / "draft.jsonl").exists(), "the draft stays out of the real maps"


def test_check_finds_a_changed_word(tmp_path, monkeypatch, home):
    pretend(monkeypatch)
    f = record(tmp_path)
    mid = oldtalk.build(f, words=1, say=lambda s: None)["id"]
    assert oldtalk.check(f, mid, words=1) == [] and oldtalk.check(f, mid) == [2, 3]
    board.put(mid, "x", [{"op": "said", "text": "Clean the disk, then tell me how much is FREE."}])
    assert oldtalk.check(f, mid) == [2, 3]
    assert oldtalk.build(f, words=1, say=lambda s: None)["id"] == "old-abcd1234-2", "an old map is never written over"
