"""What it costs to be looked after: every letter is a whole turn of an agent, every message to a page is work. The guides on a clock the test turns; no real session, no model."""
import json, os, types, urllib.request
import pytest
from agentwaze import board, crew, guides, server
from test_guides import Pretend, Road, home, road, web

letters = lambda road, s="L": [t for w, t in road.s.told if w == s]
def works_and_rests(road, does, seconds, step=5, s="L", turn=40):
    """The agent works for a while after each letter, does what `does` says, and rests again."""
    seen, until = len(letters(road, s)), 0
    for _ in range(int(seconds / step)):
        road.t += step; road.g.look(road.t)
        if len(letters(road, s)) > seen: seen, until = len(letters(road, s)), road.t + turn; road.s.now[s] = ("works", road.t)
        if until and road.t >= until: until = 0; does(); road.s.now[s] = ("rests", road.t)
    return seen


# ── letters ─────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("gear,most", [("low", 1), ("normal", 3), ("high", 4), ("full", 6)])
@pytest.mark.parametrize("says", ["wait", "step"])
def test_who_answers_each_letter_is_not_written_to_for_ever(road, gear, most, says):
    """An open question, and an agent that says after every letter that it waits, or that it is at it."""
    road.person({"op": "gear", "name": "lab", "gear": gear}); road.go(8); road.s.told.clear(); road.put("lab", {"op": "ask", "id": "a", "text": "Which one?", "options": ["x", "y"]}); road.rest()
    assert works_and_rests(road, lambda: road.put("lab", {"op": says, "id": "a", "text": "the user's answer"}), 6 * 3600) == most

@pytest.mark.parametrize("gear,most", [("park", 0), ("low", 1), ("normal", 3), ("high", 4), ("full", 6)])
def test_a_wait_for_something_outside_is_not_asked_about_day_and_night(road, gear, most):
    road.person({"op": "gear", "name": "lab", "gear": gear}); road.go(8); road.s.told.clear(); road.put("lab", {"op": "wait", "id": "a", "text": "the bank has to open the account"}); road.rest()
    assert works_and_rests(road, lambda: road.put("lab", {"op": "wait", "id": "a", "text": "still the bank"}), 24 * 3600, 20) <= most

def test_one_question_is_one_row_of_letters_whatever_else_the_agent_reaches(road):
    """It does what the marshal asks: leaves the question standing and goes on with the rest. That is no new question."""
    for i in range(12): road.put("surveyor", {"op": "place", "id": f"r{i}", "title": f"Rest {i}", "who": "lab"})
    road.put("lab", {"op": "ask", "id": "a", "text": "Hebrew or English?", "options": ["Hebrew", "English"]}); road.rest(); left = iter(range(12))
    works_and_rests(road, lambda: (i := next(left, None)) is not None and road.put("lab", {"op": "arrive", "id": f"r{i}", "text": "works"}), 6 * 3600)
    assert sum("holds the road" in t for t in letters(road)) == crew.GEARS["high"]["tries"]
    road.put("lab", {"op": "answer", "id": "a", "text": "both"}); road.go(30); road.put("lab", {"op": "ask", "id": "a", "text": "And the size?", "options": ["1", "2"]}); road.rest("L"); road.go(120); assert sum("holds the road" in t for t in letters(road)) == crew.GEARS["high"]["tries"] + 1      # another question is

@pytest.mark.parametrize("text", ["Thanks, lovely!", "Looks good!", "תודה רבה!", "Wow. Great job"])
def test_praise_costs_nobody_a_turn_and_goes_along_with_the_next_words(road, text):
    for w, p in (("lab", "a"), ("smith", "b")): road.put(w, {"op": "arrive", "id": p, "text": "works"})
    road.rest(); road.go(400); road.s.told.clear(); n = len(road.phrases()); road.say(text); road.put("surveyor", {"op": "aside", "at": road.phrases()[n:], "why": "praise"}); road.planning["m"] = "done"; road.go(4 * 3600, 20); assert not road.s.told
    road.restart(); road.go(30); assert not road.s.told
    road.say("Now make it blue"); road.go(40); assert len(road.s.told) == 2 and all(text in t and "Now make it blue" in t for _, t in road.s.told)

@pytest.mark.parametrize("text", ["Thanks, but stop.", "Looks good, publish it", "I am going to sleep, do not ask me anything", "Great. Now make it blue", "ok", "תודה, עכשיו תעצור"])
def test_whatever_is_more_than_praise_goes_at_once(road, text):
    """A model called it an aside. It is his word all the same."""
    n = len(road.phrases()); road.say(text); road.put("surveyor", {"op": "aside", "at": road.phrases()[n:], "why": "asks for nothing"}); road.planning["m"] = "done"; road.go(10); assert len(road.s.told) == 2 and all(text in t for _, t in road.s.told)

def test_only_who_reached_something_new_is_asked_for_improvements_again(road):
    for w, p in (("lab", "a"), ("smith", "b")): road.put(w, {"op": "arrive", "id": p, "text": "works"})
    road.rest(); road.go(600); asked = lambda s: sum("fresh eyes" in t for t in letters(road, s)); assert asked("L") == asked("S") == 1
    n = len(road.phrases()); road.say("Make the button a bit bigger"); road.made("c", "lab", *road.phrases()[n:]); road.go(60); road.put("lab", {"op": "arrive", "id": "c", "text": "bigger, seen"}); road.rest("L"); road.go(3600, 5); assert (asked("L"), asked("S")) == (2, 1)

def test_a_map_with_nothing_left_is_left_alone_although_its_agent_works_elsewhere(road, monkeypatch):
    """The notes of the guides about who works and who rests do not keep it awake."""
    for w, p in (("lab", "a"), ("smith", "b")): road.put(w, {"op": "block", "id": p, "text": "given up"})
    f, real = board.file_of("m"), board.put; monkeypatch.setattr(board, "put", lambda mid, *a, **k: (real(mid, *a, **k), os.utime(board.file_of(mid), (road.t, road.t)))[0]); os.utime(f, (road.t, road.t))
    def day():
        for i in range(48):
            for s in "LS": road.s.now[s] = ("works" if i % 2 else "rests", road.t)
            road.go(1800, 90)
    day(); day(); size = f.stat().st_size; day(); day(); assert f.stat().st_size == size
    road.say("Take it up again"); os.utime(f, (road.t, road.t)); road.go(60); assert len(road.s.told) == 2                      # his words wake it


# ── the page ────────────────────────────────────────────────────────────────

def test_only_the_map_he_looks_at_gets_the_past(web, monkeypatch):
    app, monkeypatched = server.APP, monkeypatch.setattr(server, "FAR", 0); app.shown, app.starts, app.called = {}, {}, lambda s: ""; app.look_at = types.MethodType(server.App.look_at, app); asked = []
    class Harness:
        def news(self, session, version, start, past): asked.append(past); return (1, {"parts": [{"id": "old"}] if past else []}) if not version else (version, None)
    app.harness = Harness(); board.put("n", "x", [{"op": "map", "title": "Other"}]); app.sessions = {"m": {"lab": "L"}, "n": {"lab": "L"}}; r = urllib.request.urlopen(web.url + "/events?key=k&page=p&map=m", timeout=5)
    def nxt():
        while True:
            if (line := r.readline()).startswith(b"data: ") and "with" in (d := json.loads(line[6:])): return d["with"], len(d["parts"])
    assert {nxt(), nxt()} == {("m", 1), ("n", 0)}; assert web("/shown", page="p", map="n")[0] == 200 and nxt() == ("n", 1)

def test_far_maps_are_told_now_and_then(web, monkeypatch):
    app, calls = server.APP, []; app.shown, app.starts, app.called = {}, {}, lambda s: ""; app.look_at = types.MethodType(server.App.look_at, app)
    class Harness:
        def news(self, session, version, start, past): calls.append(past); return version + 1, {"parts": []}
    app.harness = Harness(); app.sessions = {"m": {"lab": "L"}, "n": {"lab": "L"}}; r = urllib.request.urlopen(web.url + "/events?key=k&page=p&map=m", timeout=5); got = []
    while got.count("m") < 5:
        if (line := r.readline()).startswith(b"data: ") and "with" in (d := json.loads(line[6:])): got.append(d["with"])
    assert got.count("n") == 1


# ── the files of the sessions ───────────────────────────────────────────────

def test_a_session_file_with_a_bracket_too_many_is_no_closed_session(tmp_path):
    """Seen on this Mac: two of eighteen open sessions had one, for days. Nobody there would ever have got his words."""
    d = tmp_path / "sessions"; d.mkdir(); row = {"pid": os.getpid(), "sessionId": "S", "status": "busy", "statusUpdatedAt": 5000, "startedAt": 2000}; f = d / "1.json"; f.write_text(json.dumps(row) + "}"); s = crew.Sessions(tmp_path)
    assert s.state("S") == ("works", 5.0) and s.began("S") == 2.0
    f.write_text(json.dumps(row)[:30]); s.read = 0; assert s.state("S") == ("works", 5.0)                                     # being written this moment
    f.write_text(json.dumps({**row, "status": "idle"})); s.read = 0; assert s.state("S")[0] == "rests"; f.unlink(); s.read = 0; assert s.state("S")[0] == "gone" and s.began("S") == 0
    f.write_text("{"); (d / "2.json").write_text("[]"); s.read = 0; s.last.clear(); assert s.state("S")[0] == "gone"
