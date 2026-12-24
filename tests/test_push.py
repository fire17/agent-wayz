"""What lies around, who leans on its helpers, when that is said, and how fast it goes. With a clock the test turns; no session, no model, no real map."""
import functools, json, re, time
from pathlib import Path
import pytest
from agentwaze import board, crew, guides, harness, push, watch

T = 1_800_000_000.0
PAGE = Path(__file__).parents[1] / "agentwaze" / "page"


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(board, "HOME", tmp_path / "home"); return tmp_path


class Road:
    """A map with one agent, `lab`; everything on it happens at a time one gives, in seconds after T."""
    def __init__(self, *places, gear="high"):
        self.put(0, "you", {"op": "map", "title": "The Job"}, {"op": "crew", "name": "lab", "session": "L"}, {"op": "crew", "name": "smith", "session": "S"})
        if gear != "high": self.put(0, "you", {"op": "gear", "name": "lab", "gear": gear}, person=True)
        for p in places: self.place(0, p)
    def put(self, t, by, *ops, **k): board.put("m", by, list(ops), t=T + t, **k)
    def place(self, t, pid, **k): self.put(t, "surveyor", {"op": "place", "id": pid, "title": f"Waypoint {pid}", "who": "lab", "size": 3, **k})
    def lab(self, t, op, pid, text="on it", **k): self.put(t, "lab", {"op": op, "id": pid, "text": text, **k})
    def say(self, t, text): self.put(t, "you", {"op": "said", "text": text, "who": "you"}); return [p["n"] for e in board.read("m") if e["o"]["op"] == "said" for p in e["o"]["phrases"]][-1]
    @property
    def b(self): return board.Board(board.read("m"))
    @property
    def was(self): return push.Past(board.read("m"))
    def lies(self, t, *parts): return {r["id"]: r["why"] for r in push.neglected(self.b, self.was, {"lab": list(parts)}, T + t)}
    def free(self, t, *parts): return {p["id"] for p in push.free(self.b, self.was, "lab", list(parts), T + t)}
    def lean(self, t, *parts, since=0, state="rests"): return push.leaning(self.b, self.was, "lab", state, T + since, list(parts), T + t)


def part(s, e=None, b="workflow", text="A plan of its own", **k): return {"id": f"{b}{s}", "b": b, "text": text, "s": T + s, "e": None if e is None else T + e, "lasts": True, **k}


# ── what lies around ────────────────────────────────────────────────────────

def test_an_open_stop_nobody_left_for_counts_from_when_it_was_free():
    r = Road("a", "b"); r.place(0, "c", after=["a"]); assert r.lies(299) == {} and r.lies(301) == {"a": "unleft", "b": "unleft"}
    r.lab(400, "drive", "a"); r.lab(500, "arrive", "a"); assert "a" not in r.lies(700) and "c" not in r.lies(700) and r.lies(801)["c"] == "unleft"
    assert next(x for x in push.neglected(r.b, r.was, {}, T + 900) if x["id"] == "c")["since"] == T + 500
    r.lab(900, "drive", "c"); assert "c" not in r.lies(901)                      # gone at once when somebody leaves

@pytest.mark.parametrize("gear, limit", [("full", 120), ("high", 300), ("normal", 900), ("low", 3600)])
def test_the_gear_says_how_long_is_too_long(gear, limit): r = Road("a", gear=gear); assert not r.lies(limit - 1) and r.lies(limit + 1) == {"a": "unleft"}

def test_what_is_the_persons_is_never_neglected():
    r = Road("a", "shut"); r.place(0, "gate", oneway=True); r.place(0, "yours", who="you"); r.place(0, "refused", oneway=True); r.put(5, "you", {"op": "no", "id": "refused", "text": "never"}, person=True); r.lab(5, "block", "shut", "the user said no")
    r.place(0, "asks", oneway=True); r.put(6, "you", {"op": "yes", "id": "asks"}, person=True); r.put(7, "lab", {"op": "ask", "id": "asks", "text": "Which?", "options": ["x", "y"]})
    assert set(r.lies(1e6)) == {"a"} and r.free(1e6) == {"a"}; text = push.message("m", r.b, r.was, "lab", [part(1)], T + 1e6)
    assert not re.search(r"\((gate|yours|refused|shut|asks)\)", text)

@pytest.mark.parametrize("how", ["park", "calm"])
def test_who_may_rest_is_left_alone(how):
    r = Road("a", gear="park" if how == "park" else "high")
    if how == "calm": r.put(1, "you", {"op": "calm", "name": "lab", "on": True})
    assert not r.lies(1e6) and r.lean(1e6, part(1)) is None and not push.due(r.was, r.was.gear["lab"], T, T + 1e6, "lab", {"a"})

def test_begun_and_left_lying():
    r = Road("a", "b"); r.put(1, "watchman", {"op": "state", "name": "lab", "is": "works"}); r.lab(2, "drive", "a", "Writing it"); r.lab(3, "drive", "b", "Writing it")
    assert r.lies(5000) == {"a": "still"}                                        # b is what it works on right now
    r.put(5000, "watchman", {"op": "state", "name": "lab", "is": "needs"}); assert r.lies(5001) == {"a": "still"}                       # there it waits for the person
    r.put(5001, "watchman", {"op": "state", "name": "lab", "is": "leans"}); assert r.lies(5002) == {"a": "still", "b": "still"}

def test_a_helper_that_is_really_on_it_and_one_that_is_finished():
    r = Road("a", "b", "c"); r.lab(60, "wait", "a", "The ultracode is building it"); r.lab(61, "wait", "b", "A subagent draws it"); r.lab(62, "drive", "c", "Writing it by hand"); run, sub = part(20), part(30, 700, "helper", "Draw the pictures")
    assert r.lies(9000, run, sub) == {"b": "unchecked", "c": "still"} and r.lies(690, run, sub) == {}
    row = push.neglected(r.b, r.was, {"lab": [run, sub]}, T + 9000)[0]; assert row["id"] == "b" and row["since"] == T + 700
    r.lab(9001, "step", "b", "Looked at it: good"); assert "b" not in r.lies(9002, run, sub)

def test_the_second_workflow_is_not_the_first():
    r = Road("a", "b"); r.lab(60, "wait", "a", "The ultracode is building it"); r.lab(1000, "wait", "b", "The second ultracode is building it"); one, two = part(20, 2000), part(980)
    assert r.lies(5000, one, two) == {"a": "unchecked"}
    r.place(0, "p", title="Colours of the providers"); r.lab(1500, "wait", "p", "Drawn by somebody else"); assert r.lies(5000, one, two, part(1400, None, "helper", "Find the colours of all providers")).get("p") is None

def test_waits_for_nothing_on_the_map_and_waits_for_ever():
    r = Road("a", "b", "c", "d"); r.lab(1, "wait", "a", "the parcel"); r.lab(1, "wait", "b", "c first", on=["c"]); r.lab(1, "wait", "c", "b first", on=["b"]); r.place(0, "e", after=["d"]); r.lab(1, "wait", "d", "e", on=["e"]); assert not r.lies(50)
    got = r.lies(1000); assert got == {"a": "outside", "b": "endless", "c": "endless", "d": "endless"} and "the parcel" in {x["id"]: x["text"] for x in push.neglected(r.b, r.was, {}, T + 1000)}["a"]
    assert not {"a"} & r.free(60, part(1)) and "a" in r.free(1000, part(1))                  # who said what it waits for is left alone at first
    r.lab(1001, "drive", "c"); r.lab(1002, "arrive", "c", "there"); assert r.lies(1400)["b"] == "unleft"      # what it waited for is there

def test_words_nobody_took_up():
    r = Road("a"); r.lab(1, "drive", "a"); r.lab(9, "arrive", "a"); n = r.say(100, "Make it blue"); m = r.say(101, "Nice work"); r.place(105, "blue", said=[n]); r.put(106, "surveyor", {"op": "aside", "at": [m]}); r.say(200, "And something else")
    rows = push.neglected(r.b, r.was, {}, T + 600); assert [(x["why"], x["ids"]) for x in rows] == [("words", ["blue"]), ("words", [])] and "Make it blue" in rows[0]["text"] and "no waypoint was made" in rows[1]["text"]      # and its stop is not told twice
    r.lab(601, "drive", "blue"); assert [x["ids"] for x in push.neglected(r.b, r.was, {}, T + 602)] == [[]]

def test_an_answer_and_a_yes_nobody_acted_on():
    r = Road("a", "b"); r.place(0, "p", oneway=True)
    for pid in "ab": r.lab(1, "drive", pid); r.put(2, "lab", {"op": "ask", "id": pid, "text": "Which?", "options": ["x", "y"], "best": "x"})
    r.put(100, "you", {"op": "answer", "id": "a", "text": "y"}, {"op": "answer", "id": "b", "text": "x"}, {"op": "yes", "id": "p"}, person=True); assert not r.lies(240) and r.lies(260) == {"a": "answered", "p": "answered"}         # b goes on the way it was on
    r.lab(261, "step", "a", "Switched to y"); r.lab(262, "drive", "p"); assert not {"a", "p"} & set(r.lies(500))

def test_the_worst_comes_first_and_every_stop_once():
    r = Road("a", "b", "c"); [r.place(0, f"after{i}", after=["b"]) for i in range(5)]; rows = push.neglected(r.b, r.was, {}, T + 1000); assert [x["id"] for x in rows] == ["b", "a", "c"] and rows[0]["bad"] > rows[1]["bad"]
    n = r.say(1000, "All of it"); r.place(1001, "x", said=[n]); r.put(1002, "surveyor", {"op": "change", "id": "a", "said": [n]}); ids = [i for x in push.neglected(r.b, r.was, {}, T + 3000) for i in x["ids"]]; assert set(ids) == {"a", "b", "c", "x"}

def test_what_an_agent_left_that_is_gone_is_for_everybody():
    r = Road(); r.place(0, "s", who="smith"); assert not r.free(10, part(1)); r.put(1, "watchman", {"op": "state", "name": "smith", "is": "gone"}); assert r.free(10, part(1)) == {"s"} and "gone" in push.neglected(r.b, r.was, {}, T + 900)[0]["text"]


# ── who leans on its helpers ────────────────────────────────────────────────

def line(what, t=1, **k): return json.dumps({"type": what, "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(T + t)), **k}).encode()
says_ = lambda stop, t=1, **k: line("assistant", t, message={"stop_reason": stop, "content": []}, **k)
hears = lambda text, t=1, **k: line("user", t, message={"content": text}, **k)

def test_when_its_own_turn_is_over():
    over = lambda *rows: functools.reduce(lambda o, row: push.turned(row, o), rows, None)
    assert over(hears("go"), says_("tool_use", 2), says_("end_turn", 5)) == T + 5 and over(says_("end_turn"), hears("more")) == 0 and over(says_("end_turn"), says_("tool_use", 9)) == 0 and over(b"{", b'"user"') is None
    assert over(says_("end_turn", 5), line("queue-operation", 9), hears("x", 9, isSidechain=True), hears("sum", 9, isCompactSummary=True), hears("<local-command-stdout>x", 9)) == T + 5
    assert over(hears("go"), hears([{"type": "text", "text": "[Request interrupted by user]"}], 7)) == T + 7 and over(says_("end_turn"), hears('<task-notification>back</task-notification>')) == 0 and over(says_("stop_sequence", 3, isApiErrorMessage=True)) == T + 3
    assert push.really("works", 1, 0) == ("works", 1) and push.really("works", 1, 5) == ("rests", 5) and push.really("needs", 1, 5) == ("needs", 1) and push.really("gone", 0, 5) == ("gone", 0)

def test_the_record_is_followed_and_notices_hide_nothing(tmp_path, monkeypatch):
    f = tmp_path / "x.jsonl"; f.write_bytes(says_("end_turn", 5) + b"\n" + (line("queue-operation", 6, content="n" * 400) + b"\n") * 40); monkeypatch.setattr(push.Turn, "FIRST", 2000); turn = push.Turn(f); assert turn.look() == T + 5 == turn.look()
    with open(f, "ab") as fh: fh.write(hears("go on", 9) + b"\n" + says_("end_turn", 12)[:30])
    assert turn.look() == 0
    with open(f, "ab") as fh: fh.write(says_("end_turn", 12)[30:] + b"\n")
    assert turn.look() == T + 12 and push.Turn(tmp_path / "none.jsonl").look() == 0

def test_it_leans_only_with_helpers_at_rest_and_with_road_left():
    r = Road("a", "b"); run = part(-50); r.lab(1, "wait", "a", "The ultracode is building it"); got = r.lean(20, run); assert got["is"] == "leans" and "1 waypoint could" in got["text"] and got["on"] == [] and r.free(20, run) == {"b"}
    assert r.lean(14, run) is None and r.lean(20) is None and r.lean(20, part(-50, 10)) is None and not any(r.lean(20, run, state=s) for s in ("works", "needs", "gone"))
    r.lab(30, "arrive", "b", "there"); assert r.lean(60, run)["is"] == "waits"; r.lab(70, "arrive", "a", "there"); assert r.lean(90, run) is None             # then crew.judge knows: done
    assert push.running([part(1, rests=True), {**part(1), "lasts": False}, part(99)], T + 5) == []

def test_a_stop_whose_file_a_helper_writes_can_wait():
    r = Road(); r.place(0, "css", do="Make page.css calmer"); r.place(0, "doc", do="Write about it"); run = part(1, files=["page.css", "app.js"]); assert r.free(20, run) == {"doc"}
    text = push.message("m", r.b, r.was, "lab", [run], T + 20); assert "app.js, page.css: do not touch" in text and "(css)" not in text.split("You can start now")[1]


# ── what is said, and when ──────────────────────────────────────────────────

def night(gear, seconds, news=()):
    """An agent that ignores everything, beside a workflow that never ends. When is it told, and about what?"""
    r, told = Road("a", "b", gear=gear), []; r.lab(1, "wait", "a", "The ultracode is building it"); run = part(-20)
    for t in range(2, seconds, 5):
        for at, pid in news:
            if at <= t < at + 5: r.place(at, pid)
        about = push.keys(r.b, r.was, "lab", [run], T + t)
        if r.lean(t, run, since=2) and push.due(r.was, gear, T + max([2, *(x for x, _ in told)]), T + t, "lab", about):
            r.put(t, "watchman", {"op": "told", "name": "lab", "guide": "watchman", "text": push.says(about), "push": sorted(about)}); told.append((t, about))
    return told

@pytest.mark.parametrize("gear, first", [("full", 20), ("high", 45), ("normal", 90), ("low", 600)])
def test_said_soon_and_never_twice_about_the_same(gear, first):
    told = night(gear, 1500); assert len(told) == 1 and first <= told[0][0] - 2 < first + 6 and told[0][1] == {"b"}

def test_something_new_is_said_but_ever_more_rarely():
    told = night("high", 3400, [(200 * i, f"n{i}") for i in range(1, 17)]); times = [t for t, _ in told]; gaps = [b - a for a, b in zip(times, times[1:])]; assert len(told) == crew.GEARS["high"]["tries"] and gaps[0] >= 180 and gaps[1] >= 360 and gaps[2] >= 720 and len({frozenset(k) for _, k in told}) == len(told)

def test_new_words_have_time_to_become_stops_and_nothing_is_asked_once():
    r = Road("a"); r.say(100, "More"); assert not push.due(r.was, "high", T, T + 140, "lab", {"a"}) and push.due(r.was, "high", T, T + 146, "lab", {"a"})
    assert push.due(r.was, "high", T, T + 200, "lab", set()) and not push.due(r.was, "normal", T, T + 9999, "lab", set()); r.put(200, "watchman", {"op": "told", "name": "lab", "text": "x", "push": []}); assert not push.due(r.was, "high", T, T + 9999, "lab", set())
    r.say(10000, "One more"); assert push.due(r.was, "high", T, T + 10100, "lab", set())

def test_the_letter():
    r = Road("a", "b", "c"); n = r.say(1, 'Do "this" now'); r.place(2, "w", said=[n], do="the thing"); r.lab(1, "wait", "a", "The ultracode is building it"); run = part(-9, run={"name": 'the "big" one', "phases": [], "agents": [{"id": "1", "label": "x", "state": "done"}, {"id": "2", "label": "y", "state": "works"}]}); text = push.message("m", r.b, r.was, "lab", [run, part(3, None, "helper", "Draw")], T + 900)
    for bit in ('"the big one" (a workflow, 1 of 2 back)', '"Draw" (a subagent)', '"Waypoint b" (b), 15 min', 'Do "this" now', "side by side", "to a new agent", "waze drive m ", "told when one is back"): assert bit in text, bit
    assert "(a)" not in text and text.endswith(crew.NO_PERMISSION) and "no permission" in text and "still stands" in text and len(text) < 2600
    for pid in "bcw": r.lab(901, "arrive", pid, "there")
    text = push.message("m", r.b, r.was, "lab", [run], T + 950); assert "Nothing else is left" in text and "in one line" in text and "waze upgrade" in text and text.endswith(crew.NO_PERMISSION)
    r2 = push.neglected(r.b, r.was, {}, T + 99999); assert r2 == [] or r2[0]["ids"] != ["b"]

def test_what_the_button_would_send():
    r = Road("a"); row = push.neglected(r.b, r.was, {}, T + 900)[0]; to, text = push.request("m", r.b, row, T + 900); assert to == "lab" and '"Waypoint a" (a), 15 min' in text and text.endswith(crew.NO_PERMISSION)


# ── how fast ────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("word, s", [("fresh", dict(level=.6, fuel=.1)), ("busy", dict(level=.6, fuel=.5)), ("tired", dict(level=.6, fuel=.86)), ("slow", dict(level=.05, fuel=.1)), ("stuck", dict(level=0, quiet=901)), ("stuck", dict(state="needs")), ("resting", dict(state="rests", fuel=.2)), ("tired", dict(state="rests", fuel=.9)), ("away", dict(state="gone"))])
def test_one_word_for_how_it_is(word, s): got = push.health({"state": "works", "since": T - 600, **s}, T); assert got[0] == word and got[1].endswith(".")

def test_who_rests_counts_as_nothing_and_who_has_nothing_to_do_not_at_all():
    r = Road("a", "b"); r.place(0, "s", who="smith"); r.lab(1, "drive", "a"); go = lambda **k: push.pace({"m": (r.b, r.was)}, {"m": k}, T + 60)["m"]; works, rests = dict(state="works", since=T, level=.8), dict(state="rests", since=T)
    got = go(lab=works, smith=rests); assert got["average"] == .4 and got["of"] == 2 and got["line"] == "1 of 3 ready waypointz are being driven" and [a["counts"] for a in got["agents"]] == [True, True] and got["agents"][1]["level"] == 0
    r.put(50, "smith", {"op": "arrive", "id": "s", "text": "there"}); got = go(lab=works, smith=rests); assert got["average"] == .8 and got["of"] == 1 and got["hour"] == 1 and got["wait"]["id"] == "b"
    assert go(lab=dict(state="gone"), smith=rests)["average"] is None and push.pace({"m": (board.Board(), [])}, {}, T)["m"]["line"] == "Nothing is ready to be driven"
    r.lab(55, "wait", "a", "The ultracode is building it"); r.lab(56, "arrive", "b", "there"); got = go(lab={**rests, "parts": [part(20)]}); assert got["average"] is None and got["driven"] == got["ready"] == 1          # its helper is on all it has

def test_when_all_is_reached_or_why_nobody_can_say():
    r = Road(*"abcdef"); why = lambda t: push.ends(r.b, r.was, T + t).get("why") or ""; assert "last hour" in why(10); [r.lab(100 * i, "drive", p) for i, p in enumerate("abc", 1)]; [r.lab(100 * i + 420 + 60 * i, "arrive", p) for i, p in enumerate("abc", 1)]; assert "3 waypointz" in why(900)
    for i, p in enumerate(["x", "y"], 4): r.place(1000, p); r.lab(1001, "drive", p); r.lab(1000 + 100 * i, "arrive", p)
    got = push.ends(r.b, r.was, T + 1600); assert 5 <= got["from"] <= got["to"] <= 60
    r.place(1600, "gate", oneway=True); assert "your yes" in why(1601); r.put(1602, "you", {"op": "no", "id": "gate"}, person=True); assert not why(1603); r.lab(1604, "block", "d"); assert "closed" in why(1605)
    [r.lab(1700, "arrive", p, "there") for p in "def"]; assert why(1800) == "Everything is reached." and "last hour" not in why(9999)


# ── the page, and joined to the guides ──────────────────────────────────────

def test_the_page_uses_the_same_limits():
    js = (PAGE / "pace.js").read_text(); got = {k: float("inf") if v == "Infinity" else float(v) for k, v in re.findall(r"(\w+): (\w+)", re.search(r"const LONG = \{(.*?)\}", js)[1])}; assert {k: min(v, crew.NEVER) for k, v in got.items()} == push.LONG
    assert set(re.findall(r"(\w+): '#", re.search(r"HEALTH = \{(.*?)\}", js)[1])) == {"fresh", "busy", "tired", "slow", "stuck", "resting", "away"}

joined = pytest.mark.skipif(not hasattr(guides, "push"), reason="the guides do not know push.py yet")

@joined
def test_the_watchman_tells_one_that_leans_although_its_session_says_busy(tmp_path, monkeypatch):
    T = float(int(time.time())); sid, clock = "0" * 8 + "-0000-0000-0000-" + "0" * 12, [T]; d = tmp_path / "records" / "p"; d.mkdir(parents=True); f = d / f"{sid}.jsonl"; told = []; monkeypatch.setattr(board.time, "time", lambda: clock[0])
    row = lambda what, **m: json.dumps({"type": what, "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(clock[0])), "uuid": str(clock[0]), "message": m}) + "\n"
    class Pretend(crew.Sessions):
        now = "works"
        def state(self, s): return self.now, T
        def tell(self, s, text): told.append(text)
    looker = harness.Harness(watch.Watch(tmp_path / "records")); s = Pretend(); g = guides.Guides(s, {}, looker.watch, looker=looker); f.write_text(row("user", content="go") + row("assistant", id="1", model="m", stop_reason="tool_use", content=[{"type": "tool_use", "id": "t1", "name": "Agent", "input": {"description": "Draw it", "run_in_background": True}}]) + row("user", content=[{"type": "tool_result", "tool_use_id": "t1", "content": "Async agent launched. agentId: abcdef12 (running in the background)"}]))
    board.put("m", "you", [{"op": "crew", "name": "lab", "session": sid}, {"op": "place", "id": "a", "title": "Pictures", "who": "lab"}, {"op": "place", "id": "b", "title": "Button", "who": "lab"}], t=T); board.put("m", "lab", [{"op": "wait", "id": "a", "text": "A subagent draws it"}], t=T + 1)
    def go(n):
        for _ in range(n): clock[0] += 1; looker.look({sid}); g.look(clock[0])
    is_ = lambda: push.Past(board.read("m")).states["lab"]["is"]
    go(200); assert is_() == "works" and not told                                # in the middle of its turn, however long that takes
    with open(f, "a") as fh: fh.write(row("assistant", id="2", model="m", stop_reason="end_turn", content=[{"type": "text", "text": "I wait."}]))
    go(30); assert is_() == "leans" and not told; go(40); assert len(told) == 1 and "(b)" in told[0] and "(a)" not in told[0] and '"Draw it" (a subagent)' in told[0]; go(3000); assert len(told) == 1
    e = [e for e in board.read("m") if e["o"]["op"] == "told"]; assert e[0]["by"] == e[0]["o"]["guide"] == "watchman" and e[0]["o"]["push"] == ["b"]
    g = guides.Guides(s, {}, looker.watch, looker=looker); go(600); assert len(told) == 1                                                                              # a restart does not begin again
    s.now = "needs"; board.put("m", "you", [{"op": "place", "id": "c", "title": "New", "who": "lab"}], t=clock[0]); go(2000); assert len(told) == 1 and is_() == "needs"                      # its window asks the person something: that comes first
    s.now = "works"; go(100); assert len(told) == 2 and "(c)" in told[1]
    with open(f, "a") as fh: fh.write(row("user", content=[{"type": "text", "text": "[Request interrupted by user]"}]))
    board.put("m", "surveyor", [{"op": "place", "id": "d", "title": "Newer", "who": "lab"}], t=clock[0]); go(4000); assert len(told) == 2 and is_() == "waits"           # the person stopped it

def test_what_the_person_lets_be_is_not_neglected():
    board.put("rest1", "you", [{"op": "said", "text": "one", "who": "you"}, {"op": "crew", "name": "a", "session": "s"}, {"op": "place", "id": "p", "title": "P", "said": [1], "who": "a"}], t=1000)
    ids = lambda: [i for r in push.neglected(board.Board(board.read("rest1")), board.read("rest1"), {}, 9000) for i in r["ids"]]; assert "p" in ids()
    board.put("rest1", "you", [{"op": "change", "id": "p", "rest": True}], t=1001); assert "p" not in ids()
