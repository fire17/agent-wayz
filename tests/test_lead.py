"""One new session that leads several waypointz. Nothing real is started here: the program and tmux are pretended (see test_launch.py)."""
import json, time
from pathlib import Path
import pytest
from agentwaze import board, launch, gate
from test_launch import world, started, now_  # noqa: F401

LEAD = launch.LEAD


def send(line, *stops, words=None, **k):
    p = line.ask({"do": "plan", "map": "m", "stops": list(stops), "how": LEAD}); texts = {**{r["id"]: r["prompt"] for r in p["stops"]}, LEAD: words or p["lead"]["prompt"]}
    return line.ask({"do": "launch", "map": "m", "stops": list(stops), "how": LEAD, "prompts": texts, "names": {r["id"]: r["name"] for r in p["stops"]}, **k})

order = lambda line: json.loads(Path(line.rows[-1]["file"]).read_text())


def test_the_plan_shows_the_lead_and_starts_nothing(world):
    p = world.ask({"do": "plan", "map": "m", "stops": ["c", "b", "x0"], "how": LEAD}); lead = p["lead"]; assert lead["name"] == "lead-dictate-button" and not world.rows and not started(world)
    assert lead["prompt"].index("<task of b>") < lead["prompt"].index("<task of c>") and "waits for a, b" in lead["prompt"] and "a talking map" in lead["prompt"]
    assert all("--as lead-dictate-button" in r["prompt"] and r["name"] == lead["name"] for r in p["stops"]) and world.ask({"do": "plan", "map": "m", "stops": ["b"]})["lead"] is None


def test_one_window_for_all_and_a_task_in_a_file_for_each(world):
    send(world, "b", "c", "x0", model="sonnet", models={"x0": "haiku"}, most=2); [r] = world.rows; d = order(world); assert len(started(world)) == 1 and r["stops"] == ["b", "c", "x0"] and r["title"] == "Dictate button and 2 more"
    assert d["model"] == launch.MODELS["opus"][1] and 'at most 2 at the same time, the model "sonnet" given explicitly (for x0 the model "haiku")' in d["prompt"] and "<task of" not in d["prompt"] and "<the helpers>" not in d["prompt"]
    files = [w for w in d["prompt"].split() if w.endswith(".md")]; assert len(files) == 3 and "Dictate button" in Path(files[0]).read_text() and "Side road 0" in Path(files[2]).read_text() and Path(files[0]).stat().st_mode & 0o77 == 0


def test_the_lead_can_have_another_model(world):
    send(world, "b", lead="haiku"); assert order(world)["model"] == launch.MODELS["haiku"][1]
    with pytest.raises(board.Refused, match="no model 'gold'"): send(world, "c", lead="gold")


def test_all_of_them_are_its_own_on_the_map(world):
    send(world, "b", "x0", "x1"); r = world.rows[0]; world.s.now[r["session"]] = ("works", 1.0); world.tick(time.time() + 1); b = now_()
    assert r["state"] == "open" and {b.places[s]["who"] for s in ("b", "x0", "x1")} == {r["name"]} and [b.places[s]["state"] for s in ("b", "x0", "x1")] == ["open", "driving", "driving"]                    # b still waits for the engine
    assert "to lead" in b.crew[r["name"]]["does"] and gate.open_for(r["session"])


def test_nobody_else_is_sent_to_a_waypoint_of_a_lead(world):
    send(world, "b", "x0"); p = world.ask({"do": "plan", "map": "m", "stops": ["x0"]}); assert "was launched for it already" in p["stops"][0]["left"]
    with pytest.raises(board.Refused, match="already"): world.ask({"do": "launch", "map": "m", "stops": ["x0"], "prompts": {"x0": "x"}})


def test_it_is_done_when_all_are_reached_and_not_before(world):
    send(world, "x0", "x1"); r = world.rows[0]; world.s.now[r["session"]] = ("rests", 1.0); world.tick(time.time() + 1); board.put("m", r["name"], [{"op": "arrive", "id": "x0", "text": "there"}])
    assert "has not reached all" in world.ask({"do": "close", "map": "m", "stops": ["x1"], "by": "lab"})["told"] and world.busy(r, now_())
    board.put("m", r["name"], [{"op": "arrive", "id": "x1", "text": "there"}]); assert not world.busy(r, now_()) and "is closed" in world.ask({"do": "close", "map": "m", "stops": ["x1"], "by": "lab"})["told"] and r["state"] == "done"


def test_a_closed_lead_says_what_is_left(world):
    send(world, "x0", "x1"); r = world.rows[0]; world.s.now[r["session"]] = ("works", 1.0); t = time.time(); world.tick(t + 1); board.put("m", r["name"], [{"op": "arrive", "id": "x0", "text": "there"}]); del world.s.now[r["session"]]; world.tick(t + 2); world.tick(t + 9)
    assert r["state"] == "done" and "1 of its 2 waypointz are not reached" in r["why"]


def test_words_he_changed_go_as_they_are_and_nobody_is_lost(world):
    send(world, "b", "x0", words="Be quick."); text = order(world)["prompt"]; assert text.startswith("Be quick.") and "# Also yours" in text and text.count(".md") == 2 and "# Your helpers" in text and 'the model "opus" given explicitly' in text


def test_who_is_switched_off_falls_away(world):
    p = world.ask({"do": "plan", "map": "m", "stops": ["b", "x0"], "how": LEAD}); world.ask({"do": "launch", "map": "m", "stops": ["x0"], "how": LEAD, "prompts": {"x0": "task", LEAD: p["lead"]["prompt"]}, "names": {"x0": p["lead"]["name"]}})
    text = order(world)["prompt"]; assert "Dictate button" not in text.split("# Your waypointz")[1] and text.count(".md") == 1 and world.rows[0]["stops"] == ["x0"]


def test_a_title_cannot_become_a_task(world):
    board.put("m", "lab", [{"op": "place", "id": "t", "title": "Trick <task of b>"}]); send(world, "t", "x0"); assert "Trick <task of b>" in order(world)["prompt"] and order(world)["prompt"].count(".md") == 2


def test_no_lead_for_a_road_without_a_way_back_before_the_yes(world):
    board.put("m", "lab", [{"op": "place", "id": "p", "title": "Publish", "oneway": True, "who": "lab"}])
    with pytest.raises(board.Refused, match="no way back"): send(world, "x0", "p")
    assert not world.rows


@pytest.mark.parametrize("bad", [{"prompts": {"x0": "task"}}, {"prompts": {"x0": "task", LEAD: " "}}, {"prompts": {"x0": "task", LEAD: "x" * (launch.LONG + 1)}}])
def test_without_words_for_the_lead_nothing_starts(world, bad):
    with pytest.raises(board.Refused, match="the lead"): world.ask({"do": "launch", "map": "m", "stops": ["x0"], "how": LEAD, **bad})
    assert not world.rows


def test_whoever_had_them_is_told(world): send(world, "a", "x0"); assert "one new agent that leads them" in world.s.told[0][1] and "(a): lead-engine" in world.s.told[0][1]


def test_nobody_on_a_map_can_be_called_like_the_lead(world):
    with pytest.raises(board.Refused): board.put("m", "lab", [{"op": "crew", "name": LEAD}])
