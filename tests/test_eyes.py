import json, time
import pytest


@pytest.fixture(autouse=True)
def a_person(monkeypatch):
    for k in ("CLAUDE_CODE_SESSION_ID", "CLAUDECODE", "WAZE_AS"):
        monkeypatch.delenv(k, raising=False)
from agentwaze import board, eyes, planner


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(board, "HOME", tmp_path)
    monkeypatch.setattr(planner, "settings", lambda: {"model": "claude-sonnet-5-6", "base": "x", "key_file": "x"})
    return tmp_path


def road(tmp_path, mid="m", proof="ran tests/test_x.py: 3 passed", t=None):
    (tmp_path / "work").mkdir(exist_ok=True)
    board.put(mid, "you", [{"op": "said", "text": "Make a button that dictates. In Hebrew."}, {"op": "map", "title": "Job", "goal": "g"},
                           {"op": "place", "id": "a", "title": "Dictate button", "do": f"Build it in {tmp_path / 'work'}", "said": [1, 2]}], t=t)
    board.put(mid, "worker", [{"op": "drive", "id": "a"}], t=t)
    (tmp_path / "work" / "button.js").write_text("x")
    board.put(mid, "worker", [{"op": "arrive", "id": "a", "text": f"button.js is there, {proof}"}], t=t)
    return mid


class Fake:
    """planner.stream as the eyes see it. Records what it was asked."""
    def __init__(self, *answers):
        self.answers, self.asked = list(answers), []
    def __call__(self, messages):
        self.asked.append(messages)
        a = self.answers.pop(0)
        return iter([a] if a else [])


def fake(monkeypatch, *answers):
    f = Fake(*answers)
    monkeypatch.setattr(planner, "stream", lambda messages: f(messages))
    return f


def test_off_until_turned_on_and_the_price_comes_first(tmp_path):
    road(tmp_path, t=time.time() - 100)
    assert not eyes.config()["on"] and eyes.due() == []
    said = eyes.run(["on"])
    assert "Not turned on" in said and "$" in said and not eyes.config()["on"]
    said = eyes.run(["on", "--yes"], who="sam")
    assert eyes.config()["on"] and eyes.config()["by"] == "you" and "$" in said
    assert eyes.due() == []                       # what was reached before it was turned on costs nothing
    assert "OFF" in eyes.run(["off"]) and not eyes.config()["on"]


def test_a_look_only_at_what_is_reached(tmp_path):
    mid = road(tmp_path)
    board.put(mid, "you", [{"op": "place", "id": "b", "title": "Other", "said": [1]}])
    with pytest.raises(board.Refused):
        eyes.case(mid, "b")
    with pytest.raises(board.Refused):
        eyes.case(mid, "nope")


def test_the_hands_gather_facts_never_contents(tmp_path):
    mid = road(tmp_path, proof="and see work/gone.py")
    c = eyes.case(mid, "a")
    assert any(f.startswith("button.js: there") and "changed while" in f for f in c["facts"])
    assert any("gone.py: NOT FOUND" in f for f in c["facts"])
    (tmp_path / "work" / "button.js").write_text("SECRET")
    assert "SECRET" not in json.dumps(eyes.case(mid, "a"))                # nothing from inside a file is taken
    assert c["said"] == ["[1] Make a button that dictates.", "[2] In Hebrew."]


def test_changed_is_judged_with_the_coarse_clock_of_files(tmp_path):
    import os
    f = tmp_path / "a.txt"; f.write_text("x"); now = time.time()
    os.utime(f, (now - 0.9, now - 0.9))                                   # a disk that keeps whole seconds, or a kernel clock a little behind
    assert "changed while" in eyes.facts(str(f), now, [])[0]
    os.utime(f, (now - 60, now - 60))                                     # really older than the drive
    assert "NOT changed" in eyes.facts(str(f), now, [])[0]


def test_the_price_of_one_look_before(tmp_path, monkeypatch):
    mid = road(tmp_path)
    f = fake(monkeypatch)
    out = eyes.run(["look", mid, "a"])
    assert "would cost about $" in out and f.asked == [] and not any(e["o"]["op"] == "note" for e in board.read(mid))


def test_the_verdict_is_a_note_and_changes_nothing_else(tmp_path, monkeypatch):
    mid = road(tmp_path)
    f = fake(monkeypatch, {"verdict": "miss", "words": "an English typing box, not a Hebrew dictation button", "proof": "no try shown", "missing": ["Hebrew"]})
    before = board.Board(board.read(mid)).places["a"]
    v = eyes.look(mid, "a")
    after = board.Board(board.read(mid))
    assert after.places["a"] == before                                    # it starts nothing, stops nobody
    note = board.read(mid)[-1]
    assert note["by"] == "smart-eyes" and note["o"]["op"] == "note" and note["o"]["look"]["verdict"] == "miss" and "misses" in note["o"]["text"]
    assert v["usd"] > 0 and not v["counted"] and "estimated" in note["o"]["text"]
    asked = f.asked[0][1]["content"]
    assert "[1] Make a button that dictates." in asked and "[2] In Hebrew." in asked and "button.js: there" in asked
    assert eyes.config()["spent"]["looks"] == 1


def test_a_useless_answer_is_asked_again_then_left_in_doubt(tmp_path, monkeypatch):
    mid = road(tmp_path)
    f = fake(monkeypatch, {"op": "place"}, None)
    v = eyes.look(mid, "a")
    assert len(f.asked) == 2 and v["verdict"] == "doubt"


def test_a_model_of_its_own_and_real_counts_when_the_planner_allows(tmp_path, monkeypatch):
    mid = road(tmp_path)
    seen = {}
    def stream(messages, model=None, usage=None, effort=None):
        seen.update(model=model, effort=effort)
        usage.update(prompt_tokens=1000, completion_tokens=100)
        return iter([{"verdict": "pass", "words": "yes", "proof": "the test ran", "missing": []}])
    monkeypatch.setattr(planner, "stream", stream)
    v = eyes.look(mid, "a")
    assert seen["model"] == "claude-opus-5-5" and v["model"] == "claude-opus-5-5" and v["counted"]
    assert v["usd"] == pytest.approx((1000 * 5 + 100 * 25) / 1e6)


def test_soon_after_arriving_once_and_within_the_budget(tmp_path, monkeypatch):
    eyes.run(["on", "--yes"])
    eyes.keep({**eyes.config(), "since": time.time() - 1000})
    mid = road(tmp_path, t=time.time() - 60)
    road(tmp_path, mid="fresh")                                           # just now: the agent may still be writing
    assert eyes.due() == [(mid, "a")]
    fake(monkeypatch, {"verdict": "pass", "words": "ok", "proof": "ok", "missing": []})
    e = eyes.Eyes(); e.tick()
    for _ in range(50):
        if not e.busy:
            break
        time.sleep(0.05)
    assert eyes.due() == []                                               # looked at once
    board.put(mid, "worker", [{"op": "back", "id": "a", "text": "again"}], t=time.time() - 50)
    board.put(mid, "worker", [{"op": "arrive", "id": "a", "text": "fixed, 3 passed"}], t=time.time() - 40)
    assert eyes.due() == [(mid, "a")]                                     # a new arrival is a new look
    eyes.keep({**eyes.config(), "per_day": 0.0})
    e.tick(); assert not e.busy                                           # the day's money is spent: nothing more by itself


def test_the_typical_price_reads_real_maps(tmp_path):
    road(tmp_path)
    t = eyes.typical()
    assert 0 < t["low"] <= t["middle"] <= t["high"] < 0.2 and t["reached_last_day"] == 1


def test_no_agent_turns_it_on_or_pays(tmp_path, monkeypatch):
    mid = road(tmp_path); fake(monkeypatch); monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "S")
    for args in (["on", "--yes"], ["look", mid, "a", "--yes"]):
        with pytest.raises(board.Refused, match="only the person"): eyes.run(args, "smith")
    assert not eyes.config()["on"] and "OFF" in eyes.run(["off"])
