"""What stops took, the rules that propose a cheaper way, and a trial with a pretended model. All rows here are invented; nothing real is read and no model is called."""
import json, random, re, shutil, subprocess, time
from pathlib import Path
import pytest
from agentwaze import board, costs, watch

SECRET = "SECRET-4711"
SID, OTHER = "00000000-aaaa-bbbb-cccc-000000000001", "00000000-aaaa-bbbb-cccc-000000000002"
OPUS, SONNET, HAIKU = "claude-opus-5-6", "claude-sonnet-5-6", "claude-haiku-5-5"
iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(t)) + f".{int(t % 1 * 1000):03d}Z"
T = 1_798_000_000.0                                                     # when the invented evening begins


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(board, "HOME", tmp_path / "waze"); monkeypatch.setattr(costs, "RUNNER", None); return tmp_path


class World:
    """A map, a session, and a clock that stands where it is put."""
    def __init__(self, tmp):
        self.root, self.now, self.n = tmp / "projects", T, 0
        self.file(SID).parent.mkdir(parents=True); self.file(SID).write_text(json.dumps({"type": "mode"}) + "\n")
    def file(self, sid, helper="", run=""):
        f = self.root / "-x" / f"{sid}.jsonl"
        return f if not helper else f.with_suffix("") / "subagents" / (f"workflows/{run}" if run else "") / f"agent-{helper}.jsonl"
    def add(self, f, *rows):
        f.parent.mkdir(parents=True, exist_ok=True)
        with open(f, "a") as fh:
            for d in rows: fh.write(json.dumps(d) + "\n")
    def told(self, t, text="go", helper="", run="", sid=SID): self.add(self.file(sid, helper, run), {"type": "user", "isSidechain": bool(helper), "timestamp": iso(T + t), "message": {"content": text + SECRET}})
    def says(self, t, out=1000, new=0, again=0, hour=0, model=OPUS, effort="high", stop="tool_use", helper="", run="", sid=SID, mid="", blocks=(), rows=1):
        """One answer, written down in `rows` rows as real records do, each with the whole usage."""
        self.n += 1
        usage = {"input_tokens": 0, "cache_creation_input_tokens": new + hour, "cache_read_input_tokens": again, "output_tokens": out, "cache_creation": {"ephemeral_5m_input_tokens": new, "ephemeral_1h_input_tokens": hour}}
        for _ in range(rows): self.add(self.file(sid, helper, run), {"type": "assistant", "isSidechain": bool(helper), "timestamp": iso(T + t), "effort": effort, "message": {"id": mid or f"m{self.n}", "model": model, "stop_reason": stop, "usage": usage, "content": [{"type": "text", "text": SECRET}, *blocks]}})
    def map(self, t, *ops, by="a", mid="m"): board.put(mid, by, list(ops), t=T + t)
    def begin(self, *places, mid="m", crew=(("a", SID),)):
        self.map(0, {"op": "said", "text": "Build it.", "who": "you"}, *[{"op": "crew", "name": n, "session": s} for n, s in crew], *[{"op": "place", "said": [1], "who": "a", "kind": "build", "size": 2, "title": p["id"], "do": f"Make {p['id']}", **p} for p in places], by="you", mid=mid)
    def costs(self): return costs.Costs(watch.Watch(self.root), lambda: self.now)
    def look(self, c=None, mid="m"):
        c = c or self.costs(); code, d = c.answer("/costs", {"map": mid}); assert code == 200, d; return d, {s["id"]: s for s in d["stops"]}

@pytest.fixture
def w(tmp_path): return World(tmp_path)

go = lambda i, op="drive", **k: {"op": op, "id": i, "text": "x", **k}


# ── what a stop took ────────────────────────────────────────────────────────

def test_a_message_counts_once_and_at_the_right_price(w):
    w.begin({"id": "p"}); w.map(10, go("p")); w.told(11); w.says(21, out=1000, new=10_000, hour=20_000, again=500_000, rows=4); w.map(30, go("p", "arrive"))
    d, s = w.look(); p = s["p"]
    assert (p["fresh"], p["read"], p["written"], p["answers"]) == (30_000, 500_000, 1000, 1) and p["guess"] == 0
    assert p["money"] == pytest.approx((10_000 * 5 + 20_000 * 8 + 500_000 * .2 + 1000 * 20) / 1e6, abs=1e-4) == d["total"]["money"] and sum(p["parts"]) == pytest.approx(p["money"], abs=1e-3)
    assert (p["step"], p["effort"], p["held"], p["work"]) == ("opus", "high", True, 10)

def test_rests_are_not_driven_time_but_a_command_is(w):
    w.begin({"id": "p"}); w.map(5, go("p")); w.told(10); w.says(20); w.told(320); w.says(330, stop="end_turn")      # a command of five minutes is work
    w.told(5000); w.says(5030); w.told(9000); w.says(9010, stop="end_turn"); w.map(9020, go("p", "arrive"))         # an hour of rest is not, and neither is a silence longer than any command
    p = w.look()[1]["p"]; assert p["work"] == p["road"] == 320 + 30 + 10

def test_two_stops_at_once_are_shared_out_openly(w):
    w.begin({"id": "p", "size": 1}, {"id": "q", "size": 3}, {"id": "r"}); w.map(5, go("p"), go("q")); w.told(10); w.says(20, out=4000); w.map(30, go("p", "arrive"), go("q", "arrive"))
    w.map(40, go("r")); w.says(50, out=1000); w.map(60, go("r", "arrive")); w.says(70, out=500)
    d, s = w.look(); assert (s["p"]["written"], s["q"]["written"], s["r"]["written"]) == (1000, 3000, 1000) and (s["p"]["guess"], s["r"]["guess"]) == (1, 0)
    assert d["between"]["written"] == 500 and d["total"]["written"] == 5500                                             # and nothing is lost or counted twice

def test_who_only_waits_pays_nothing_for_that_stop(w):
    w.begin({"id": "p"}, {"id": "q"}); w.map(5, go("p"), go("q")); w.map(8, go("q", "wait")); w.told(10); w.says(20); d, s = w.look(); assert s["p"]["written"] == 1000 and s["q"]["written"] == 0

def test_a_stop_that_nobody_said_was_on_the_road_came_along_with_the_others(w):
    w.begin({"id": "p"}, {"id": "q"}); w.map(10, go("p")); w.told(11); w.says(30); w.map(40, go("p", "arrive"), go("q", "arrive")); s = w.look()[1]; assert s["p"]["written"] == s["q"]["written"] == 500 and s["q"]["guess"] == 1 and s["q"]["tries"] == 1

def test_helpers_work_for_the_stops_their_sender_set_off_to(w):
    w.begin({"id": "p"}, {"id": "q"}, {"id": "r"}); w.map(5, go("r")); w.told(10); w.says(20, blocks=[{"type": "tool_use", "id": "toolu_1", "name": "Agent", "input": {"prompt": SECRET}}])
    w.told(-900, helper="h1"); w.told(21, helper="h1"); w.map(30, go("p"), go("q")); w.map(31, go("p", "wait"), go("q", "wait"))      # its record can begin with rows that are much older than itself
    w.says(60, out=600, helper="h1", model=SONNET, blocks=[{"type": "tool_use", "id": "toolu_2", "name": "Agent", "input": {}}]); w.told(61, helper="h2")
    f = w.file(SID, "h2").with_suffix("").with_suffix(".meta.json"); f.write_text(json.dumps({"toolUseId": "toolu_2"})); w.says(400, out=200, helper="h2", model=HAIKU)                # sent by the helper: for the same stops
    w.told(25, helper="w1", run="wf_1"); w.says(70, out=80, helper="w1", run="wf_1"); w.told(3000, helper="w2", run="wf_1"); w.says(3010, out=80, helper="w2", run="wf_1")              # a later one of the same workflow belongs to it too
    d, s = w.look(); assert s["p"]["written"] == s["q"]["written"] == 300 + 100 + 40 + 40 and s["p"]["helpers"] == 4 and s["r"]["written"] == 1000 and s["r"]["helpers"] == 0
    assert d["agents"][0]["helped"] > 0 and s["p"]["work"] == round((30 + 339 + 40 + 10) / 2) and s["p"]["road"] == 370 + 10       # shares of the work add up; on the road, what is side by side counts once

def test_a_helper_whose_stops_are_named_later_is_not_counted_twice(w):
    w.begin({"id": "r"}, {"id": "p"}); w.map(5, go("r")); w.told(6); w.told(21, helper="h1"); w.says(24, out=600, helper="h1"); w.now = T + 25; c = w.costs(); assert w.look(c)[1]["r"]["written"] == 600
    w.map(26, go("p")); w.says(60, out=100, helper="h1"); w.now = T + 61; d, s = w.look(c); assert d["total"]["written"] == 700 and s["r"]["written"] == 0

def test_an_agent_that_is_done_here_and_does_something_else_does_not_count(w):
    w.begin({"id": "p"}); w.map(5, go("p")); w.told(6); w.says(10); w.map(12, go("p", "arrive")); w.says(3000, out=9999); assert w.look()[0]["total"]["written"] == 1000

def test_one_session_on_two_maps_is_not_counted_twice(w):
    w.begin({"id": "p"}); w.begin({"id": "z"}, mid="n"); w.map(5, go("z"), mid="n"); w.told(6); w.says(10, out=700); assert w.look()[0]["total"]["written"] == 0 and w.look(mid="n")[0]["total"]["written"] == 700

def test_long_prompts_of_haiku_and_models_without_a_price(w):
    w.begin({"id": "p"}, {"id": "q"}); w.map(5, go("p")); w.told(6); w.says(10, out=1000, again=90_000, model=HAIKU); w.says(11, out=1000, again=110_000, model=HAIKU + "[1m]"); w.map(12, go("p", "arrive"), go("q")); w.says(20, out=100, model="gpt-6.2-astra")
    d, s = w.look(); assert s["p"]["money"] == pytest.approx((90_000 * .01 + 1000 * .5 + 110_000 * .05 + 1000 * 2.5) / 1e6, abs=1e-4) and d["total"]["unpriced"] == 100 and s["q"]["money"] == 0

def test_prices_can_be_replaced_by_a_file_and_say_where_they_are_from(w):
    assert costs.PRICES["source"].startswith("https://") and re.fullmatch(r"\d{4}-\d\d-\d\d", costs.PRICES["date"]) and all(len(m["price"]) == 5 for m in costs.PRICES["models"].values())
    board.folder(); (board.HOME / "prices.json").write_text(json.dumps({"date": "2027-01-01", "models": {OPUS: {"price": [1, 1, 1, 1, 1]}}})); assert costs.money([0, 0, 0, 0, 1e6], OPUS) == 1 and costs.money([0, 0, 0, 0, 1e6], SONNET) == 10 and costs.prices()["date"] == "2027-01-01"


# ── whether it held ─────────────────────────────────────────────────────────

def test_held_opened_again_or_repaired(w):
    w.begin(*({"id": i} for i in "pqrs")); w.told(1)
    for i in "pqrs": w.map(10, go(i)); w.map(20, go(i, "arrive"))
    w.map(25, go("p", "arrive")); w.map(30, go("q", "back")); w.map(40, go("r")); w.says(45); w.map(50, go("r", "arrive")); w.map(60, {"op": "place", "id": "f", "title": "Fix the crash", "after": ["s"], "said": [1], "who": "a"})
    s = w.look()[1]; assert [s[i]["held"] for i in "pqrs"] == [True, False, False, False] and s["r"]["tries"] == 2 and s["r"]["again"] == 5       # said once more is not opened again; how long the second time took is kept apart

def test_kinds_in_two_languages():
    k = lambda title, kind="build", do="": costs.kind_of({"title": title, "kind": kind, "do": do})
    assert [k("Dictate button"), k("Open each phase"), k("Wake a sleeper"), k("Matrix theme"), k("Runnable engine"), k("Fix the crash")] == ["page", "page", "agents", "look", "engine", "repair"]
    assert [k("The page", "check"), k("Anything", "think"), k("Send it", "act"), k("כפתור במסך"), k("לתקן את השרת"), k("צבעים וציור")] == ["check", "think", "act", "page", "repair", "look"]
    assert k("A letter", "") and k("כתיבת מאמר", "") == "write" and costs.has("restore", ["rest"]) == 1 and costs.has("forest", ["rest"]) == 0


# ── the memory ──────────────────────────────────────────────────────────────

def test_the_memory_is_small_grows_by_what_is_new_and_holds_no_words(w):
    w.begin({"id": "p", "title": "A title " + SECRET, "do": SECRET}); w.map(5, go("p", text=SECRET)); w.told(6)
    for i in range(300): w.says(10 + i, out=10, blocks=[{"type": "tool_use", "id": f"t{i}", "name": "Edit", "input": {"file_path": f"/x/{SECRET}.py", "description": SECRET}}])
    c = w.costs(); w.look(c); f = board.HOME / "roads.json"; text = f.read_text(); assert SECRET not in text and "title" not in text and f.stat().st_mode & 0o777 == 0o600 and len(text) < 3000
    at = json.loads(text)["records"][SID]["at"]; again = w.costs(); assert w.look(again)[1]["p"]["written"] == 3000 and again.records[SID].at == at == w.file(SID).stat().st_size
    w.says(400, out=7); assert w.look(w.costs())[1]["p"]["written"] == 3007                                              # a new start goes on where the last one stopped

def test_half_a_line_and_half_a_message_wait_for_the_rest(w):
    w.begin({"id": "p"}); w.map(5, go("p")); w.told(6); w.says(10, out=50, mid="one"); f = w.file(SID); whole = f.read_bytes(); w.says(11, out=90, mid="one"); full = f.read_bytes()
    f.write_bytes(full[:len(whole) + 40]); assert w.look(w.costs())[1]["p"]["written"] == 50
    f.write_bytes(full); assert w.look(w.costs())[1]["p"]["written"] == 90                                                # the last row of a message is the true one

def test_a_settled_map_keeps_its_figures_when_the_records_are_gone(w):
    w.begin({"id": "p"}); w.map(5, go("p")); w.told(6); w.says(10); w.map(20, go("p", "arrive")); c = w.costs(); before = w.look(c)[0]["total"]; w.now = T + 3 * 86400; w.look(c); w.file(SID).unlink()
    c = w.costs(); d, s = w.look(c); assert d["total"]["money"] == before["money"] and s["p"]["held"] and not json.loads((board.HOME / "roads.json").read_text())["records"]
    w.map(3 * 86400, go("p", "back")); d, s = w.look(c); assert d["total"]["money"] == before["money"] and s["p"]["held"] is False            # and when it goes on after all, they are still there

def test_on_a_live_map_what_was_read_stays_when_a_file_goes(w):
    w.begin({"id": "p"}); w.map(5, go("p")); w.told(6); w.says(10); w.told(11, helper="h"); w.says(20, helper="h"); w.look(w.costs()); w.file(SID, "h").unlink(); assert w.look(w.costs())[1]["p"]["written"] == 2000

def test_a_past_that_is_written_afterwards_is_told_apart_anew(w):
    w.begin({"id": "p"}, {"id": "q"}); w.map(5, go("p")); w.told(6); w.says(100, out=100); w.says(200, out=100); w.now = T + 300; c = w.costs(); assert w.look(c)[1]["p"]["written"] == 200
    w.map(150, go("p", "arrive"), go("q")); s = w.look(c)[1]; assert s["p"]["written"] == s["q"]["written"] == 100

def test_an_unknown_map_and_an_empty_one(w):
    assert w.costs().answer("/costs", {"map": "nope"})[0] == 404 and w.costs().answer("/costs", {"map": "../x"})[0] == 404
    w.begin({"id": "p"}, crew=()); d, s = w.look(); assert d["stops"] == [] and d["total"]["money"] == 0 and d["proposals"] == [] and d["ways"]["unknown"] == ["p"]


# ── the rules ───────────────────────────────────────────────────────────────

def road(kind="page", model=OPUS, effort="high", held=True, out=50_000, guess=0.0, work=60, at=T): return {"kind": kind, "size": 2, "from": at, "reached": at + 60, "by": {f"{model}|{effort}|0": [0, 0, 0, 0, out, 3]}, "road": 60, "again": 0, "work": work, "helpers": 0, "guess": guess, "tries": 1, "opened": 0 if held else 1, "held": held}
def roads(*rows): return {f"m/s{i}": r for i, r in enumerate(rows)}
offer = lambda *rows, **k: costs.proposals(roads(*rows), k.pop("trials", []), **k)

def test_a_step_down_needs_enough_that_held():
    assert offer(road(), road()) == [] and offer(road(), road(), road(held=False)) == [] and offer(road(), road(), road(held=None)) == []
    p, = offer(road(), road(), road(), road(), ahead={"page": 5}); assert (p["rule"], p["to"], p["less"], p["n"], p["sure"], p["ahead"]) == ("down", {"step": "sonnet", "effort": "high"}, .5, 4, 1, 5) and p["saves"] == pytest.approx(2.5)
    assert p["says"] == '"What one sees and clicks" held 4 of 4 times with Opus with high effort: try Sonnet with high effort, about 50% less if it needs as many tokens'

def test_how_sure_depends_on_how_many_and_how_exact(): assert [costs.sure(n, g) for n, g in ((3, 0), (5, 0), (8, 0), (8, .9), (3, .9))] == [1, 2, 3, 2, 1]

def test_twice_wrong_is_one_step_up_and_a_step_that_failed_is_not_proposed_again():
    bad = [road(model=HAIKU, held=False)] * 2; up, = offer(*bad); assert (up["rule"], up["to"]["step"], up["wrong"], up["n"]) == ("up", "sonnet", 2, 2) and up["less"] < 0 and "went wrong 2 of 2 times with Haiku" in up["says"]
    both = offer(*bad, *[road(model=SONNET)] * 3); assert [p["rule"] for p in both] == ["up", "down"] and both[1]["to"] == {"step": "sonnet", "effort": "medium"} and both[1]["less"] is None     # below Sonnet it failed: less effort instead, and nobody claims how much that saves
    assert offer(*[road(model=OPUS, effort="max", held=False)] * 3) == [] and "fable" not in json.dumps(offer(*[road(model=OPUS, held=False)] * 3))                                                       # Fable is only for the person to ask for

def test_too_little_to_gain_is_not_worth_a_word(): assert offer(*[road(out=500)] * 6) == []

def test_errands_never_get_a_trial(w):
    p, = offer(*[road(kind="act")] * 3); assert p["trial"] is False
    with pytest.raises(board.Refused, match="something real"): costs.trial("act", roads(*[road(kind="act")] * 3), [], {})

def test_a_full_memory_is_named_with_what_it_takes():
    beside = {"agents": {"a": {"own": {f"{OPUS}|high|0": [0, 0, 40_000, 40_000_000, 20_000, 50]}, "helpers": {}}, "b": {"own": {f"{OPUS}|high|0": [0, 0, 40_000, 2_000_000, 20_000, 50]}, "helpers": {}}}}
    p, = costs.proposals({}, [], beside); assert p["who"] == "a" and p["carried"] == 800_800 and p["saves"] == pytest.approx(8 * (1 - 200_000 / 800_800), abs=.01) and p["trial"] is False

def test_three_ways_with_totals_and_what_is_not_known(w):
    w.begin({"id": "p", "title": "A button"}, {"id": "q", "title": "A card", "after": ["p"]}, {"id": "r", "title": "A server"}, {"id": "y", "title": "Yours", "who": "you"}); R = costs.Rides(board.read("m"))
    known = roads(*[road(work=100, out=100_000)] * 3, *[road(effort="xhigh", work=40, out=200_000)] * 2); W = costs.ways(R, known, [])
    assert W["unknown"] == ["r"] and W["yours"] == ["y"] and [W[k]["money"] for k in ("cheapest", "quickest", "best")] == [2.0, 8.0, 8.0] and W["cheapest"]["untried"] == 2 and W["cheapest"]["time"] is None and W["quickest"]["time"] == 80 and W["best"]["stops"][0]["effort"] == "xhigh"

def test_what_a_trial_proved_makes_the_way_cheaper_and_what_it_failed_is_no_alarm(w):
    w.begin({"id": "p", "title": "A button"}); R = costs.Rides(board.read("m")); known = roads(*[road(out=100_000)] * 3); trials = [{"kind": "page", "steps": [{"step": "sonnet", "effort": "high", "cases": 3, "held": 3}, {"step": "haiku", "effort": "high", "cases": 3, "held": 0}]}]
    W = costs.ways(R, known, trials); assert W["cheapest"]["money"] == 1.0 and W["cheapest"]["untried"] == 0 and W["cheapest"]["time"] is None and W["quickest"]["money"] == W["best"]["money"] == 2.0
    p, = offer(*[road(out=100_000)] * 3, trials=trials); assert p["rule"] == "down" and p["to"] == {"step": "sonnet", "effort": "medium"}
    k = {g["step"]: g for g in costs.rungs("page", known, trials)}; assert k["sonnet"]["money"] == 1.0 and k["sonnet"]["reckoned"] and k["haiku"]["money"] == .05 and k["opus"]["money"] == 2.0 and "reckoned" not in k["opus"]


# ── a trial ─────────────────────────────────────────────────────────────────

class Pretend(costs.Runner):
    """A model that is none: it says who it is, on purpose, and holds or fails as it is told."""
    def __init__(self, fails=(), odd=(), eats=10): self.fails, self.odd, self.eats, self.drove, self.asked, self.places = fails, odd, eats, [], [], []
    def drive(self, case, driver, folder, most):
        self.may = most; assert folder.is_dir() and not list(folder.iterdir()) and driver["step"] not in str(folder); (folder / "work.txt").write_text("x"); self.places.append(folder); self.drove.append((case["id"], driver["step"]))
        good = case["id"] not in self.odd if driver["step"] == "opus" else driver["step"] not in self.fails; return {"result": f"I am Claude {driver['step'].capitalize()} 5.6 ({driver['model']}): {'good' if good else 'poor'}", "tokens": [0, 0, 0, 0, self.eats if self.eats is not None else int(most / costs.money([0, 0, 0, 0, 1], driver["model"]))], "seconds": 2}
    def judge(self, question, driver, most): self.asked.append(question); return {"holds": {k: "good" in v for k, v in question["results"].items()}, "tokens": [0, 0, 0, 0, 10]}

@pytest.fixture
def ready(w):
    w.begin(*({"id": i, "title": f"Button {i}", "done": f"{i} can be clicked"} for i in "pqrs"), {"id": "o", "title": "Button o", "oneway": True, "oneway_why": "it is sent"}); w.told(1)
    for n, i in enumerate("pqrs"): w.map(10 + 20 * n, go(i)); w.says(15 + 20 * n, out=20_000 + n); w.map(20 + 20 * n, go(i, "arrive"))
    c = w.costs(); w.look(c); return c

def described(c): code, t = c.answer("/costs/trial", {"kind": "page"}); assert code == 200, t; return t

def test_a_trial_is_described_completely_and_does_not_start_by_itself(ready):
    t = described(ready); assert [x["id"] for x in t["cases"]] == ["p", "q", "r"] and t["cases"][0]["done"] == "p can be clicked" and t["first"]["model"] == OPUS and [s["model"] for s in t["steps"]] == [SONNET, HAIKU] and t["judge"]["model"] == OPUS
    assert t["most"] == pytest.approx(sum(x["most"] for x in t["tries"]) + t["looks"], abs=.01) and len(t["tries"]) == 9 and t["expect"] < t["most"] and t["can"] is False and t["state"] == "prepared" and t["where"].startswith(str(board.HOME))
    assert not (board.HOME / "trials").exists() and ready.data["trials"] == []

def test_a_trial_is_not_reckoned_with_the_memory_of_the_first_driver(): assert costs.fresh({"x|high|0": [1, 2, 3, 9_000_000, 5, 10]}) == {"x|high|0": [1, 2, 3, 2_000_000, 5, 10]}

def test_down_until_it_fails_then_one_step_back_up(ready):
    r = Pretend(fails=("haiku",)); out = costs.walk(described(ready), r, dice=random.Random(1)); assert out["state"] == "done" and out["settled"] == {"step": "sonnet", "effort": "high"} and [(s["step"], s["held"], s["cases"]) for s in out["steps"]] == [("sonnet", 3, 3), ("haiku", 0, 3)]
    assert sum(who == "opus" for _, who in r.drove) == 3 and out["spent"] > 0 and not any(f.exists() for f in r.places) and "good" not in json.dumps(out)      # the proven one drives each case once; only verdicts stay

def test_it_stops_at_the_first_step_that_fails(ready): r = Pretend(fails=("sonnet", "haiku")); out = costs.walk(described(ready), r); assert out["settled"]["step"] == "opus" and "haiku" not in {who for _, who in r.drove}

def test_the_judge_does_not_learn_who_did_what(ready):
    r = Pretend(); costs.walk(described(ready), r, dice=random.Random(3)); seen = json.dumps(r.asked); assert not re.search("(?i)claude|opus|sonnet|haiku|anthropic", seen) and all(set(q["results"]) == {"A", "B"} and list(q) == ["task", "done", "results"] for q in r.asked)
    first = set()
    for i in range(12):
        r = Pretend(fails=("sonnet",)); costs.walk(described(ready), r, dice=random.Random(i)); first |= {"good" in q["results"]["A"] for q in r.asked}
    assert first == {True, False}                                                                                        # sometimes the proven one is A, sometimes B

def test_a_case_that_even_the_proven_one_fails_tells_nothing(ready): out = costs.walk(described(ready), Pretend(odd=("p",))); assert [s["cases"] for s in out["steps"]] == [2, 2] and out["settled"]["step"] == "haiku"

def test_it_never_takes_more_than_was_agreed_and_leaves_nothing_behind(ready):
    t = described(ready); out = costs.walk(t, Pretend(eats=None)); assert out["state"] == "done" and out["settled"]["step"] == "haiku" and .5 * t["most"] < out["spent"] <= t["most"]       # who takes all it may still comes to the end
    r = Pretend(eats=10 ** 6); out = costs.walk(t, r); assert out["state"] == "stopped" and "more than it may" in out["why"] and len(r.drove) == 1 and not any(f.exists() for f in r.places)      # and who takes more is stopped at once
    class Falls(Pretend):
        def drive(self, *a): raise OSError("no line")
    out = costs.walk(t, Falls()); assert out["state"] == "failed" and "no line" in out["why"] and out["steps"] == [] and list((board.HOME / "trials").glob("*")) == []

def test_only_the_click_starts_it_and_only_for_what_was_shown(ready, monkeypatch):
    t = described(ready); ask = {"map": "m", "kind": "page", "most": t["most"]}
    with pytest.raises(board.Refused, match="no runner"): ready.do("/costs/start", ask)
    monkeypatch.setattr(costs, "RUNNER", Pretend(fails=("haiku",))); assert described(ready)["can"]
    with pytest.raises(board.Refused, match="has changed"): ready.do("/costs/start", {**ask, "most": .01})
    ready.do("/costs/start", ask)
    for _ in range(100):
        if ready.data["trials"]: break
        time.sleep(.02)
    code, d = ready.answer("/costs", {"map": "m"}); k = next(k for k in d["kinds"] if k["id"] == "page"); assert k["low"] == {"step": "sonnet", "effort": "high"} and k["next"] == {"step": "sonnet", "effort": "medium"} and d["trials"][0]["settled"]["step"] == "sonnet" and d["running"] is None
    assert SECRET not in (board.HOME / "roads.json").read_text() and "Button" not in (board.HOME / "roads.json").read_text()

def test_not_now_rests_until_there_is_more_to_say(ready):
    d = ready.answer("/costs", {"map": "m"})[1]; pid = d["proposals"][0]["id"]; ready.do("/costs/later", {"map": "m", "id": pid}); assert ready.answer("/costs", {"map": "m"})[1]["proposals"] == []
    ready.clock = lambda: T + 8 * 86400; assert [p["id"] for p in ready.answer("/costs", {"map": "m"})[1]["proposals"]] == [pid]
    with pytest.raises(board.Refused): ready.do("/costs/later", {"map": "m", "id": "nothing"})

def test_an_agent_can_read_it_but_not_start_it(ready): text = costs.report("m", ready); assert "try Sonnet" in text and "a measure, not a bill" in text and not hasattr(board, "start") and "costs" not in (Path(costs.__file__).with_name("cli.py")).read_text()


# ── the page ────────────────────────────────────────────────────────────────

node = shutil.which("node"); JS = Path(costs.__file__).parent / "page" / "costs.js"

@pytest.mark.skipif(not node, reason="node is not here")
def test_the_road_is_as_wide_as_what_was_spent_and_both_languages_say_everything():
    code = "globalThis.window = globalThis; globalThis.addEventListener = () => {}; globalThis.setInterval = () => {};\n" + JS.read_text() + """
    const stops = Array.from({ length: 47 }, (_, i) => ({ id: 's' + i, title: i % 9 ? 'A stop' : 'A stop with a really long name', money: i === 20 ? 12 : i % 5 }));
    const L = openCosts.lay(stops, 900), M = openCosts.lay(stops, 900, true), same = (a, b) => typeof a === typeof b && (typeof a !== 'object' || Object.keys(a).sort().join() === Object.keys(b).sort().join() && Object.keys(a).every(k => same(a[k], b[k])));
    console.log(JSON.stringify({ wide: L.spots.map(p => p.w), inside: [...L.spots, ...M.spots].every(p => p.x >= 0 && p.x <= 900 && p.y >= 0 && p.y <= L.height && isFinite(p.a)), mirrored: L.spots.every((p, i) => Math.abs(p.x + M.spots[i].x - 900) < .01), rows: L.rows, named: L.named.map(n => n.i), whole: L.parts.every(p => /^M[-\\d. L]+Z$/.test(p.d)), one: openCosts.lay([stops[1]], 400).parts.length, none: openCosts.lay([], 400).spots.length, words: same(openCosts.words.EN, openCosts.words.HE) }));"""
    r = subprocess.run([node, "-e", code], capture_output=True, text=True, timeout=30); assert not r.returncode, r.stderr[-1500:]; got = json.loads(r.stdout)
    assert got["inside"] and got["mirrored"] and got["whole"] and got["words"] and got["rows"] == 4 and got["one"] == 1 and got["none"] == 0 and 20 in got["named"]
    assert max(got["wide"]) == got["wide"][20] == 40 and got["wide"][0] == 3 and got["wide"][4] == pytest.approx(40 * 4 / 12)      # twice the money is twice the width
