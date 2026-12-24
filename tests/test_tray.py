"""At hand (agentwaze/tray.py): what the road before left behind."""
import json, time
from datetime import datetime, timezone
import pytest
from agentwaze import board, crew, tray

SID = "11111111-2222-3333-4444-555555555555"


@pytest.fixture
def road(tmp_path, monkeypatch):
    monkeypatch.setattr(board, "HOME", tmp_path / "waze"); (tmp_path / "waze").mkdir(); monkeypatch.setattr(crew, "HOME", tmp_path / "claude"); p = tmp_path / "claude/projects/x"; p.mkdir(parents=True)
    work = tmp_path / "proj"; (work / ".git").mkdir(parents=True); (work / "tests").mkdir(); (work / "README.md").write_text("x"); (work / "a.py").write_text("SECRET"); (work / "b.py").write_text("y"); monkeypatch.setattr(tray, "OFF", ("/node_modules/",)); t = time.time() - 1000
    at = lambda s: datetime.fromtimestamp(t + s, timezone.utc).isoformat().replace("+00:00", "Z"); row = lambda s, name, tool="Edit": json.dumps({"timestamp": at(s), "message": {"content": [{"type": "tool_use", "name": tool, "input": {"file_path": str(work / name), "new_string": "SECRET"}}]}})
    (p / f"{SID}.jsonl").write_text("\n".join([row(20, "a.py"), row(30, "a.py"), row(40, "b.py", "Write"), row(50, "gone.py"), row(60, "b.py", "Read"), row(700, "README.md"), "{half a line \"file_path\" \"tool_use\""]))
    board.put("m", "you", [{"op": "said", "text": "Go."}, {"op": "crew", "name": "ada", "session": SID}, {"op": "place", "id": "s", "title": "S", "who": "ada"}, {"op": "place", "id": "z", "title": "Z", "after": ["s"]}], t=t); board.put("m", "ada", [{"op": "drive", "id": "s", "text": "go"}], t=t + 10); board.put("m", "ada", [{"op": "arrive", "id": "s", "text": "there"}], t=t + 100); return work

def test_the_files_of_that_road_and_no_others(road):
    text = tray.told("m", ["s"]); assert text.index("a.py") < text.index("b.py") and "gone.py" not in text and "README.md, last" not in text and f"The project: {road}, described in README.md, tests in tests/" in text

def test_nothing_out_of_the_files(road): assert "SECRET" not in tray.told("m", ["s"])

def test_no_road_no_tray(road): assert tray.told("m", ["z"]) == "" and tray.told("m", []) == "" and tray.changed("../../etc/passwd") == []
