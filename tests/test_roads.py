"""Several roads to one place: the person takes another one, the map draws it, and the agent is told."""
import pytest
from agentwaze import board, guides
from test_page import home, page, pytestmark  # noqa: F401


def road():
    board.put("m", "you", [{"op": "said", "text": "Get me there."}, {"op": "crew", "name": "ada", "session": "S"}, {"op": "place", "id": "a", "title": "Send it", "said": [1], "who": "ada"}, *({"op": "way", "id": i, "for": "a", "title": t, "why": w} for i, t, w in (("w1", "By mail", "quick"), ("w2", "By hand", "sure"), ("w3", "By bird", "nice")))])

def test_only_the_person_takes_a_road():
    road()
    with pytest.raises(board.Refused, match="only the person chooses"): board.put("m", "ada", [{"op": "take", "id": "a", "way": "w2"}])
    with pytest.raises(board.Refused, match="no such road"): board.put("m", "you", [{"op": "take", "id": "a", "way": "w9"}], person=True)
    board.put("m", "ada", [{"op": "place", "id": "b", "title": "B", "road": "w1"}]); assert "road" not in board.Board(board.read("m")).places["b"]                # nor does it slip in with a place
    board.put("m", "you", [{"op": "take", "id": "a", "way": "w2"}], person=True); b = board.Board(board.read("m")); assert [w["id"] for w in b.ways["a"]] == ["w2", "w1", "w3"] and b.places["a"]["road"] == "w2"

def test_the_agent_is_told_the_last_choice_only():
    road(); board.put("m", "you", [{"op": "take", "id": "a", "way": "w3"}, {"op": "take", "id": "a", "way": "w2"}], person=True); ev = board.read("m"); b = board.Board(ev)
    out = guides.decisions("m", b, "ada", [(e, None) for e in ev if e["o"]["op"] == "take"]); assert len(out) == 1 and "By hand" in out[0] and "Switch to it now" in out[0]

def test_a_new_agent_learns_the_road():
    from agentwaze import launch
    road(); ev = board.read("m"); assert "chose this road" not in launch.prompt(board.Board(ev), ev, "a", mid="m"); board.put("m", "you", [{"op": "take", "id": "a", "way": "w2"}], person=True); ev = board.read("m"); t = launch.prompt(board.Board(ev), ev, "a", mid="m"); assert "chose this road" in t and "By hand" in t

def test_not_after_it_is_reached():
    road(); board.put("m", "ada", [{"op": "drive", "id": "a", "text": "go"}, {"op": "arrive", "id": "a", "text": "there"}])
    with pytest.raises(board.Refused, match="reached already"): board.put("m", "you", [{"op": "take", "id": "a", "way": "w2"}], person=True)

def test_the_page_draws_the_one_that_is_taken():
    road(); board.put("m", "you", [{"op": "take", "id": "a", "way": "w2"}], person=True)
    assert page("const s = new Live('m'); s.take(IN.events); const now = s.graph(1e12).ways.get('a').map(w => w.id); return now;", events=board.read("m")) == ["w2", "w1", "w3"]
