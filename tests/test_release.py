"""A new version goes in safely, or not at all (tools/release.py). No server and no browser is started here."""
import importlib.util, json
from pathlib import Path
import pytest

spec = importlib.util.spec_from_file_location("release", Path(__file__).parents[1] / "tools" / "release.py"); release = importlib.util.module_from_spec(spec); spec.loader.exec_module(release)


@pytest.fixture
def two(tmp_path, monkeypatch):
    live, new, home = tmp_path / "live", tmp_path / "new", tmp_path / "home"
    for d, v in ((live, "old"), (new, "new")): (d / "agentwaze/page").mkdir(parents=True); (d / "docs").mkdir(); (d / "agentwaze/a.py").write_text(v); (d / "agentwaze/page/app.js").write_text(v); (d / release.SHARED).write_text(v)
    (home / "maps").mkdir(parents=True); (home / "server.log").write_text("http://x\n"); monkeypatch.setattr(release, "LIVE", live); monkeypatch.setattr(release, "HOME", home); monkeypatch.setattr(release.time, "sleep", lambda s: None); return live, new, home

def test_a_trial_never_knows_a_real_session(two, tmp_path):
    (two[2] / "maps/m.jsonl").write_text(json.dumps({"n": 1, "by": "a", "t": 1, "o": {"op": "crew", "name": "a", "session": "REAL-ID"}}, ensure_ascii=False) + "\n{half a line"); release.harmless(tmp_path / "t"); got = (tmp_path / "t/maps/m.jsonl").read_text(); assert "REAL-ID" not in got and "trial-a" in got

def test_not_while_somebody_talks(two, monkeypatch):
    monkeypatch.setattr(release, "talking", lambda: "dictate")
    with pytest.raises(SystemExit, match="dictation or talk off"): release.place(two[1])
    assert (two[0] / "agentwaze/a.py").read_text() == "old"

def test_the_page_waits_for_the_server(two, monkeypatch):
    monkeypatch.setattr(release, "talking", lambda: "off")
    with pytest.raises(SystemExit, match="did not renew"): release.place(two[1])                                # the page of the old version stays before the old server
    assert (two[0] / "agentwaze/page/app.js").read_text() == "old"

def test_it_goes_in_and_back(two, monkeypatch):
    live, new, home = two; monkeypatch.setattr(release, "talking", lambda: "off"); monkeypatch.setattr(release.time, "sleep", lambda s: (home / "server.log").open("a").write("http://x\n"))
    release.place(new); assert (live / "agentwaze/page/app.js").read_text() == (live / "agentwaze/a.py").read_text() == "new" and (live / release.SHARED).read_text() == "old"
    release.place(Path((home / "before/last").read_text()), keep=False); assert (live / "agentwaze/page/app.js").read_text() == (live / "agentwaze/a.py").read_text() == "old"

def test_while_somebody_talks_it_lies_ready_and_is_not_called_in(two, monkeypatch, capsys):
    live, new, home = two; monkeypatch.setattr(release, "hears", lambda name, kind: {"mode": "talk"} if name == "voice" else "voice"); release.ready(new); said = capsys.readouterr().out
    assert (live / "agentwaze/page/app.js").read_text() == (live / "agentwaze/a.py").read_text() == "new" and "NOT IN YET" in said and "IN THE WINDOW" not in said and (Path((home / "before/last").read_text()) / "agentwaze/a.py").read_text() == "old"

def test_a_server_that_does_not_know_that_something_waits_keeps_the_old_one(two, monkeypatch):
    monkeypatch.setattr(release, "hears", lambda name, kind: {"mode": "talk"} if name == "voice" else "")
    with pytest.raises(SystemExit, match="nothing has changed"): release.ready(two[1])
    assert (two[0] / "agentwaze/a.py").read_text() == (two[0] / "agentwaze/page/app.js").read_text() == "old"

def test_with_voice_off_ready_is_the_same_as_go(two, monkeypatch, capsys):
    monkeypatch.setattr(release, "talking", lambda: "off"); monkeypatch.setattr(release.time, "sleep", lambda s: (two[2] / "server.log").open("a").write("http://x\n")); release.ready(two[1]); assert "IN THE WINDOW" in capsys.readouterr().out
