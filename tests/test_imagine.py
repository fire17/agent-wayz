"""The imagined drive on a live map: from where things stand, to where it would really stop (page/imagine.js). Needs node."""
import pytest
from agentwaze import board
from test_page import home, page, pytestmark  # noqa: F401

FILES = ("story.js", "world.js", "worlds.js", "being.js", "signs.js", "live.js", "imagine.js")
LOOK = "const s = new Live('m'); s.take(IN.events); s.dream(s.now() + 5); const m = s.imagine; return { left: m.left, reach: m.reach, walls: m.walls.map(w => [w.id, w.why]), nobody: m.nobody, wide: m.plan.wide, start: Object.fromEntries([...m.plan.times].map(([k, r]) => [k, r.s])), says: dreamSays(m).join(' ') };"


def draw(*more, person=()):
    board.put("m", "you", [{"op": "said", "text": "Build it. Send it."}, *({"op": "place", "id": i, "title": i.upper(), "said": [1], "who": w, "after": a, "size": 2, **k} for i, w, a, k in (("a", "ada", [], {}), ("b", "ada", ["a"], {}), ("c", "", ["a"], {}), ("d", "ada", ["b", "c"], {"oneway": True, "oneway_why": "it is sent"}), ("e", "ada", ["d"], {}), ("f", "you", ["b"], {})))], person=True)
    board.put("m", "ada", list(more)); board.put("m", "you", list(person), person=True) if person else None
    return page(LOOK, FILES, events=board.read("m"))

def test_it_begins_where_things_stand():
    m = draw({"op": "drive", "id": "a", "text": "go"}, {"op": "arrive", "id": "a", "text": "there"}); assert m["left"] == 5 and m["start"]["b"] == m["start"]["c"] < .01 and m["wide"] == 2 and m["nobody"] == 1

def test_it_stops_where_it_would_stop():
    m = draw(); assert m["reach"] == 3 and m["walls"] == [["d", "gate"], ["f", "yours"]] and "e" not in m["start"] and "waits for your yes" in m["says"] and "3 of 6 waypointz" in m["says"]

def test_a_yes_opens_it(): m = draw(person=[{"op": "yes", "id": "d"}]); assert m["reach"] == 5 and [w[0] for w in m["walls"]] == ["f"]

def test_a_closed_road_and_a_no():
    assert draw({"op": "block", "id": "b", "text": "no key"})["walls"] == [["b", "closed"]]                       # d and f lie behind it, so they are not what holds it up
    assert ["d", "refused"] in draw(person=[{"op": "back", "id": "b", "text": "open"}, {"op": "no", "id": "d", "text": "not this"}])["walls"]
