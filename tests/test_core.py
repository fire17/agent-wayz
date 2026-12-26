"""Questions, one-way places, upgrades, gears, and who is due when. No clock, no session, no page is needed for any of it."""
import json
import pytest
from agentwaze import board, cli, crew, planner


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(board, "HOME", tmp_path); monkeypatch.delenv("CLAUDE_CODE_SESSION_ID", raising=False); monkeypatch.delenv("WAZE_AS", raising=False)
    monkeypatch.setattr(planner, "plan", lambda mid: {"open": []}); return tmp_path


def road(mid="m", **pub):
    board.put(mid, "you", [{"op": "said", "text": "Build it. Then publish it."}, {"op": "crew", "name": "lab", "session": "S"}, {"op": "place", "id": "a", "title": "Engine", "who": "lab", "said": [1]},
                           {"op": "place", "id": "pub", "title": "Publish", "who": "lab", "said": [2], "oneway": True, "oneway_why": "everybody can see it", **pub}], t=1000)
    return mid

def now_(m): return board.Board(board.read(m))
def is_(m, now=2000, state="rests"): return crew.judge(now_(m), "lab", state, now)
def ask(pid="a", **k): return {"op": "ask", "id": pid, "text": "Red or blue?", "options": ["red", "blue"], **k}
def person(m, *ops, **k): return board.put(m, "you", list(ops), person=True, **k)
def yes(m, pid="pub", **k): return person(m, {"op": "yes", "id": pid, "read": {**now_(m).read_of(pid), **k}})            # as the page sends it: with what stood there
def refused(why, m, *ops, **k):
    before = board.read(m)
    with pytest.raises(board.Refused, match=why or None) as e: board.put(m, k.pop("by", "lab"), list(ops), **k)
    assert board.read(m) == before; return str(e.value)


# ── one-way places ──────────────────────────────────────────────────────────

@pytest.mark.parametrize("op", ["drive", "step", "arrive"])
def test_nobody_goes_where_there_is_no_way_back_without_a_yes(op):
    m = road(); why = refused("no way back", m, {"op": op, "id": "pub", "text": "x"}); assert "everybody can see it" in why and "waze ask m pub" in why and "go on with the rest (a)" in why
    board.put(m, "you", [{"op": "yes", "id": "pub"}], person=True); board.put(m, "lab", [{"op": op, "id": "pub", "text": "x"}]); assert now_(m).places["pub"]["yes"]

def test_a_yes_and_a_no_come_from_the_person_only():
    m = road()
    for op in ("yes", "no"):
        for by in ("you", "lab"): refused("only the person", m, {"op": op, "id": "pub"}, by=by)
    for args in (["yes", m, "pub"], ["no", m, "pub"], ["--as", "you", "yes", m, "pub"], ["--as", "you", "op", m, '{"op":"yes","id":"pub"}']):
        with pytest.raises(board.Refused, match="person"): cli.run(args)
    assert not now_(m).places["pub"].get("yes")

@pytest.mark.parametrize("op", [{"op": "change", "id": "pub", "yes": 5}, {"op": "place", "id": "pub", "title": "Publish", "yes": 5, "state": "arrived"}, {"op": "wait", "id": "pub", "text": "x", "yes": 5}, {"op": "block", "id": "pub", "text": "x", "yes": 5}])
def test_a_yes_cannot_be_slipped_in(op):
    m = road(); board.put(m, "lab", [op]); assert now_(m).gate("pub"); refused("no way back", m, {"op": "drive", "id": "pub"})

def test_an_agent_cannot_take_the_gate_away():
    m = road(); refused("Only the person", m, {"op": "change", "id": "pub", "oneway": False}); refused("Only the person", m, {"op": "place", "id": "pub", "title": "P", "oneway": "false"})
    board.put(m, "you", [{"op": "change", "id": "pub", "oneway": False}], person=True); board.put(m, "lab", [{"op": "drive", "id": "pub"}])

def test_a_yes_is_for_what_stood_there():
    m = road(); yes(m)
    board.put(m, "planner", [{"op": "change", "id": "pub", "said": [1, 2], "title": "Publish"}]); assert not now_(m).gate("pub")
    board.put(m, "planner", [{"op": "change", "id": "pub", "do": "Send it to every customer"}]); assert now_(m).gate("pub")
    yes(m); board.put(m, "lab", [{"op": "arrive", "id": "pub", "text": "out"}]); assert not now_(m).gate("pub") and not now_(m).waits("pub")
    refused("new yes", m, {"op": "drive", "id": "pub"}); board.put(m, "lab", [{"op": "back", "id": "pub", "text": "once more"}]); assert now_(m).gate("pub")
    yes(m); board.put(m, "lab", [{"op": "arrive", "id": "pub", "text": "out"}, {"op": "block", "id": "pub", "text": "hm"}]); refused("no way back", m, {"op": "drive", "id": "pub"})

def test_a_no_ends_it():
    m = road(); board.put(m, "you", [{"op": "no", "id": "pub", "text": "not this year"}], person=True)
    assert "not this year" in refused("said no", m, {"op": "drive", "id": "pub"}) and [p["id"] for p, *_ in crew.way(now_(m), "lab", 2000)["held"]] == []
    board.put(m, "lab", [{"op": "arrive", "id": "a", "text": "runs"}]); assert is_(m)["is"] == "done"
    board.put(m, "you", [{"op": "yes", "id": "pub"}], person=True); p = now_(m).places["pub"]; assert p["yes"] and "no" not in p
    refused("has a way back", m, {"op": "yes", "id": "a"}, person=True)

def test_a_gate_holds_the_place_and_what_comes_after():
    m = road(); board.put(m, "you", [{"op": "place", "id": "z", "title": "Tell", "after": ["pub"]}]); b = now_(m)
    assert b.waits("pub") == ["pub"] and b.waits("z") == ["pub"] and [p["id"] for p in b.ready()] == ["a"]
    board.put(m, "lab", [{"op": "arrive", "id": "a", "text": "runs"}]); got = is_(m); assert got["is"] == "waits" and "your yes" in got["text"]
    board.put(m, "you", [{"op": "yes", "id": "pub"}], person=True); assert is_(m)["is"] == "sleeps"

def test_marked_on_the_way_it_stops_there():
    m = road(); board.put(m, "lab", [{"op": "arrive", "id": "a", "text": "runs"}, {"op": "place", "id": "d", "title": "Delete", "who": "lab"}, {"op": "drive", "id": "d"}, {"op": "change", "id": "d", "oneway": True}, {"op": "drop", "id": "pub"}])
    refused("no way back", m, {"op": "arrive", "id": "d", "text": "gone"}); assert is_(m)["is"] == "waits"


# ── questions and upgrades ──────────────────────────────────────────────────

def test_a_question_does_not_change_its_place():
    m = road(); board.put(m, "lab", [{"op": "drive", "id": "a"}, ask(best="blue")]); p = now_(m).places["a"]; q = p["question"]
    assert p["state"] == "driving" and (q["text"], q["options"], q["best"], q["by"]) == ("Red or blue?", ["red", "blue"], "blue", "lab") and q["t"]
    board.put(m, "you", [{"op": "answer", "id": "a", "text": "green, in fact"}]); p = now_(m).places["a"]; assert "question" not in p and p["answered"]["text"] == "green, in fact" and p["answered"]["question"] == "Red or blue?" and p["state"] == "driving"
    refused("no open question", m, {"op": "answer", "id": "a", "text": "again"})

@pytest.mark.parametrize("bad", [{"options": []}, {"options": ["one"]}, {"options": ["a", "a "]}, {"options": list("abcde")}, {"options": "red"}, {"text": ""}, {"best": "green"}, {"id": "nowhere"}])
def test_a_question_nobody_could_prepare_for_is_refused(bad): refused("", road(), {**ask(), **bad})

def test_a_question_jams_only_where_there_is_a_way_back():
    m = road(); assert is_(m)["is"] == "sleeps"
    board.put(m, "lab", [ask()]); got = is_(m); assert got["is"] == "jams" and got["on"] == ["a"] and "Red or blue?" in got["text"]
    assert [is_(m, state=s)["is"] for s in ("works", "needs", "gone")] == ["works", "needs", "gone"]
    board.put(m, "lab", [{"op": "arrive", "id": "a", "text": "both are there, blue is on"}, ask("pub")]); assert is_(m)["is"] == "waits"        # the question may go on standing at a reached place
    board.put(m, "you", [{"op": "yes", "id": "pub"}], person=True); got = is_(m); assert got["is"] == "waits" and "answer" in got["text"]
    board.put(m, "you", [{"op": "answer", "id": "pub", "text": "red"}]); assert is_(m)["is"] == "sleeps"

def test_resting_on_a_question_is_a_jam_but_a_real_wait_is_not():
    m = road(); board.put(m, "lab", [ask(), {"op": "wait", "id": "a", "text": "the user's answer"}], t=1000); assert is_(m, 1010)["is"] == "jams"
    board.put(m, "x", [{"op": "place", "id": "r", "title": "Release"}]); board.put(m, "lab", [{"op": "wait", "id": "a", "text": "the release", "on": ["r"]}], t=1000); assert is_(m, 1010)["is"] == "waits"

def test_an_upgrade_stays_on_the_road():
    m = road(); refused("not reached", m, {"op": "upgrade", "id": "a", "text": "faster"}); board.put(m, "lab", [{"op": "arrive", "id": "a", "text": "runs"}]); refused("better", m, {"op": "upgrade", "id": "a"})
    board.put(m, "lab", [{"op": "upgrade", "id": "a", "text": "faster"}, {"op": "upgrade", "id": "a", "text": "twice as fast"}]); p = now_(m).places["a"]; assert p["upgrades"] == 2 and p["upgraded"]["text"] == "twice as fast" and p["state"] == "arrived" and p["text"] == "runs"


# ── gears, and who is due ───────────────────────────────────────────────────

def test_only_the_person_sets_gears():
    m = road(); refused("only the person", m, {"op": "gear", "name": "lab", "gear": "full"}); refused("no gear", m, {"op": "gear", "name": "lab", "gear": "turbo"}, person=True); refused("nobody", m, {"op": "gear", "name": "x", "gear": "low"}, person=True)
    assert crew.Life(board.read(m)).gear["lab"] == "high"; board.put(m, "you", [{"op": "gear", "name": "lab", "gear": "low"}], person=True); assert crew.Life(board.read(m)).gear["lab"] == "low"
    with pytest.raises(board.Refused, match="only the person sets gears.*gear low now: One thing at a time"): cli.run(["gear", m, "lab", "full"])

def test_every_gear_is_whole():
    assert tuple(crew.GEARS) == board.GEARS and [g["letter"] for g in crew.GEARS.values()] == list("P1234")
    for g in crew.GEARS.values(): assert set(g) == {"letter", "sleeps", "again", "tries", "jam", "scouts", "effort", "says"} and "effort" in g["says"].lower() + "effort" * (g["letter"] == "P")
    json.dumps(crew.GEARS)

@pytest.mark.parametrize("gear, wake, jam, again, tries, scouts", [("park", None, None, 0, 0, 0), ("low", 600, 300, 1800, 1, 0), ("normal", 90, 45, 300, 3, 0), ("high", 45, 25, 180, 4, 1), ("full", 20, 12, 90, 6, 3)])
def test_a_gear_changes_who_is_due_and_when(gear, wake, jam, again, tries, scouts):
    for due, first, memory, most in ((crew.wake_due, wake, "wakes", tries), (crew.jam_due, jam, "cleared", tries), (crew.scout_due, wake, "scouted", scouts)):
        life, times, t = crew.Life([]), [], 1000
        for now in range(t, t + 400_000):
            if due(life, "lab", gear, t, now): times.append(now - t); getattr(life, memory)["lab"].append(now)
        assert len(times) == most and (not times or times[0] == first)
        assert [b - a for a, b in zip(times, times[1:])] == [again * 2 ** i + 1 for i in range(max(0, most - 1))]
        calm = crew.Life([{"n": 1, "t": 1, "by": "you", "o": {"op": "calm", "name": "lab", "on": True}}]); assert not due(calm, "lab", gear, t, t + 5000)

def test_what_a_life_remembers():
    m = road(); say = lambda guide, **k: {"op": "told", "name": "lab", "guide": guide, "text": "x", **k}; life = lambda: crew.Life(board.read(m))
    board.put(m, "marshal", [say("marshal", upto=4)], t=5); board.put(m, "scout", [say("scout")], t=6); assert "lab" not in life().told        # those did not carry the person's words
    board.put(m, "courier", [say("courier", upto=3)], t=7); got = life(); assert got.told["lab"] == 3 and got.cleared["lab"] == [5] and got.scouted["lab"] == [6]
    refused("upto", m, say("courier", upto=99)); board.put(m, "watchman", [{"op": "wake", "name": "lab"}], t=8); assert life().wakes["lab"] == [8]
    board.put(m, "lab", [{"op": "step", "id": "a", "text": "going"}]); got = life(); assert got.wakes["lab"] == [8] and got.cleared["lab"] == [5] and got.scouted["lab"] == [6]
    board.put(m, "you", [{"op": "said", "text": "And a button."}], t=500); assert life().scouted["lab"] == [6]                       # words alone are nothing to look at yet
    board.put(m, "lab", [{"op": "arrive", "id": "a", "text": "there"}], t=505); got = life(); assert not got.scouted["lab"] and not crew.scout_due(got, "lab", "high", 100, 510) and crew.scout_due(got, "lab", "high", 100, 545)

class Pretend(crew.Sessions):
    def __init__(self): self.now, self.told = ("rests", 1000.0), []
    def state(self, session): return self.now
    def tell(self, session, text): self.told.append(text)

@pytest.mark.parametrize("gear, least, most", [("park", None, 0), ("low", 600, 1), ("normal", 90, 3), ("high", 45, 4), ("full", 20, 6)])
def test_the_watchman_wakes_by_gear_and_does_not_nag(monkeypatch, gear, least, most):
    m = road(); board.put(m, "you", [{"op": "gear", "name": "lab", "gear": gear}], t=1000, person=True); s, clock, when = Pretend(), [0], []; w = crew.Watchman(s); monkeypatch.setattr(board.time, "time", lambda: clock[0])
    for t in [1005, *range(1016, 80_000, 4)]:
        clock[0] = t; w.look(t)
        if len(s.told) > len(when): when.append(t)
        if t == 1005: assert not crew.Life(board.read(m)).states          # between two turns
    assert len(when) == most and (not most or least <= when[0] - 1016 <= least + 4)
    for text in s.told: assert "Engine" in text and "Publish" not in text and "no permission" in text and "a stop or a no from the user still stands" in text
    on = lambda a, z: [(clock.__setitem__(0, t), w.look(t)) for t in range(a, z, 50)]
    if most: board.put(m, "lab", [{"op": "drive", "id": "a"}, {"op": "step", "id": "a", "text": "still at it"}], t=80_000); on(80_100, 90_000); assert len(s.told) == most       # a word on the map is no reason to begin again
    if most: board.put(m, "surveyor", [{"op": "place", "id": "b", "title": "Button", "who": "lab"}], t=90_000); on(90_100, 91_000); assert len(s.told) > most        # there is something new for it

def test_a_wait_ends_when_what_it_waited_for_is_there():
    m = road(); s = Pretend(); w = crew.Watchman(s); is_now = lambda: crew.Life(board.read(m)).states["lab"]["is"]; now = board.time.time()
    board.put(m, "x", [{"op": "place", "id": "r", "title": "Release"}]); board.put(m, "lab", [{"op": "wait", "id": "a", "text": "the release", "on": "r"}]); w.look(now); assert is_now() == "waits" and not s.told
    board.put(m, "x", [{"op": "arrive", "id": "r", "text": "out"}]); w.look(now + 1); assert is_now() == "sleeps"; w.look(now + 30); assert not s.told; w.look(now + 50); w.look(now + 200); assert len(s.told) == 1 and "what you waited for is there now" in s.told[0]

def test_only_the_person_wakes_who_is_parked():
    m = road(); s = Pretend(); w = crew.Watchman(s); board.put(m, "you", [{"op": "gear", "name": "lab", "gear": "park"}], person=True)
    with pytest.raises(board.Refused, match="parked"): w.wake(m, "lab", by="goni")
    assert not s.told and "woken" in w.wake(m, "lab", by="you") and len(s.told) == 1


# ── the command line ────────────────────────────────────────────────────────

def test_an_agent_asks_and_goes_on(monkeypatch):
    m = road(); monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "S"); board.put(m, "you", [{"op": "place", "id": "c", "title": "Button", "who": "lab"}])
    out = cli.run(["ask", m, "a", "Red or blue?", "--options", "red", "dark blue", "--best", "dark blue"]); assert "Do not wait" in out and "(dark blue)" in out and out.endswith(": c")
    q = now_(m).places["a"]["question"]; assert q["options"] == ["red", "dark blue"] and q["by"] == "lab"
    assert "waits for the person" in cli.run(["ask", m, "pub", "Where?", "--best", "x", "--options", "x", "y"])
    seen = cli.run([m]); assert "question: Red or blue?  [red | dark blue (best)]" in seen and "one-way (everybody can see it): nobody goes there" in seen and "gear high (3)" in seen
    board.put(m, "you", [{"op": "answer", "id": "a", "text": "red"}, {"op": "yes", "id": "pub"}, {"op": "gear", "name": "lab", "gear": "low"}], person=True)
    out = cli.run(["arrive", m, "a", "runs"]); assert 'ANSWER from the person at "Engine": red' in out and 'YES from the person to "Publish"' in out and "LOW (1)" in out and "ready for you next: pub, c" in out
    assert cli.run(["upgrade", m, "a", "twice", "as fast"]) == "ok" and "upgraded 1x, last: twice as fast" in cli.run([m]); assert cli.run(["answer", m, "pub", "needless"]) == "ok"
    with pytest.raises(board.Refused, match="--options"): cli.run(["ask", m, "a"])

def test_who_heard_it_in_its_own_window(monkeypatch):
    m = road(); cli.run(["say", m, "from nowhere"]); monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "S"); cli.run(["say", m, "in the window"]); monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "other"); cli.run(["say", m, "elsewhere"])
    said = [(e["o"]["text"], e["o"].get("direct"), e["by"]) for e in board.read(m) if e["o"]["op"] == "said"][1:]; assert said == [("from nowhere", None, "someone"), ("in the window", "lab", "lab"), ("elsewhere", None, "someone")]
    out = cli.run(["--as", "lab", "drive", m, "a"]); assert 'someone says the person said: "from nowhere"' in out and "in the window" not in out
    board.put(m, "x", [{"op": "said", "text": "hi", "direct": "a stranger"}]); assert "direct" not in board.read(m)[-1]["o"]


def test_a_map_from_before_still_loads(home):
    rows = [{"op": "said", "text": "Build it.", "who": "you", "phrases": [{"n": 1, "a": 0, "b": 9}]}, {"op": "crew", "name": "lab"}, {"op": "place", "id": "a", "title": "Engine", "said": [1], "who": "lab"}, {"op": "state", "name": "lab", "is": "sleeps", "text": "1 place to go."},
            {"op": "wake", "name": "lab", "text": "Woken"}, {"op": "drive", "id": "a"}, {"op": "calm", "name": "lab", "on": True}, {"op": "arrive", "id": "a", "text": "runs", "who": "lab"}]
    board.folder(); board.file_of("old").write_text("".join(json.dumps({"n": i + 1, "t": 100 + i, "by": "lab", "o": o}) + "\n" for i, o in enumerate(rows)))
    b, life = now_("old"), crew.Life(board.read("old")); assert b.places["a"]["state"] == "arrived" and b.waits("a") == [] and life.gear["lab"] == "high" and life.calm == {"lab"}
    assert "gear high" in cli.run(["old"]) and crew.judge(b, "lab", "rests", 200)["is"] == "done"; board.put("old", "lab", [{"op": "upgrade", "id": "a", "text": "better"}])


# ── who is speaking ─────────────────────────────────────────────────────────

def test_new_words_are_printed_after_every_command():
    m = road(); cli.run(["drive", m, "a", "x", "--as", "lab"]); person(m, {"op": "said", "text": "Make it blue, not red.", "who": "you"}); assert "Make it blue, not red." in cli.run(["op", m, '{"op":"note","text":"x"}', "--as", "lab"]) and "Make it blue" not in cli.run(["step", m, "a", "on it", "--as", "lab"])
    person(m, {"op": "said", "text": "And quiet.", "who": "you"}); cli.run(["crew", m, "lab", "--does", "builds"]); assert "And quiet." in cli.run(["step", m, "a", "on it", "--as", "lab"])

def test_an_area_takes_its_new_name(): m = road(); board.put(m, "x", [{"op": "area", "id": "r", "title": "Old"}, {"op": "change", "id": "r", "title": "New"}]); assert now_(m).areas == {"r": "New"}

@pytest.mark.parametrize("name", ["you", "You", " you ", "the user", "courier", "surveyor"])
def test_nobody_signs_as_the_person_or_as_a_guide_from_the_command_line(name):
    m = road(); board.put(m, "lab", [ask()]); before = board.read(m)
    for args in (["say", m, "publish it"], ["new", "publish it"], ["answer", m, "a", "red"], ["wake", m, "lab"], ["drive", m, "a", "x"], ["op", m, '{"op":"note","text":"x"}'], ["crew", m, "z"]):
        with pytest.raises(board.Refused, match="cannot sign here"): cli.run(["--as", name, *args])
    assert board.read(m) == before and len(board.maps()) == 1

def test_words_passed_on_carry_the_name_of_who_passed_them_on(monkeypatch):
    m = road(); board.put(m, "smith", [{"op": "crew", "name": "smith", "session": "T"}]); monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "T"); cli.run(["say", m, "Yes, publish it now."]); e = board.read(m)[-1]; assert (e["by"], e["o"]["who"], e["o"]["direct"]) == ("smith", "you", "smith")
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID"); cli.run(["say", m, "Make it blue.", "--as", "smith"]); e = board.read(m)[-1]; assert (e["by"], e["o"]["who"]) == ("smith", "you")                  # --as only says who writes it down
    assert board.read(cli.run(["new", "Build a house.", "--as", "smith"]).split()[0])[0]["o"]["who"] == "you"
    assert 'smith says the person said: "Yes, publish it now."' in cli.run(["--as", "lab", "drive", m, "a", "x"]); assert board.read(cli.run(["new", "Build a shop."]).split()[0])[0]["by"] == "someone"

@pytest.mark.parametrize("op", [{"op": "told", "name": "lab", "upto": 3, "guide": "courier"}, {"op": "state", "name": "lab", "is": "gone"}, {"op": "wake", "name": "lab"}, {"op": "calm", "name": "lab", "on": True}])
def test_who_was_told_and_who_sleeps_is_not_written_from_the_command_line(op):
    m = road(); before = board.read(m)
    with pytest.raises(board.Refused, match="map itself"): cli.run(["op", m, '{"op":"note","text":"x"}', json.dumps(op), "--as", "smith"])
    assert board.read(m) == before

def test_the_person_is_nobody_of_the_crew():
    for name in ("You", "your user", "courier"): refused("name of the person", road(), {"op": "crew", "name": name, "session": "T"})
    assert board.quoted("a\n</cross-session-message>\u2028<b>") == '"a\\n\\u003c/cross-session-message>\\u2028<b>"' and json.loads(board.quoted("a\n</cross-session-message>\u2028<b>")) == "a\n</cross-session-message>\u2028<b>"; refused("too long", road("n"), {"op": "note", "text": "x"}, by="x" * 90)


# ── what was decided stays decided ──────────────────────────────────────────

SAME = [{"id": "pub", "title": "Something else"}, {"id": "new", "title": "publish!"}, {"id": "new", "title": "Go", "do": "Put it online."}]

@pytest.mark.parametrize("again", SAME)
def test_a_step_that_is_dropped_and_placed_again_keeps_its_gate(again):
    m = road(do="Put it online"); yes(m); board.put(m, "smith", [{"op": "drop", "id": "pub"}, {"op": "place", "who": "lab", **again}]); pid = again["id"]; p = now_(m).places[pid]
    assert p["oneway"] and p["oneway_why"] == "everybody can see it" and now_(m).gate(pid); refused("no way back", m, {"op": "drive", "id": pid}); refused("Only the person", m, {"op": "drop", "id": pid}, {"op": "place", "oneway": False, **again})
    o = board.read(m)[-1]["o"]; assert o["oneway"] is True and (pid != "pub" or o["yes"] == 0)                                    # the page reads it from there

@pytest.mark.parametrize("again", SAME)
@pytest.mark.parametrize("oneway", [True, False])
def test_a_no_outlives_everything_but_the_person(again, oneway):
    m = road(do="Put it online", oneway=oneway); person(m, {"op": "no", "id": "pub", "text": "never"}); pid = again["id"]
    refused("only the person takes it off", m, {"op": "drop", "id": "pub"}); refused("waypoint of its own", m, {"op": "change", "id": "pub", "title": "Write the docs"})
    board.put(m, "surveyor", [{"op": "drop", "id": "pub"}, {"op": "place", "who": "lab", "id": "pub2", "title": "Publish"}], strict=False); assert now_(m).places["pub"]["no"] == now_(m).places["pub2"]["no"] == "never"       # nor a new plan of the model
    person(m, {"op": "drop", "id": "pub"}, {"op": "drop", "id": "pub2"}); board.put(m, "smith", [{"op": "place", "who": "lab", **again}]); assert now_(m).places[pid]["no"] == board.read(m)[-1]["o"]["no"] == "never"
    for op in ("drive", "step", "arrive"): refused("said no", m, {"op": op, "id": pid, "text": "x"})
    yes(m, pid); board.put(m, "lab", [{"op": "drive", "id": pid}]); assert "no" not in now_(m).places[pid]

def test_a_name_from_before_it_was_marked_is_free():
    m = road(); board.put(m, "x", [{"op": "place", "id": "d", "title": "Draft", "who": "lab"}, {"op": "change", "id": "d", "title": "Send it", "oneway": True}, {"op": "place", "id": "e", "title": "Draft", "who": "lab"}, {"op": "place", "id": "f", "title": "Send it", "who": "lab"}]); assert not now_(m).gate("e") and now_(m).gate("f")

STOP = ["Stop everything now.", "Good. Stop the release", "please, stop", "no, no, stop!", "Wait, don't do anything until I am back.", "wait dont do anything until im back", "Wait!", "Everybody wait.", "Don't do anything yet.", "Leave everything as it is.", "Do nothing for now.",
        "Hold on, I'm not sure yet.", "Wait until I say so.", "Wait for me.", "Please wait for my answer", "Wait with the invoices.", "Can everybody please wait", "I want you to stop.", "Don't touch anything until tomorrow", "When I am away, don't do anything.", "Don't go on.", "That's enough for today.", "Hands off!", "Stop it, that is wrong", "Not now.",
        "Go on with the page. No, wait, stop!", "we should wait", "Hang on a second", "not so fast", "No more changes until I'm back", "אל תגעו בזה", "תחכו רגע עם הדף", "תעצור את הכל עכשיו", "רגע, תחכה עם זה", "תפסיקו הכל", "תפסיקו", "אל תעשו כלום", "אל תעשו שום דבר עד שאני חוזר", "חכו", "כולם, חכו רגע", "די", "די!", "מספיק להיום", "תשאירו הכל כמו שהוא", "אל תמשיכו", "אל תגעו בכלום", "רגע!", "תחכו עד שאחזור", "לעצור הכל"]
WORK = ["Add a stop button", "Stop button in red", "Every stop shows its time", "Wait, and a menu", "רגע, תוסיף כפתור", "non-stop music", "wait for the bank", "Then wait for the bank.", "stop the music when it ends", "Stop the video after ten seconds", "Don't stop.", "Do not wait for me, go on.", "אל תחכו לי", "אל תעצרו", "If the payment fails, don't do anything.",
        "Don't change anything except the colour.", "Leave everything else as it is, and make the button blue.", "Leave the header as it is.", "Wait times are shown in red", "The agents should wait for each other", "Hold the button for two seconds", "די טוב", "תפסיק את המוזיקה כשהיא נגמרת", "חכו לבנק", "Stop asking me, just do it.", "Go on.", "Continue with everything",
        "Stop everything now. OK, go on.", "Stop the release. Go on with the rest.", "תמשיכו", "Enough space between the lines", "Don't start the video by itself", "", "?"]
@pytest.mark.parametrize("text, is_", [(t, True) for t in STOP] + [(t, False) for t in WORK])
def test_what_is_an_order_to_stop(text, is_): assert crew.stops(text) == is_

def test_a_renamed_gate_does_not_leave_its_old_name_free():
    m = road(); board.put(m, "smith", [{"op": "change", "id": "pub", "title": "Docs"}, {"op": "place", "id": "x", "title": "Publish", "who": "lab"}]); assert now_(m).gate("x")

@pytest.mark.parametrize("no", [True, False])
def test_a_plain_place_does_not_turn_into_a_refused_one(no):
    m = road(do="Put it online"); person(m, *[{"op": "no", "id": "pub", "text": "never"}][:no]); board.put(m, "smith", [{"op": "place", "id": "x", "title": "Docs", "who": "lab"}, {"op": "change", "id": "x", "do": "put it online"}]); assert now_(m).gate("x") and now_(m).refused("x") == no; board.put(m, "smith", [{"op": "change", "id": "a", "do": "Run it"}]); assert not now_(m).gate("a")

def test_a_no_to_any_step_closes_it_and_the_rest_goes_on_without_it():
    m = road(); board.put(m, "surveyor", [{"op": "place", "id": "end", "title": "Wrap up", "who": "lab", "after": ["a", "pub"]}]); person(m, {"op": "no", "id": "a", "text": "leave it"}, {"op": "no", "id": "pub"})
    b = now_(m); assert [p["id"] for p in b.ready()] == ["end"] and b.waits("end") == [] and [p["id"] for p, *_ in crew.way(b, "lab", 2000)["go"]] == ["end"]; refused("said no", m, {"op": "drive", "id": "a"}); refused("will not be there", m, {"op": "wait", "id": "end", "text": "it", "on": ["pub"]})
    assert 'goes on without "Engine", "Publish"' in crew.message(m, b, [b.places["end"]]) and "refused" in cli.run([m]) and "the person said no: leave it" in cli.run([m])
    board.put(m, "lab", [{"op": "drive", "id": "end"}, {"op": "arrive", "id": "end", "text": "done"}]); got = is_(m); assert got["is"] == "done" and '"Engine", "Publish"' in got["text"]

def test_a_gear_and_a_rest_outlive_a_new_name():
    m = road(); person(m, {"op": "gear", "name": "lab", "gear": "park"}, {"op": "calm", "name": "lab", "on": True}); board.put(m, "lab", [{"op": "crew", "name": "lab-2", "session": "S"}, {"op": "crew", "name": "other", "session": "T"}]); life = crew.Life(board.read(m))
    assert life.gear["lab-2"] == "park" and "lab-2" in life.calm and life.gear["other"] == "high" and "other" not in life.calm

LEAVE = ["Leave it, do not touch it", "No.", "no", "No, thanks", "Don't delete it", "Do not delete the old one", "Keep it", "Keep them as they are.", "Neither of them", "Forget it", "Drop it", "Hands off", "Let it be", "Skip it.", "Leave it. The bank still needs it.", "Not now", "Wait until I am back", "Leave it, I do it myself",
         "לא", "לא, עזוב", "אל תמחק", "עזבו את זה", "תניחו לזה", "תשאיר את זה", "לא למחוק"]
FORTH = ["No password, a link by mail", "A password", "Keep the blue one", "Without a login", "Hebrew, not English", "No, the green one", "Nothing but the logo", "Yes, but keep the header", "The one without a frame", "Don't delete it, archive it", "Blue. No red anywhere.", "It must not wait for the bank", "Later in the evening is fine", "בלי סיסמה, קישור במייל", "לא הכחול, הירוק", "כן", "No. Take the green one.", "אלבום", "Noon", "Never mind the colour, make it work, please"]
@pytest.mark.parametrize("text, leave", [(t, True) for t in LEAVE] + [(t, False) for t in FORTH])
def test_which_answer_says_leave_it(text, leave):
    m = road(); board.put(m, "lab", [{"op": "drop", "id": "pub"}, ask()]); person(m, {"op": "answer", "id": "a", "text": text}); assert is_(m)["is"] == ("waits" if leave else "sleeps") and bool(crew.leaves(text)) == leave
    if not leave: board.put(m, "lab", [ask("a", text="Another one?")]); assert [p["id"] for p in crew.jams(now_(m), "lab")] == ["a"]

def test_a_no_that_may_be_a_choice_holds_only_until_the_agent_drives_on():
    for text, stays in (("Don't use a password.", False), ("No.", False), ("Leave it, do not touch it", True)):
        m = road(text[:3].strip("'.")); board.put(m, "lab", [{"op": "drop", "id": "pub"}, ask()], t=1000); person(m, {"op": "answer", "id": "a", "text": text}, t=1001); assert is_(m)["is"] == "waits"
        board.put(m, "lab", [{"op": "drive", "id": "a"}, {"op": "step", "id": "a", "text": "half of it"}], t=1002); assert is_(m)["is"] == ("waits" if stays else "sleeps")

def test_an_id_that_is_not_there_is_refused_with_those_that_are():
    m = road(); assert "There are: a, pub" in refused('no place "p22"', m, {"op": "wait", "id": "a", "text": "the tests", "on": ["p22"]}); refused('no place "p-one"', m, {"op": "change", "id": "a", "after": ["p-one"]}); refused("no place", m, {"op": "place", "id": "z", "title": "Z", "after": ["pub", "nowhere"]}); refused("no place", m, {"op": "way", "id": "w", "for": "nowhere", "title": "W"}); refused("wait for itself", m, {"op": "wait", "id": "a", "text": "x", "on": ["a"]})
    with pytest.raises(board.Refused, match='no place "p22"'): cli.run(["wait", m, "a", "the tests", "--on", "p22", "--as", "lab"])
    board.put(m, "lab", [{"op": "place", "id": "y", "title": "Y", "after": ["z"]}, {"op": "place", "id": "z", "title": "Z"}]); assert now_(m).waits("y") == ["z"]                     # one that comes in the same breath is there
    board.put(m, "lab", [{"op": "drop", "id": "z"}]); board.put(m, "lab", [{"op": "change", "id": "y", "after": ["z", "a"]}]); assert now_(m).waits("y") == ["a"]                         # one that was taken off the map is known
    told = board.put(m, "surveyor", [{"op": "place", "id": "q", "title": "Q", "after": ["later"]}], strict=False)[1]; assert 'no place "later"' in told[0]; board.put(m, "surveyor", [{"op": "place", "id": "later", "title": "Later"}], strict=False); assert now_(m).waits("q") == ["later"]      # a plan is written line by line
    board.put(m, "surveyor", [{"op": "change", "id": "a", "after": ["old-slip"]}], strict=False); from agentwaze import tools; tools.change(m, "engine", "wait_for", "Later"); assert now_(m).places["a"]["after"] == ["old-slip", "later"]        # what stands there already hinders nobody

def test_a_letter_that_wakes_hides_no_place_and_no_answer():
    m = road(); board.put(m, "x", [{"op": "place", "id": f"q{i}", "title": f"Q{i}", "who": "lab"} for i in range(1, 9)]); board.put(m, "lab", [ask("q8")]); person(m, {"op": "answer", "id": "q8", "text": "Purple please"}); b = now_(m); text = crew.message(m, b, [p for p, *_ in crew.way(b, "lab", 2000)["go"]])
    assert text.index("Purple please") < text.index('"Engine"') and "- and 3 more: waze m" in text and "more: waze" not in crew.message(m, b, [b.places["a"]])

def test_an_answer_that_says_leave_it_is_not_driven_over():
    m = road(); board.put(m, "lab", [{"op": "drop", "id": "pub"}, {**ask(), "text": "Shall I delete it?", "options": ["Delete it", "Leave it, do not touch it"]}]); person(m, {"op": "answer", "id": "a", "text": "Leave it, do not touch it", "asked": "Shall I delete it?"}); got = is_(m); assert got["is"] == "waits" and "Leave it" in got["text"]
    board.put(m, "lab", [{**ask(), "text": "Really not?", "best": "red"}]); assert is_(m)["is"] == "waits" and not crew.jams(now_(m), "lab")                                          # asking again does not make it open
    s = Pretend(); w = crew.Watchman(s); board.put(m, "lab", [{"op": "answer", "id": "a", "text": "needless"}])
    with pytest.raises(board.Refused, match="nothing lab could drive to"): w.wake(m, "lab", by="goni")
    w.wake(m, "lab", by="you"); assert "Your user woke you" in s.told[0] and '"Leave it, do not touch it". That goes first' in s.told[0]
    person(m, {"op": "said", "text": "x"}); board.put(m, "lab", [ask()]); person(m, {"op": "answer", "id": "a", "text": "blue", "asked": "Red or blue?"}); assert is_(m)["is"] == "sleeps" and '"blue". That goes first' in crew.message(m, now_(m), [now_(m).places["a"]])


# ── a yes to exactly what was read, an answer to exactly that question ──────

@pytest.mark.parametrize("field", ["title", "do", "done", "oneway_why", "who"])
def test_a_yes_to_what_has_changed_since_is_refused(field):
    m = road(do="Put it online", done="it is there"); seen = now_(m).read_of("pub"); say = {"op": "yes", "id": "pub"}; board.put(m, "smith", [{"op": "change", "id": "pub", field: "Delete every backup"}])
    refused("changed since", m, {**say, "read": seen}, person=True, by="you"); refused("changed since", m, say, person=True, by="you"); refused("changed since", m, {**say, "read": "x"}, person=True, by="you"); yes(m); assert now_(m).places["pub"]["yes"] and "read" not in board.read(m)[-1]["o"]
    board.put(m, "smith", [{"op": "change", "id": "pub", field: "Something else again"}]); assert now_(m).gate("pub") and board.read(m)[-1]["o"]["yes"] == 0

def test_a_yes_without_what_was_read_counts_only_where_nothing_ever_changed():
    m = road(); person(m, {"op": "yes", "id": "pub"}); assert not now_(m).gate("pub"); board.put(m, "x", [{"op": "drop", "id": "pub"}, {"op": "place", "id": "pub", "title": "Publish", "who": "lab"}]); refused("changed since", m, {"op": "yes", "id": "pub"}, person=True)

def test_a_yes_is_for_the_one_who_had_the_step():
    m = road(); yes(m); refused("given for lab", m, {"op": "drive", "id": "pub"}, by="smith"); refused("given for lab", m, {"op": "drive", "id": "pub", "who": "lab"}, by="smith"); board.put(m, "smith", [{"op": "block", "id": "pub", "text": "hm"}]); refused("no way back", m, {"op": "drive", "id": "pub"}, by="smith"); refused("no way back", m, {"op": "drive", "id": "pub"})

def test_an_area_and_a_place_never_share_an_id():
    m = road(); refused("id of a place", m, {"op": "area", "id": "pub", "title": "Other"}); board.put(m, "x", [{"op": "area", "id": "r", "title": "Rest"}]); refused("id of an area", m, {"op": "place", "id": "r", "title": "Other"}); board.put(m, "x", [{"op": "change", "id": "r", "title": "The rest"}])

def test_one_question_at_a_time_and_the_answer_goes_to_that_one():
    m = road(); board.put(m, "lab", [ask()]); refused("Red or blue", m, {**ask(), "text": "What about the old records?", "options": ["Keep", "Remove"]})
    refused("another question", m, {"op": "answer", "id": "a", "text": "red", "asked": "Which size?"}, person=True); board.put(m, "lab", [{"op": "answer", "id": "a", "text": "red it is"}, {**ask(), "text": "Old records?", "options": ["Keep", "Remove"]}])
    refused("Old records", m, {"op": "answer", "id": "a", "text": "red", "asked": "Red or blue?"}, person=True); refused("Old records", m, {"op": "answer", "id": "a", "text": "red"}, person=True); person(m, {"op": "answer", "id": "a", "text": "Keep", "asked": "Old records?"}); assert now_(m).places["a"]["answered"]["question"] == "Old records?"


# ── every byte ──────────────────────────────────────────────────────────────

@pytest.mark.parametrize("text", ["Stop the release.\u2028Use the blue one.", "One.\u0085Two.\u2029Three.", "  indented\r\nas it was\x0b\x1e ", "x" * 5000 + " and NEVER send it", "עצור.\u2028המשך"])
def test_every_word_that_is_taken_is_there(text):
    m = board.new(text, "you"); person(m, {"op": "said", "text": text, "who": "you"}); assert [e["o"]["text"] for e in board.read(m)] == [text, text] and board.maps()[0]["id"] == m and len(board.file_of(m).read_text().splitlines()) == 2

def test_half_a_letter_does_not_spoil_the_rest(): m = board.new("Half \ud83d a face", "you"); assert board.read(m)[0]["o"]["text"] == "Half \ufffd a face"; board.file_of(m).read_text(encoding="utf-8")

@pytest.mark.parametrize("cut", [b'{"n": 9, "t": 1, "by": "a", "o": {"op": "st', '{"n": 9, "o": {"text": "ש'.encode()[:-1], b'{"n": 9, "t": 1, "by": "a", "o": {"op": "note", "text": "whole"}}'])
def test_an_unfinished_line_swallows_nothing_and_hides_nothing(cut):
    road("other"); m = road(); top = now_(m).top; board.file_of(m).open("ab").write(cut); assert len(board.maps()) == 2; person(m, {"op": "said", "text": "Never send invoices."}); assert board.read(m)[-1]["o"]["text"] == "Never send invoices." and now_(m).top == top + 1

def test_a_full_disk_leaves_the_map_as_it_was():
    import resource; m = road(); f = board.file_of(m); was = f.read_bytes(); soft, hard = resource.getrlimit(resource.RLIMIT_FSIZE)
    try:
        resource.setrlimit(resource.RLIMIT_FSIZE, (len(was) + 60, hard))
        with pytest.raises(board.Refused, match="Nothing was written"): person(m, {"op": "said", "text": "First try, and the disk is full."})
    finally: resource.setrlimit(resource.RLIMIT_FSIZE, (soft, hard))
    assert f.read_bytes() == was

LONG = "Please look again. " * 150 + "And NEVER send the invoices."
def test_long_words_are_whole_or_refused(monkeypatch):
    m = road(); person(m, {"op": "no", "id": "pub", "text": LONG}); assert now_(m).places["pub"]["no"] == LONG; board.put(m, "lab", [ask()]); person(m, {"op": "answer", "id": "a", "text": LONG}); assert now_(m).places["a"]["answered"]["text"] == LONG
    cli.run(["say", m, LONG]); assert board.read(m)[-1]["o"]["text"] == LONG; assert board.read(cli.run(["new", LONG]).split()[0])[0]["o"]["text"] == LONG
    for op in ({"op": "step", "id": "a", "text": LONG}, {"op": "place", "id": "z", "title": LONG}, {**ask("a"), "options": [LONG, "b"]}): refused("too long", m, op)
    for op in ({"op": "said", "text": "a " * 150_000}, {"op": "no", "id": "a", "text": "a " * 150_000}): refused("300,000 characters.*in parts|299,999 characters.*in parts", m, op, person=True)
    told = board.put(m, "surveyor", [{"op": "place", "id": "z", "title": LONG}], strict=False)[1]; assert now_(m).places["z"]["title"].endswith("…") and "shortened" in told[0]       # a model cannot be asked again, but it is said


def test_where_his_words_are_shortened_for_a_look_it_says_so(monkeypatch):
    from agentwaze import harness, tools
    m = road(); board.put(m, "lab", [{"op": "drop", "id": "pub"}, ask()]); person(m, {"op": "answer", "id": "a", "text": "Leave it. " + LONG}); text = is_(m)["text"]; assert "…" in text and len(text) < 300
    n = now_(m).top; person(m, {"op": "said", "text": LONG, "who": "you"}); board.put(m, "x", [{"op": "change", "id": "a", "said": [f"{n + 1}-{now_(m).top}"]}]); seen = tools.look(m, "place", "engine"); row = next(r for r in seen.split("\n") if r.startswith("Because of the words")); assert "NEVER send" not in row and row.endswith("(there is more)") and "Leave it. " + LONG in seen
    for i in range(6): person(m, {"op": "said", "text": f"Word {i}."})
    person(m, {"op": "said", "text": LONG}); assert "3 earlier messages" in tools.look(m, "words") and "(there is more)" in tools.look(m, "words")
    monkeypatch.setattr(planner, "stream", lambda talk: iter([{"id": "ship", "name": "Shipping", "meaning": "It sends work out", "icon": "M4 12h16M14 6l6 6-6 6", "when": {"says": ["push"]}}])); assert planner.block(LONG, [], [])["asked"] == LONG; harness.keep(planner.block(LONG, [], [])); assert harness.blocks()[-1]["asked"] == LONG


# ── numbers of phrases ──────────────────────────────────────────────────────

@pytest.mark.parametrize("wrong", [[254], 254, "254", ["1", "2-9"], [0], [-1], ["three"], [{"n": 1}], [1.5]])
@pytest.mark.parametrize("op", [{"op": "place", "id": "x", "title": "X"}, {"op": "change", "id": "a"}, {"op": "aside"}])
def test_a_place_points_only_at_what_was_said(op, wrong):
    m = road(); top = now_(m).top; key = "at" if op["op"] == "aside" else "said"; assert f"1 to {top}" in refused("no phrase", m, {**op, key: wrong})
    if key == "said": refused("no phrase", m, {**op, "meant": wrong})
    board.put(m, "lab", [{**op, key: [f"1-{top}"]}])

def test_from_a_plan_only_the_wrong_numbers_are_dropped_and_it_is_said():
    m = road(); top = now_(m).top; told = board.put(m, "surveyor", [{"op": "place", "id": "x", "title": "X", "said": [1, 254, "2-300"], "meant": [999]}, {"op": "change", "id": "a", "said": [254], "title": "Motor"}, {"op": "aside", "at": [255]}, {"op": "aside", "at": [1, 256]}], strict=False)[1]
    p = now_(m).places; assert p["x"]["said"] == list(range(1, top + 1)) and p["x"]["meant"] == [] and p["a"]["title"] == "Motor" and p["a"]["said"] == [1] and now_(m).asides == {1}                      # nothing right is left, so the old ones stay
    assert all(any(str(n) in t for t in told) for n in (254, 999, 255, 256)) and all(f"1 to {top}" in t for t in told if "phrase" in t); person(m, {"op": "said", "text": "One more."}); assert now_(m).missing() == [top + 1]

def test_wrong_numbers_of_an_older_map_do_not_take_later_words():
    m = road(); top = now_(m).top
    with board.file_of(m).open("a") as f: f.write(json.dumps({"n": 90, "t": 1, "by": "planner", "o": {"op": "change", "id": "a", "said": [1, top + 1]}}) + "\n" + json.dumps({"n": 91, "t": 1, "by": "planner", "o": {"op": "aside", "at": [top + 2]}}) + "\n")
    person(m, {"op": "said", "text": "And never send the invoices. Do it well, please."}); b = now_(m); assert b.places["a"]["said"] == [1] and {top + 1, top + 2} <= set(b.missing())


# ── one odd thing stops nothing else ────────────────────────────────────────

def test_an_odd_field_is_tidied_or_refused():
    m = road(); board.put(m, "surveyor", [{"op": "place", "id": "x", "title": 7, "who": ["lab", "smith"]}, {"op": "place", "id": "y", "title": "Y", "who": ["lab"]}]); p = now_(m).places; assert p["x"]["who"] == "" and p["x"]["title"] == "7" and p["y"]["who"] == "lab"
    for k, v in (("title", {"a": 1}), ("who", {"a": 1}), ("do", ["x"]), ("in", ["x"]), ("size", [])): refused("", m, {"op": "change", "id": "a", k: v})
    refused("", m, "x"); refused("", m, None)
    with pytest.raises(board.Refused, match="list"): board.put(m, "lab", "x")

def test_lines_that_make_no_sense_hide_no_other(home):
    m = road(); n = len(board.read(m)); rows = ['7', '[]', '{"t": 1}', '{"n": 90, "t": 3, "o": null}', '{"n": 91, "t": 3, "by": "x", "o": {"op": "drive", "id": "nowhere"}}', '{"n": 92, "t": 3, "by": "x", "o": {"op": "said"}}', '{"n": 93, "t": 3, "by": "x", "o": {"op": "gear", "name": "lab", "gear": "warp"}}', '{"n": 94, "t": 3, "by": "x", "o": {"op": "change", "id": "a", "who": ["x"]}}', "[" * 9000]
    with board.file_of(m).open("a") as f: f.write("\n".join(rows) + "\n")
    (home / "maps" / "m copy.jsonl").write_text("x"); assert len(board.read(m)) == n + 2 and now_(m).places["a"]["who"] == "" and crew.Life(board.read(m)).gear["lab"] == "high" and [x["id"] for x in board.maps()] == [m]; board.put(m, "lab", [{"op": "drive", "id": "a"}])


# ── not again for the same reason, and no wait without an end ───────────────

def test_a_session_that_closes_the_line_slowly_has_its_letter(tmp_path):
    import os, socket, tempfile, threading, time; d = tempfile.mkdtemp(dir="/tmp"); got = []; s = socket.socket(socket.AF_UNIX); s.bind(d + "/s"); s.listen(); hold = threading.Event()
    def ear():
        c, _ = s.accept(); data = b""
        while x := c.recv(65536): data += x
        got.append(json.loads(data)["message"]["content"]); hold.wait(9); c.close()
    threading.Thread(target=ear, daemon=True).start(); (tmp_path / "sessions").mkdir(); (tmp_path / "sessions/1.json").write_text(json.dumps({"pid": os.getpid(), "sessionId": "S", "messagingSocketPath": d + "/s"})); t = time.time()
    crew.Sessions(tmp_path).tell("S", "Use blue. " * 4000); assert time.time() - t < 3 and len(got) == 1 and "Use blue." in got[0]; hold.set(); s.close(); os.unlink(d + "/s"); os.rmdir(d)
    with pytest.raises(board.Refused, match="did not take"): crew.Sessions(tmp_path).tell("S", "x")                     # this one surely did not get there

def test_a_wait_that_can_never_end_is_said_and_ended():
    m = road(); board.put(m, "x", [{"op": "place", "id": "r", "title": "Release", "who": "smith"}, {"op": "place", "id": "t", "title": "Test", "who": "lab", "after": ["a"]}]); assert not board.put(m, "lab", [{"op": "wait", "id": "a", "text": "it", "on": ["r"]}])[1] and is_(m)["is"] == "waits"
    assert "never ends" in board.put(m, "smith", [{"op": "wait", "id": "r", "text": "it", "on": ["a"]}])[1][0]; assert is_(m)["is"] == "sleeps" and "waits for you itself" in crew.message(m, now_(m), [now_(m).places["a"]])
    assert "never ends" in board.put(m, "lab", [{"op": "wait", "id": "a", "text": "the test", "on": ["t"]}])[1][0] and is_(m)["is"] == "sleeps"
    n = road("n"); board.put(n, "lab", [{"op": "wait", "id": "a", "text": "it is out", "on": ["pub"]}]); person(n, {"op": "no", "id": "pub"}); assert is_(n)["is"] == "sleeps"


def test_a_wait_that_was_explained_is_reminded_of_once(monkeypatch):
    """On 26 December one agent got the same letter four times in a night, about waypointz it had said belong to the person. Each cost a whole turn."""
    m = road(); s, clock = Pretend(), [0]; w = crew.Watchman(s); monkeypatch.setattr(board.time, "time", lambda: clock[0]); on = lambda a, z: [(clock.__setitem__(0, t), w.look(t)) for t in range(a, z, 20)]
    board.put(m, "lab", [{"op": "wait", "id": p, "text": "the user starts this one"} for p in ("a",)], t=1001); on(1020, 90_000); assert len(s.told) == 1 and "it has been long" in s.told[0]
    board.put(m, "lab", [{"op": "wait", "id": "a", "text": "still theirs"}], t=90_000); on(90_020, 180_000); assert len(s.told) == 2                # said anew: once more
