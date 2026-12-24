import json, sys, threading, time
from pathlib import Path
import pytest
from agentwaze import board, crew, harness, phrases, planner, tools, voice, watch

HERE = Path(__file__).parent


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(board, "HOME", tmp_path); monkeypatch.setenv("WAZE_REALTALK", f"{sys.executable}\n{HERE / 'pretend_engine.py'}"); return tmp_path


def road(mid="m"):
    board.put(mid, "you", [{"op": "said", "text": "Build the engine, then the button. Test it all."}, {"op": "map", "title": "The Job", "goal": "a talking map"}, {"op": "crew", "name": "lab"},
                           {"op": "place", "id": "a", "title": "Runnable engine", "said": [1], "who": "lab"}, {"op": "place", "id": "b", "title": "Dictate button", "after": ["a"], "said": [2]}, {"op": "place", "id": "c", "title": "Final test", "after": ["a", "b"], "said": [3]}])
    return mid


def test_no_word_is_lost():
    for text in ("one. two, three - four: five!", "שלום, אנחנו פותחים עגלת קפה, ביום שישי. כן.", "a " * 90, "x"):
        got = phrases.cut(text); assert all(text[a:b] == text[a:b].strip() for a, b in got)
        import re; assert re.findall(r"\w+", " ".join(text[a:b] for a, b in got)) == re.findall(r"\w+", text)

def test_numbers(): assert phrases.numbers(["4-6", 9, "11", None, True]) == [4, 5, 6, 9, 11]

def test_the_way_through_a_map():
    m = road(); b = board.Board(board.read(m)); assert [p["id"] for p in b.ready()] == ["a"] and b.waits("c") == ["a", "b"] and not b.missing()
    assert board.put(m, "me", [{"op": "drive", "id": "b"}])[1] == ["b was meant to wait for a"]
    board.put(m, "lab", [{"op": "arrive", "id": "a", "text": "runs"}]); b = board.Board(board.read(m)); assert b.places["a"]["state"] == "arrived" and b.waits("b") == []

@pytest.mark.parametrize("op", [{"op": "drive", "id": "zz"}, {"op": "arrive", "id": "a"}, {"op": "nonsense"}, {"op": "change", "id": "a", "after": ["c"]}, {"op": "said", "text": " … "}, {"op": "place", "id": "../x"}, {"op": "change", "id": "a", "size": "big"}])
def test_nonsense_changes_nothing(op):
    m = road(); before = board.read(m)
    with pytest.raises(board.Refused): board.put(m, "x", [{"op": "note", "text": "ok"}, op])
    assert board.read(m) == before

def test_a_map_id_cannot_leave_its_folder():
    for bad in ("../x", "a/b", "", "."):
        with pytest.raises(board.Refused): board.file_of(bad)

def test_many_writers_lose_nothing():
    m = road(); n = len(board.read(m)); ts = [threading.Thread(target=lambda i=i: [board.put(m, f"w{i}", [{"op": "note", "text": f"{i}/{k}"}]) for k in range(15)]) for i in range(6)]
    [t.start() for t in ts]; [t.join() for t in ts]; ev = board.read(m); assert len(ev) == n + 90 and [e["n"] for e in ev] == list(range(1, len(ev) + 1))

def test_finding_places_as_people_say_them():
    b = board.Board(board.read(road())); assert [tools.find(b, x)["id"] for x in ("the runnable engine", "engine", "dictate", "Final  TEST!", "dictat button")] == ["a", "a", "b", "c", "b"]
    with pytest.raises(tools.Unsure, match="no place"): tools.find(b, "kitchen")

def test_changes_by_voice():
    m = road()
    tools.change(m, "dictate", "name", "Dictation"); tools.change(m, "final test", "do_not_wait_for", "dictation"); tools.change(m, "dictation", "remove")
    b = board.Board(board.read(m)); assert list(b.places) == ["a", "c"] and b.places["c"]["after"] == ["a"] and not b.missing()
    with pytest.raises(board.Refused): tools.change(m, "engine", "wait_for", "final test")

def test_what_is_told_is_true():
    m = road(); board.put(m, "lab", [{"op": "block", "id": "a", "text": "no key"}]); s = tools.summary(m); assert "0 reached" in s and "Runnable engine: no key" in s
    assert "waits for Runnable engine" in tools.look(m, "waiting") and "Build the engine" in tools.look(m, "place", "engine") and "Final test" in tools.look(m, "place", "dictate")


class Page:
    """Answers as the page would, and keeps what it was told."""
    def __init__(self, v): self.v, self.got = v, []; threading.Thread(target=self.run, daemon=True).start()
    def run(self):
        n = 0
        while True:
            n, news = self.v.since(n); self.got += news
            for d in news:
                if d.get("do"): self.v.answered(d["call"], {"ok": True, "did": d["do"]}, {"look": "Nest", "time": "now"})
            time.sleep(.01)
    def until(self, test, secs=5):
        end = time.time() + secs
        while time.time() < end:
            if hit := next((d for d in self.got if test(d)), None): return hit
            time.sleep(.01)
        raise AssertionError(f"never came; got {self.got[-6:]}")


@pytest.fixture
def talk():
    m = road(); planned = []; v = voice.Voice(lambda: {}, planned.append); v.planned = planned; p = Page(v); v.mode("talk", "p1", m); p.until(lambda d: d.get("state", {}).get("mic")); yield v, p, m; v.close()

def reply(p, v, text): n = len(p.got); v.send(do="type", text=text); return json.loads(p.until(lambda d: d.get("is") == "reply" and d in p.got[n:])["text"]) if "{" in p.until(lambda d: d.get("is") == "reply" and d in p.got[n:])["text"] else p.got[-1]["text"]

def test_it_moves_the_screen(talk):
    v, p, m = talk; got = reply(p, v, 'tool go {"to": "place", "place": "dictate"}'); assert got["did"] == {"name": "go", "args": {"to": "place", "place": "b"}}

def test_a_wish_goes_on_the_map_in_its_own_words(talk):
    v, p, m = talk; reply(p, v, 'tool tell {"words": "גם על ווינדוס בבקשה"}'); last = [e for e in board.read(m) if e["o"]["op"] == "said"][-1]; assert last["o"]["text"] == "גם על ווינדוס בבקשה" and last["by"] == "you" and v.planned == [m]

@pytest.mark.parametrize("call", ['tool go {"to": "place", "place": "kitchen"}', 'tool rm {"all": true}', 'tool change {"place": "engine", "what": "explode"}', 'tool show {"map": "nowhere"}'])
def test_it_is_told_when_something_cannot_be_done(talk, call):
    v, p, m = talk; got = reply(p, v, call); assert got["ok"] is False and got["why"]

def test_the_page_that_does_not_answer(monkeypatch):
    monkeypatch.setattr(voice, "ANSWER_WITHIN", .2); v = voice.Voice(); assert v.screen_do({"name": "go", "args": {}}, "c")["ok"] is False and not v.waiting

def test_off_when_the_last_page_is_gone(talk, monkeypatch):
    v, p, m = talk; monkeypatch.setattr(voice, "ALONE", .05); v.tick(1); assert v.state["mode"] == "talk"; v.tick(0); time.sleep(.1); v.tick(0); assert v.state["mode"] == "off" and v.process is None

def test_the_user_can_send_it_away(talk):
    v, p, m = talk; v.send(do="type", text="asked off"); p.until(lambda d: d.get("state", {}).get("mode") == "off")

def test_an_engine_that_dies_is_not_pretended_to_listen(talk):
    v, p, m = talk; v.send(do="type", text="die"); s = p.until(lambda d: d.get("state", {}).get("mode") == "off")["state"]; assert s["problem"] and not s["mic"]; v.mode("talk", "p1", m); assert v.state["mode"] == "talk"

def test_no_realtalk(monkeypatch):
    monkeypatch.setenv("WAZE_REALTALK", "/nowhere/realtalk"); v = voice.Voice(); s = v.mode("dictate", "p", ""); assert s["mode"] == "off" and "could not be started" in s["problem"]

def test_it_knows_this_map_and_nothing_else(talk, home):
    v, p, m = talk; board.put("other", "you", [{"op": "said", "text": "the secret is 4711"}, {"op": "place", "id": "x", "title": "Secret 4711"}]); v.tell(force=True); time.sleep(.2); assert "4711" not in (home / "voice.json.log").read_text() + (home / "voice.json").read_text()

def test_only_the_description_of_an_action_is_shown():
    row = lambda *blocks: {"type": "assistant", "message": {"content": list(blocks)}}; say = watch.Watch.say
    assert say(row({"type": "tool_use", "name": "Bash", "input": {"command": "cat ~/.ssh/id", "description": "Read a file"}})) == ("Read a file", True)
    assert say(row({"type": "tool_use", "name": "Bash", "input": {"command": "cat ~/.ssh/id"}})) == ("Running a command", False)
    assert say(row({"type": "tool_use", "name": "Write", "input": {"file_path": "/a/b/key.txt", "content": "SECRET"}})) == ("Writing key.txt", True) and say({"type": "user"}) == ("", False)

def test_nothing_is_told_before_there_is_somebody_to_hear(talk, home):
    v, p, m = talk; time.sleep(.2); did = [json.loads(line)["do"] for line in (home / "voice.json.log").read_text().splitlines()]; assert did[0] == "mode" and set(did[1:]) >= {"keywords", "context"} and not v.state["problem"]

def test_an_agent_is_not_a_place():
    m = road(); board.put(m, "realtalk-lab", [{"op": "crew", "name": "realtalk-lab"}, {"op": "drive", "id": "a", "text": "x"}])
    for name in ("the lab", "realtalk lab", "המעבדה"): assert "realtalk-lab is on the way to Runnable engine" in tools.look(m, "place", name)
    assert "Nothing is blocked" in tools.look(m, "now")

def test_the_buttons_wait_for_a_released_engine(monkeypatch):
    assert not voice.able("1.14") and voice.able("1.15") and voice.able("2.0.1") and not voice.able("")
    v = voice.Voice(); v.look_for_engine(); assert v.state["able"] and v.state["mode"] == "off" and v.process is None
    monkeypatch.setenv("WAZE_REALTALK", "/nowhere/realtalk"); v = voice.Voice(); v.look_for_engine(); assert not v.state["able"]


class Pretend(crew.Sessions):
    """Sessions that say what the test wants, and keep what they were told."""
    def __init__(self): self.now, self.told = {}, []
    def state(self, session): return self.now.get(session, ("gone", 0.0))
    def tell(self, session, text): self.told.append((session, text))

@pytest.fixture
def night():
    m = road(); board.put(m, "lab", [{"op": "crew", "name": "lab", "session": "S"}], t=1000); s = Pretend(); return m, s, crew.Watchman(s)

def is_(m, name="lab"): return crew.Life(board.read(m)).states.get(name, {}).get("is")

@pytest.mark.parametrize("state, op, want", [("works", None, "works"), ("needs", None, "needs"), ("gone", None, "gone"), ("rests", {"op": "wait", "id": "a", "text": "the release", "on": "d"}, "waits"), ("rests", {"op": "arrive", "id": "a", "text": "runs"}, "done"), ("rests", {"op": "block", "id": "a", "text": "no key"}, "done")])
def test_everybody_else_is_left_alone(night, state, op, want):
    m, s, w = night; s.now["S"] = (state, 1000.0); board.put(m, "x", [{"op": "place", "id": "d", "title": "Release", "who": "goni"}], t=1000)
    if op: board.put(m, "lab", [op], t=1001)
    for t in range(1100, 9000, 50): w.look(t)
    assert is_(m) == want and not s.told

def test_the_person_can_let_it_rest(night):
    m, s, w = night; now = time.time(); s.now["S"] = ("rests", now - 1000); board.put(m, "you", [{"op": "calm", "name": "lab", "on": True}])
    for t in range(0, 5000, 50): w.look(now + t)
    with pytest.raises(board.Refused, match="Only the person"): w.wake(m, "lab", by="goni")
    assert not s.told and "woken" in w.wake(m, "lab", by="you") and len(s.told) == 1

@pytest.mark.parametrize("state, why", [("works", "is working"), ("needs", "question for you")])
def test_no_waking_who_is_not_asleep(night, state, why):
    m, s, w = night; s.now["S"] = (state, 0.0)
    with pytest.raises(board.Refused, match=why): w.wake(m, "lab")
    assert not s.told

def test_a_session_is_read_as_it_is(tmp_path):
    import os; d = tmp_path / "sessions"; d.mkdir(); row = lambda pid, **k: (d / f"{pid}.json").write_text(json.dumps({"pid": pid, "sessionId": f"s{pid}", "statusUpdatedAt": 5000, **k})); row(os.getpid(), status="idle"); row(999999, status="busy"); (d / "x.json").write_text("{half")
    s = crew.Sessions(tmp_path); assert s.state(f"s{os.getpid()}") == ("rests", 5.0) and s.state("s999999")[0] == "gone"
    with pytest.raises(board.Refused): s.tell(f"s{os.getpid()}", "x")


def record(tmp_path, rows):
    f = tmp_path / "s.jsonl"; iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(t))
    with open(f, "a") as fh:
        for t, d in rows: fh.write(json.dumps({"timestamp": iso(t), **d}) + "\n")
    return f
use = lambda i, name, **k: {"type": "assistant", "message": {"model": "claude-opus-5-6", "usage": {"input_tokens": 5, "cache_read_input_tokens": 499995}, "content": [{"type": "tool_use", "id": i, "name": name, "input": k}]}, "effort": "high"}
got = lambda i, text, **k: {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": i, "content": text, **k}]}}
told = lambda task, how: {"type": "user", "message": {"content": f"<task-notification><task-id>{task}</task-id>{how}</task-notification>"}}

def test_what_an_agent_has_with_it(tmp_path):
    f = record(tmp_path, [(100, use("1", "Bash", command="secret-command", description="Run the tests")), (101, got("1", "Command running in background with ID: bab12c. Output …")), (102, use("2", "Read", file_path="/x/notes.md")), (103, got("2", "SECRET CONTENT")),
                          (104, use("3", "Monitor", description="errors in the log", command="tail")), (105, got("3", "Monitor started (task mon777, timeout 300000ms).")), (106, told("mon777", "<event>line</event>")), (107, use("4", "Agent", description="Read the docs", prompt="long")), (108, got("4", "Async agent launched successfully. agentId: abc999def")),
                          (109, use("5", "mcp__claude_ai_Gmail__search")), (110, {"type": "user", "isCompactSummary": True, "uuid": "u", "message": {"content": "x"}}), (111, {"type": "user", "uuid": "l", "message": {"content": '<cross-session-message from="uds:x" from-name="realtalk">hi</cross-session-message>'}})])
    tr = harness.Trace(f); tr.look(); by = {p["b"]: p for p in tr.since(0, 0)}
    assert set(by) == {"shell", "read", "monitor", "helper", "connector", "fold", "letter"} and by["shell"]["e"] is None and by["read"]["e"] == 103 and by["monitor"]["n"] == 1 and by["letter"]["from"] == "realtalk" and tr.fuel == 500000 and tr.effort == "high"
    assert "secret" not in json.dumps(tr.since(0, 0)).lower()
    v = tr.version; record(tmp_path, [(120, told("bab12c", "<status>failed</status>")), (121, told("mon777", "<status>completed</status>")), (122, use("6", "TaskStop", task_id="abc999def"))]); tr.look(); now = {p["b"]: p for p in tr.since(v, 0)}
    assert now["shell"]["e"] == 120 and now["shell"]["how"] == "failed" and now["monitor"]["e"] == 121 and now["helper"]["how"] == "stopped" and "read" not in now
    with open(f, "a") as fh: fh.write('{"half')
    tr.look(); assert tr.rest == b'{"half'

def test_a_new_block_is_only_data(home):
    good = {"id": "tests", "name": "Tests", "meaning": "It checks its work", "icon": "M9 3h6M10 3v6l-5 9h14l-5-9V3", "when": {"tools": ["Bash"], "says": ["test", "pytest"]}}
    b = harness.check(good); harness.keep(b); every = harness.blocks(); assert every[-1]["id"] == "tests"
    assert [harness.kind("Bash", s, bg, every) for s, bg in (("Run the tests", True), ("Show the latest", False), ("Start the server", True), ("Pytest again", False))] == ["tests", "command", "shell", "tests"]
    harness.keep(None, drop="tests"); assert harness.kind("Bash", "Run the tests", True, harness.blocks()) == "shell"
    for bad in ({**good, "icon": "M0 0<script>"}, {**good, "icon": "url(x)"}, {**good, "id": "shell"}, {**good, "id": "../x"}, {**good, "when": {}}, {**good, "when": {"says": ["a"]}}, None, {"id": "x"}):
        with pytest.raises(board.Refused): harness.check(bad)

def test_every_block_can_be_drawn():
    every = json.loads(harness.MINE.read_text()); assert len({b["id"] for b in every}) == len(every)
    for b in every: assert b["name"] and b["meaning"] and (b.get("figure") or harness.ICON.fullmatch(b["icon"])), b["id"]

def test_a_wish_that_needs_building_is_not_forced(monkeypatch):
    answers = iter([{"id": "x"}, {"id": "ship", "name": "Shipping", "meaning": "It sends work out", "icon": "M4 12h16M14 6l6 6-6 6", "when": {"says": ["push"]}}, {"build": "a sound when done"}]); monkeypatch.setattr(planner, "stream", lambda talk: iter([next(answers)]))
    assert planner.block("show pushes", [], [])["id"] == "ship" and planner.block("a sound", [], []) == {"build": "a sound when done"}

def test_the_words_of_a_person_are_never_shortened(home):
    words = "\n".join(f"Wish number {i}, said slowly and completely." for i in range(400)) + " And this is the very end"
    board.put("long", "you", [{"op": "said", "text": words}]); e = board.read("long")[0]["o"]; assert e["text"] == words and e["phrases"][-1]["b"] == len(words)
    with pytest.raises(board.Refused, match="in parts"): board.put("long", "you", [{"op": "said", "text": "a " * board.WORDS}])
    assert len(board.read("long")) == 1
