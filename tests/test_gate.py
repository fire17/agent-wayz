"""The gate: nobody ends a turn beside open road. And closing what was launched."""
import io, json, sys, time
import pytest
from agentwaze import board, gate
from test_launch import go, now_, world  # noqa: F401


@pytest.fixture
def way(tmp_path, monkeypatch):
    monkeypatch.setattr(board, "HOME", tmp_path)
    board.put("m", "you", [{"op": "said", "text": "Build it."}, {"op": "place", "id": "a", "title": "Engine", "said": [1], "who": "ada"}, {"op": "place", "id": "b", "title": "Button", "after": ["a"], "who": "ada"}, {"op": "place", "id": "c", "title": "Other", "who": "ben"}])
    board.put("m", "ada", [{"op": "crew", "name": "ada", "session": "S"}])

    def ends(session="S"):
        out = io.StringIO(); monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"session_id": session}))); monkeypatch.setattr(sys, "stdout", out); gate.main(); return json.loads(out.getvalue())["reason"] if out.getvalue() else ""
    return ends


def test_who_has_open_road_goes_on(way):
    said = way(); assert '"Engine" (a) on m' in said and "Button" not in said and "Other" not in said and "no permission" in said
    board.put("m", "ada", [{"op": "drive", "id": "a", "text": "on it"}]); assert "begun" in way() and "no reason to rest" in way()

def test_who_said_how_it_stands_may_rest(way):
    for o in ({"op": "wait", "id": "a", "text": "the key"}, {"op": "block", "id": "a", "text": "no key"}): board.put("m", "ada", [o]); assert not way()
    board.put("m", "ada", [{"op": "arrive", "id": "a", "text": "runs"}]); assert '"Button" (b)' in way()          # and what became free is next

def test_never_in_circles(way): assert way() and way() and not way() and not way(); board.put("m", "ada", [{"op": "step", "id": "a", "text": "half"}, {"op": "drive", "id": "a", "text": "again"}]); assert way()

def test_the_person_lets_it_rest(way): board.put("m", "you", [{"op": "calm", "name": "ada", "on": True}]); assert not way()

@pytest.mark.parametrize("words", ["Wait, don't do anything until I am back.", "תפסיקו הכל"])
def test_the_gate_lets_rest_who_was_told_to_wait(way, words):
    board.put("m", "ben", [{"op": "crew", "name": "ben", "session": "T"}]); board.put("m", "you", [{"op": "said", "text": words, "who": "you"}], person=True); assert not way() and not way("T"); board.put("m", "ben", [{"op": "said", "text": "Go on", "who": "you"}]); assert not way()
    board.put("m", "you", [{"op": "said", "text": "Go on.", "who": "you"}], person=True); assert "still open for you" in way()

def test_others_are_never_held(way): assert not way("somebody") and not way("")

def test_a_broken_gate_stands_open(way, monkeypatch): monkeypatch.setattr(gate, "open_for", lambda s: 1 / 0); assert not way()


def test_every_launched_session_has_the_gate(world, monkeypatch):  # noqa: F811
    import os
    from agentwaze import launch
    go(world, "b"); got = {}; monkeypatch.setattr(os, "execvpe", lambda p, a, e: got.update(a=a)); monkeypatch.setattr(os, "chdir", lambda d: None); launch.go(world.rows[0]["file"]); a = got["a"]
    assert "gate.py" in json.loads(a[a.index("--settings") + 1])["hooks"]["Stop"][0]["hooks"][0]["command"] and "Your waypoint" in a[-1]


def test_closing_only_who_is_done(world):  # noqa: F811
    kills = lambda: [c for c in world.log() if c[0] == "kill-session"]; go(world, "b"); r = world.rows[0]; world.s.now[r["session"]] = ("works", 1.0); world.tick(time.time() + 1); close = lambda by="lab": world.ask({"do": "close", "map": "m", "stops": ["b"], "by": by})["told"]
    assert "still at work" in close() and not kills()
    world.s.now[r["session"]] = ("needs", 1.0); assert "asks something" in close("you") and not kills()
    world.s.now[r["session"]] = ("rests", 1.0); assert "only the person" in close() and not kills()
    board.put("m", "dictate-button", [{"op": "arrive", "id": "b", "text": "there"}]); assert close() == "dictate-button is closed." and kills() == [["kill-session", "-t", "=waze-m-b"]] and world.rows[0]["open"].endswith(f"claude --resume {r['session']}")
    assert "closed already" in close() and any("lab closed dictate-button" in e["o"].get("text", "") for e in board.read("m"))

def test_who_launched_is_named(world):  # noqa: F811
    p = world.ask({"do": "plan", "map": "m", "stops": ["x0"]}); world.ask({"do": "launch", "map": "m", "stops": ["x0"], "by": "lab", "prompts": {"x0": p["stops"][0]["prompt"]}}); world.tick(time.time() + 10)
    assert "Launched by lab" in now_().crew["side-road-0"]["does"] and [e["by"] for e in board.read("m") if "launched side-road-0" in e["o"].get("text", "")] == ["lab"]
    with pytest.raises(board.Refused, match="not on this map"): world.ask({"do": "launch", "map": "m", "stops": ["x1"], "by": "nobody", "prompts": {"x1": "x"}})

def test_what_he_refused_or_answered_to_leave_holds_nobody(way):
    board.put("m", "ada", [{"op": "ask", "id": "a", "text": "Delete it?", "options": ["Delete it", "Leave it, do not touch it"]}]); board.put("m", "you", [{"op": "answer", "id": "a", "text": "Leave it, do not touch it"}], person=True); assert "Engine" not in way()
    board.put("m", "you", [{"op": "no", "id": "a", "text": "leave it"}], person=True); assert "Engine" not in way() and '"Button" (b)' in way()                      # the road leads past it
    board.put("m", "ada", [{"op": "change", "id": "b", "oneway": True, "oneway_why": "it is sent"}]); assert not way()

def test_an_agent_that_launches_sets_no_gear_in_his_name(world):  # noqa: F811
    p = world.ask({"do": "plan", "map": "m", "stops": ["x0"]}); world.ask({"do": "launch", "map": "m", "stops": ["x0"], "by": "lab", "gear": "low", "prompts": {"x0": p["stops"][0]["prompt"]}}); world.tick(time.time() + 10)
    assert not [e for e in board.read("m") if e["o"]["op"] == "gear"]
