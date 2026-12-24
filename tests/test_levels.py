"""A waypoint that opens into a map of its own (page/levels.js). Needs node."""
from agentwaze import board
from test_page import home, page, pytestmark  # noqa: F401

FILES = ("story.js", "world.js", "worlds.js", "being.js", "signs.js", "live.js", "levels.js")
READ = lambda m: board.read(m)

def test_the_waypoint_knows_how_much_of_its_inside_is_reached():
    board.put("small", "you", [{"op": "said", "text": "Build it."}, {"op": "map", "title": "Inside", "goal": "x"}, *({"op": "place", "id": f"s{i}", "title": f"S{i}", "said": [1]} for i in range(4))]); board.put("small", "ada", [{"op": "drive", "id": "s0", "text": "go"}, {"op": "arrive", "id": "s0", "text": "there"}, {"op": "drive", "id": "s1", "text": "go"}])
    board.put("big", "you", [{"op": "said", "text": "All of it."}, {"op": "place", "id": "a", "title": "Part", "said": [1], "opens": "small"}, {"op": "place", "id": "b", "title": "Other"}]); board.put("big", "you", [{"op": "change", "id": "b", "opens": "nowhere"}])
    got = page("const make = e => { const s = new Live(e.id); s.take(e.rows); return s; }, maps = new Map(IN.maps.map(e => [e.id, make(e)])), g = maps.get('big').graph(1e12).places; return [within(g.get('a'), maps), within(g.get('b'), maps), within(undefined, maps)];",
               FILES, maps=[{"id": m, "rows": READ(m)} for m in ("small", "big")])
    assert got == [{"id": "small", "title": "Inside", "all": 4, "reached": 1, "driving": 1}, None, None]
