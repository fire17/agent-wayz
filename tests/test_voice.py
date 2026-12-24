"""What the voice may do as the person: gears, answers, and above all the yes to what cannot be undone."""
import json, sys, threading, time
from pathlib import Path
import pytest
from agentwaze import board, crew, tools, voice

HERE = Path(__file__).parent


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(board, "HOME", tmp_path); monkeypatch.setattr(voice, "WORDS_WITHIN", .15)
    monkeypatch.setenv("WAZE_REALTALK", f"{sys.executable}\n{HERE / 'pretend_engine.py'}"); return tmp_path


def road(mid="m"):
    board.put(mid, "you", [{"op": "said", "text": "Build the app. Publish it. Delete the old one."}, {"op": "map", "title": "The App", "goal": "an app"}, {"op": "crew", "name": "realtalk-lab"}, {"op": "crew", "name": "painter"},
                           {"op": "place", "id": "a", "title": "Working app", "said": [1], "who": "realtalk-lab"},
                           {"op": "place", "id": "p", "title": "Publish the app", "do": "Put it in the store.", "said": [2], "who": "realtalk-lab", "oneway": True, "oneway_why": "everybody can see it"},
                           {"op": "place", "id": "d", "title": "Delete the old one", "said": [3], "who": "painter", "oneway": True}])
    return mid


class Talk:
    """The real Voice with the pretended engine, one line after the other."""
    def __init__(self, m):
        self.v, self.m, self.at = voice.Voice(), m, 0
        self.v.mode("talk", "page", m); self.until(lambda d: d.get("state", {}).get("mic"))
    def until(self, test, secs=5):
        end = time.time() + secs
        while time.time() < end:
            for n, d in list(self.v.log):
                if n > self.at and test(d): self.at = n; return d
            time.sleep(.005)
        raise AssertionError(f"never came; got {self.v.log[-5:]}")
    def tool(self, name, /, **a):
        """Calls it, and hears the voice say the answer aloud (the pretended engine repeats it)."""
        out, send = [], self.v.send
        self.v.send = lambda **line: (out.append(line["output"]) if line.get("do") == "result" else None, send(**line))[1]
        send(do="type", text=f"tool {name} {json.dumps(a)}"); self.until(lambda d: d.get("is") == "reply"); self.v.send = send
        return out[0]
    def says(self, text): self.v.send(do="type", text=f"user {text}"); self.until(lambda d: d.get("is") == "user" and d.get("text") == text)
    def place(self, pid): return board.Board(board.read(self.m)).places[pid]


@pytest.fixture
def talk():
    t = Talk(road()); yield t; t.v.close()


# ── the yes ──

def test_a_yes_goes_through_only_after_it_was_said_to_what_would_happen(talk):
    got = talk.tool("yes", place="publish"); assert got["ok"] is False and all(x in got["would_happen"] for x in ("Publish the app", "Put it in the store", "everybody can see it", "realtalk-lab")) and not talk.place("p").get("yes")
    talk.says("כן, תעשה את זה"); assert talk.tool("yes", place="publish")["ok"] is True and talk.place("p")["yes"] and not talk.place("d").get("yes")
    last = board.read(talk.m)[-1]; assert last["o"]["op"] == "yes" and last["by"] == "you"
    board.put(talk.m, "realtalk-lab", [{"op": "drive", "id": "p"}]); assert talk.place("p")["state"] == "driving"

def test_one_call_never_goes_through(talk):
    talk.says("yes publish it, yes"); assert talk.tool("yes", place="publish")["ok"] is False and not talk.place("p").get("yes")

def test_calling_again_without_new_words_never_goes_through(talk):
    for _ in range(4): assert talk.tool("yes", place="publish")["ok"] is False
    assert not talk.place("p").get("yes")

def test_a_yes_to_one_place_is_none_to_another(talk):
    talk.tool("yes", place="publish"); talk.says("yes"); assert talk.tool("yes", place="delete the old one")["ok"] is False
    assert talk.tool("yes", place="publish")["ok"] is False                       # and the first one has to be asked again
    assert not talk.place("p").get("yes") and not talk.place("d").get("yes")

def test_a_late_yes_never_goes_through(talk, monkeypatch):
    talk.tool("yes", place="publish"); talk.says("yes"); monkeypatch.setattr(voice, "YES_WITHIN", 0); assert talk.tool("yes", place="publish")["ok"] is False
    monkeypatch.setattr(voice, "YES_WITHIN", 60); assert talk.tool("yes", place="publish")["ok"] is False and not talk.place("p").get("yes")

def test_sixty_seconds():
    assert voice.YES_WITHIN == 60

@pytest.mark.parametrize("words", ["no", "yes but not now", "wait", "what would that do?", "yes?", "the map please", "don't do it", "yes, if the tests pass", "I'll say yes tomorrow.", "I refuse to do it.", "It is too early to say yes.", "Yes to the other one", "Yes, tell me what it costs first", "כן, שמעתי.", "כן, תפרסם את השני", "לא", "כן אבל לא עכשיו", "רגע", "אולי"])
def test_only_a_clear_yes_counts(talk, words):
    talk.tool("yes", place="publish"); talk.says(words); assert talk.tool("yes", place="publish")["ok"] is False and not talk.place("p").get("yes")

def test_a_no_after_the_yes_closes_it_again(talk):
    talk.tool("yes", place="publish"); talk.says("yes"); talk.says("no, stop"); assert talk.tool("yes", place="publish")["ok"] is False and not talk.place("p").get("yes")

def test_when_the_step_has_changed_meanwhile_it_is_asked_again(talk):
    talk.tool("yes", place="publish"); talk.says("yes"); board.put(talk.m, "painter", [{"op": "change", "id": "p", "do": "Put it in the store and delete the old one."}])
    got = talk.tool("yes", place="publish"); assert got["ok"] is False and "delete the old one" in got["would_happen"] and not talk.place("p").get("yes")

def test_leaving_the_conversation_forgets_it(talk):
    talk.tool("yes", place="publish"); talk.says("yes"); talk.v.mode("off"); talk.v.mode("talk", "page", talk.m); assert talk.tool("yes", place="publish")["ok"] is False and not talk.place("p").get("yes")

def test_a_command_or_an_agent_cannot(talk):
    for op in ({"op": "yes", "id": "p"}, {"op": "no", "id": "p", "text": "x"}, {"op": "gear", "name": "painter", "gear": "full"}):
        with pytest.raises(board.Refused): board.put(talk.m, "you", [op])
    with pytest.raises(TypeError): tools.gear(talk.m, "painter", "full")            # the tools themselves hold no such right
    assert talk.tool("yes", place="working app")["ok"] is False and "needs no yes" in talk.tool("yes", place="working app")["why"]


# the order of the lines, one by one, as the real engine sends them
line = lambda is_, id, text, done=True, **k: {"is": is_, "id": id, "text": text, "done": done, **k}
WOULD = lambda: "it is published"

def test_the_sentence_that_began_it_is_not_the_answer():
    """Its words are written down only after the tool was called."""
    g = voice.Gate(); g.hear(line("user", "u1", "yes pub", done=False)); assert not g.passes("m", "p", WOULD); g.hear(line("user", "u1", "yes publish it")); g.hear(line("reply", "r1", "No way back. Yes?")); assert not g.passes("m", "p", WOULD)
    g = voice.Gate(); assert not g.passes("m", "p", WOULD); g.hear(line("user", "u1", "yes publish it")); g.hear(line("reply", "r1", "No way back. Yes?")); assert not g.passes("m", "p", WOULD)

@pytest.mark.parametrize("reply", [None, line("reply", "r1", "It is pub", cut=True), line("reply", "r1", "It is", done=False), line("reply", "r1", ""), line("reply", "r0", "The answer from before.")])
def test_who_was_not_told_to_the_end_has_not_said_yes(reply):
    g = voice.Gate(); g.hear(line("reply", "r0", "The ans", done=False)); assert not g.passes("m", "p", WOULD)
    if reply: g.hear(reply)
    g.hear(line("user", "u2", "yes")); assert not g.passes("m", "p", WOULD)

def test_a_yes_that_is_written_down_a_moment_later_is_waited_for(monkeypatch):
    monkeypatch.setattr(voice, "WORDS_WITHIN", 3); g = voice.Gate(); assert not g.passes("m", "p", WOULD); g.hear(line("reply", "r1", "No way back. Yes?")); g.hear(line("user", "u2", "ye", done=False))
    threading.Timer(.2, lambda: g.hear(line("user", "u2", "yes"))).start(); assert g.passes("m", "p", WOULD) and not g.passes("m", "p", WOULD)      # and it counts once

@pytest.mark.parametrize("words", [["I have heard you", "yes"], ["yes", "but only to my friends"], ["yes", "and then show me the map"]])
def test_anything_else_in_between_or_after_is_asked_again(words):
    g = voice.Gate(); g.passes("m", "p", WOULD); g.hear(line("reply", "r1", "No way back. Yes?")); [g.hear(line("user", f"u{i}", w)) for i, w in enumerate(words)]; assert not g.passes("m", "p", WOULD)

def test_the_same_place_on_another_map_is_another_place():
    g = voice.Gate(); g.passes("m", "p", WOULD); g.hear(line("reply", "r1", "Yes?")); g.hear(line("user", "u2", "yes")); assert not g.passes("m2", "p", WOULD)

@pytest.mark.parametrize("text, is_", [("Yes.", "yes"), ("yes, no problem", "yes"), ("כן, למה לא", "yes"), ("Go ahead!", "yes"), ("yeah do it", "yes"), ("I can't say yes", "no"), ("okay", ""), ("are you sure", ""), ("yesterday", ""), ("", ""), ("yes, later", "no"), ("Yes, please, go ahead.", "yes"), ("sure, yes", "yes"), ("כן כן, בבקשה", "yes"), ("why not", "no"), ("Why would I say yes to that", ""), ("Who said yes", ""), ("Let Shai do it", ""), ("yes?", ""), ("מוקדם מדי להגיד כן", "no"), ("yes " * 20, "")])
def test_clear_words(text, is_): assert tools.meant(text) == is_


# ── no, answers, gears ──

def test_a_no_is_at_once_and_takes_a_yes_back(talk):
    talk.tool("yes", place="publish"); talk.says("yes"); talk.tool("yes", place="publish"); assert talk.place("p")["yes"]
    assert talk.tool("no", place="publish", words="only for my friends")["ok"] and talk.place("p")["no"] == "only for my friends" and not talk.place("p")["yes"]
    assert "only for my friends" in tools.look(talk.m, "questions") and "The person said no" in tools.look(talk.m, "place", "publish")
    assert talk.tool("no", place="delete the old one")["ok"] and talk.place("d")["no"]

def test_an_answer_goes_to_the_question_in_their_words(talk):
    assert talk.tool("answer", place="working app", words="blue")["ok"] is False
    board.put(talk.m, "realtalk-lab", [{"op": "ask", "id": "a", "text": "Which colour?", "options": ["blue", "red"], "best": "red"}])
    seen = tools.look(talk.m, "questions"); assert all(x in seen for x in ("Which colour?", "blue / red", '"red" until', "Publish the app", "everybody can see it")) and "Open questions" in tools.summary(talk.m)
    assert talk.tool("answer", place="publish", words="blue")["ok"] is False and talk.place("a")["question"]     # meant plainly, and there is none there
    assert talk.tool("answer", place="the colour app", words="כחול, אבל כהה")["ok"] is True and talk.place("a")["answered"]["text"] == "כחול, אבל כהה" and "question" not in talk.place("a")

def test_an_answer_is_not_a_yes(talk):
    board.put(talk.m, "realtalk-lab", [{"op": "ask", "id": "p", "text": "Which store?", "options": ["yes, both", "one"]}]); got = talk.tool("answer", place="publish", words="yes, both"); assert got["ok"] and "not the yes" in got["now"] and not talk.place("p").get("yes")

def test_gears(talk):
    gear = lambda: dict(crew.Life(board.read(talk.m)).gear)
    assert talk.tool("gear", name="the lab", gear="low")["ok"] and gear() == {"realtalk-lab": "low"} and "drives in gear low" in tools.look(talk.m, "now")
    assert talk.tool("gear", name="everybody", gear="park")["ok"] and gear() == {"realtalk-lab": "park", "painter": "park"}
    before = board.read(talk.m); assert talk.tool("gear", name="nobody", gear="low")["ok"] is False and talk.tool("gear", name="painter", gear="warp")["ok"] is False and board.read(talk.m) == before

def test_everything_as_the_person_goes_through_what_was_handed_in():
    m, did = road(), []; v = voice.Voice(put=lambda mid, by, ops: did.append((by, ops[0]["op"]))); v.map = m
    v.do("gear", {"name": "painter", "gear": "low"}); v.do("no", {"place": "publish"}); v.do("tell", {"words": "more"}); v.do("change", {"place": "working", "what": "name", "value": "App"}); v.do("agent", {"name": "painter", "do": "let_rest"})
    assert did == [("you", x) for x in ("gear", "no", "said", "change", "calm")]

def test_what_stands_where():
    m = road(); w = tools.look(m, "waiting"); assert "Can be driven to now: Working app\n" in w and "Publish the app no way back, waits for the person's yes" in w
    board.put(m, "realtalk-lab", [{"op": "arrive", "id": "a", "text": "runs"}, {"op": "upgrade", "id": "a", "text": "twice as fast"}]); assert "twice as fast" in tools.look(m, "place", "working app")
    board.put(m, "watchman", [{"op": "state", "name": "painter", "is": "jams", "text": "A question"}, {"op": "state", "name": "realtalk-lab", "is": "needs", "text": "In its window"}]); assert "painter is in a jam: A question It drives in gear high" in tools.summary(m) and "realtalk-lab has a question in its own window" in tools.look(m, "questions")

def test_the_tools_say_what_the_map_can_do():
    by = {t["name"]: t["parameters"]["properties"] for t in tools.SPECS}; assert set(by) >= {"gear", "answer", "yes", "no"} and by["gear"]["gear"]["enum"] == list(crew.GEARS) and "questions" in by["look"]["at"]["enum"]
    for word in ("GEARS", "GUIDES", "ONE-WAY", "JAM", "UPGRADE", "CARPET", "FORM"): assert word in tools.PERSONA

def test_a_step_that_changes_in_the_last_moment_gets_no_yes(talk, monkeypatch):
    v = talk.v; monkeypatch.setattr(v.gate, "passes", lambda mid, pid, would: bool(would()) and bool(board.put(mid, "painter", [{"op": "change", "id": pid, "done": "every customer has it"}])))
    with pytest.raises(board.Refused, match="changed since"): v.do("yes", {"place": "publish"})
    assert not talk.place("p").get("yes") and "every customer has it" in tools.no_way_back(board.Board(board.read(talk.m)), talk.place("p"))

def test_an_answer_goes_to_the_question_that_was_read_out(talk):
    ask = lambda text, *o: board.put(talk.m, "realtalk-lab", [{"op": "ask", "id": "a", "text": text, "options": list(o)}]); ask("Which colour?", "Blue", "Red"); assert "Which colour?" in talk.v.do("look", {"at": "questions"}); board.put(talk.m, "realtalk-lab", [{"op": "answer", "id": "a", "text": "needless"}]); ask("What about the old records?", "Keep them", "Remove them")
    got = talk.tool("answer", place="working app", words="Red"); assert got["ok"] is False and "old records" in got["why"] and "Keep them / Remove them" in got["why"] and talk.place("a")["question"]
    assert talk.tool("answer", place="working app", words="Keep them")["ok"] and talk.place("a")["answered"]["question"] == "What about the old records?"

def test_the_whole_of_long_words_and_a_no_to_any_step(talk):
    long = "Please look at the menu again. " * 90 + "And NEVER send the invoices."; talk.v.do("tell", {"words": long}, "c"); assert board.read(talk.m)[-1]["o"]["text"] == long
    assert talk.tool("no", place="working app", words=long)["ok"] and talk.place("a")["no"] == long and "said no" in tools.look(talk.m, "questions") and "said no" in tools.look(talk.m, "place", "working app"); assert talk.tool("yes", place="working app")["ok"] and not talk.place("a").get("no")
    board.put(talk.m, "smith", [{"op": "said", "text": "Go on", "who": "you"}]); assert "smith says the person said" in tools.look(talk.m, "words")
