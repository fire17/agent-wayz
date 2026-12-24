"""The time of a whole project: which sessions belong to it, what they did when, and how they handed over. All records here are invented."""
import json, os, subprocess, time, uuid
from pathlib import Path
import pytest
from agentwaze import board, crew, harness, history, watch

T0 = 1_797_000_000.0          # in December 2026
sid = lambda n: f"{n:08d}-0000-4000-8000-000000000000"
iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(t)) + ".000Z"


class Rec:
    """An invented record of one session."""
    def __init__(self, root: Path, n: int, cwd: str, title: str = "", **every):
        self.id, self.cwd, self.t, self.rows, self.every = sid(n), cwd, T0, [], every
        self.file = root / cwd.replace("/", "-") / f"{self.id}.jsonl"
        self.file.parent.mkdir(parents=True, exist_ok=True)
        if title:
            self.raw({"type": "custom-title", "customTitle": title, "sessionId": self.id})
    def raw(self, d): self.rows.append(json.dumps(d, separators=(",", ":"), ensure_ascii=False))
    def row(self, kind, t, **more): self.t = T0 + t; self.raw({"cwd": self.cwd, "sessionId": self.id, "isSidechain": False, "type": kind, **more, "uuid": str(uuid.uuid4()), "timestamp": iso(self.t), **self.every}); return self
    def says(self, t, text, **more): return self.row("user", t, message={"role": "user", "content": text}, **({"origin": {"kind": "human"}, "promptSource": "typed"} | more))
    def does(self, t, tool, end=False, model="claude-opus-5-6", out=300, **i): return self.row("assistant", t, message={"id": "m" + uuid.uuid4().hex, "model": model, "usage": {"input_tokens": 10, "output_tokens": out, "cache_read_input_tokens": 99999}, "content": [{"type": "tool_use", "id": "toolu_" + uuid.uuid4().hex, "name": tool, "input": i}], "stop_reason": "tool_use"})
    def rests(self, t): return self.row("assistant", t, message={"id": "m" + uuid.uuid4().hex, "model": "claude-opus-5-6", "usage": {"output_tokens": 20}, "content": [{"type": "text", "text": "SECRET ANSWER"}], "stop_reason": "end_turn"})
    def got(self, t, who, body): return self.row("user", t, message={"role": "user", "content": f"Another Claude session sent a message:\n{body}"}, origin={"kind": "peer", "name": who, "body": body}, isMeta=True)
    def write(self): self.file.write_text("\n".join(self.rows) + "\n"); return self


@pytest.fixture
def mac(tmp_path, monkeypatch):
    me = tmp_path / "me"; root = me / ".claude" / "projects"; root.mkdir(parents=True)
    for name in ("BlueKite", "other", "third"): (me / "Creations" / name).mkdir(parents=True)
    monkeypatch.setenv("HOME", str(me)); monkeypatch.setenv("CODEX_HOME", str(me / ".codex")); monkeypatch.setattr(board, "HOME", tmp_path / "waze"); monkeypatch.setattr(watch, "ROOT", root); monkeypatch.setattr(crew, "HOME", me / ".claude")
    history.LIVES.clear(); history._git.cache_clear()
    class Mac: pass
    m = Mac(); m.me, m.root, m.kite, m.other = me, root, str(me / "Creations" / "BlueKite"), str(me / "Creations" / "other"); m.rec = lambda n, cwd, title="", **k: Rec(root, n, cwd, title, **k)
    return m


def names(rows): return {r["id"][:8].lstrip("0"): r for r in rows}


def test_who_belongs_and_why(mac):
    mac.rec(1, mac.kite).says(0, "Start it").does(5, "Edit", file_path=mac.kite + "/a.py").rests(9).write()                                     # ran there
    b = mac.rec(2, mac.other, "bluekite").says(100, "go on with blue kite")                                                                      # ran elsewhere, worked on it
    for i in range(12): b.does(110 + i, "Bash", command=f"cd {mac.kite} && ls", description="Look around")
    b.write()
    mac.rec(3, mac.other).says(200, "is BlueKite finished?").says(300, "and blue-kite?").rests(301).does(302, "Bash", command=f"cat {mac.kite}/x; cat ~/Creations/BlueKite/y").does(304, "Bash", command=f"cat {mac.kite}/x").does(306, "Bash", command=f"cat {mac.kite}/x").write()      # only spoke of it
    mac.rec(4, mac.other).says(400, "something else, about bluekites").does(401, "Edit", file_path=mac.other + "/b.py").write()                    # another word, another folder
    history.look(); got = history.find("bluekite")
    assert got["project"]["folder"] == mac.kite and set(names(got["sessions"])) == {"1", "2"} and set(names(got["maybe"])) == {"3"}
    why = {w["is"] for w in names(got["sessions"])["2"]["why"]}; assert why == {"called", "touched", "said"} and all(history.says(w) for w in names(got["maybe"])["3"]["why"])
    assert history.find(mac.kite)["project"]["name"] == "BlueKite" and history.find("blue kite")["project"]["folder"] == mac.kite
    assert {p["name"]: p["sessions"] for p in history.projects()} == {"BlueKite": 1, "other": 3}


def test_the_person_has_the_last_word(mac):
    mac.rec(1, mac.kite).says(0, "Start").does(5, "Edit", file_path=mac.kite + "/a.py").write(); mac.rec(2, mac.other).says(9, "blue kite!").says(400, "blue kite?").does(500, "Bash", command=f"ls {mac.kite}/1 ").write(); history.look()
    history.choose("BlueKite", sid(1), False); assert not history.find("BlueKite")["sessions"] and history.find("BlueKite")["no"] == [sid(1)]
    history.choose("BlueKite", sid(1), None); history.choose("BlueKite", sid(2), True); assert set(names(history.find("BlueKite")["sessions"])) == {"1", "2"}
    with pytest.raises(board.Refused): history.choose("BlueKite", "../../etc", True)
    assert (board.HOME / "history" / "choices.json").stat().st_mode & 0o777 == 0o600


def test_only_what_was_added_is_read(mac, monkeypatch):
    r = mac.rec(1, mac.kite).says(0, "One").does(5, "Bash", description="First thing", command="x").write(); history.look(); read = []
    real = history.read; monkeypatch.setattr(history, "read", lambda f, at, *a, **k: (read.append(at), real(f, at, *a, **k))[1])
    history.look(); assert read == []
    size = r.file.stat().st_size; half = json.dumps({"type": "custom-title"})
    r.does(60, "Bash", description="Second thing", command="x"); r.file.write_text("\n".join(r.rows) + "\n" + half); history.look(); assert read == [size]
    with history.index() as db: _, L = history.life(db, r.id); assert db.execute("select at from session").fetchone()[0] == r.file.stat().st_size - len(half)
    assert [s[1] for s in L["steps"]] == ["First thing", "Second thing"] and L["acts"] == 2 and L["written"] == 600 and L["turns"] == 1


def test_a_life_of_work_and_rest(mac):
    r = mac.rec(1, mac.kite, "kite").says(0, "Build the tail\nand paint it")
    for i in range(20): r.does(30 + i * 30, "Bash", description=f"Test the tail {i % 2}", command="pytest -q SECRET_COMMAND")
    r.rests(660).says(7200, "<task-notification>x</task-notification>", origin={"kind": "task-notification"}).does(7205, "Edit", file_path=mac.kite + "/tail.py", old_string="SECRET", new_string="SECRET").rests(7300).says(9000, "[Request interrupted by user]").write()
    history.look(); d = history.timeline("BlueKite"); s = d["sessions"][0]
    assert s["spans"] == [[T0, T0 + 660], [T0 + 7200, T0 + 7300]] and s["worked"] == 760 and s["own"] is None and s["mine"] == 760
    assert [a[1:] for a in s["asks"]] == [["typed", "Build the tail"]] and s["files"]["n"] == 1 and s["files"]["top"] == [["tail.py", 1]] and s["models"] == [[T0 + 30, "claude-opus-5-6"]]
    flow = {i: l for i, l, _ in s["flow"]}; assert flow[2] > 5 and 60 not in flow                    # thick where it worked, nothing where it rested
    whole = json.dumps(d) + json.dumps(history.steps("BlueKite", s["id"], T0, T0 + 9000)) + json.dumps(history.search("BlueKite", "tail")); assert "SECRET" not in whole and "pytest -q" not in whole
    with history.index() as db: assert "SECRET" not in json.dumps(history.life(db, s["id"])[1])


def test_a_session_from_elsewhere_counts_only_while_it_was_on_the_project(mac):
    r = mac.rec(1, mac.other).says(0, "clean up")
    for i in range(40): r.does(60 * i, "Bash", description="Cleaning", command=f"ls {mac.other}/x")
    for i in range(12): r.does(9000 + 60 * i, "Edit", file_path=mac.kite + "/k.py")
    r.says(9100, "now the kite").write(); history.look(); s = history.timeline("BlueKite")["sessions"][0]
    assert s["own"][0][0] == T0 + 8940 and s["mine"] < 1100 < s["worked"] and [a[2] for a in s["asks"]] == ["now the kite"] and {m for i, _, m in s["flow"] if i < 100} == {0} and s["flow"][-1][2] == 100


def test_branches_teams_and_messages(mac):
    a = mac.rec(1, mac.other, "tidy up").says(0, "first words").says(300, "make a kite").rests(310).write()
    b = mac.rec(2, mac.other, "bluekite"); b.row("user", 0, message={"role": "user", "content": "first words"}, origin={"kind": "human"}, forkedFrom={"sessionId": a.id, "messageUuid": "x"}); b.row("user", 300, message={"role": "user", "content": "make a kite"}, origin={"kind": "human"}, forkedFrom={"sessionId": a.id, "messageUuid": "y"})
    for i in range(12): b.does(400 + i, "Write", file_path=f"{mac.kite}/f{i}.py")
    b.does(500, "SendMessage", to="flyer", message="The kite is ready:  fly it", summary="Ready to fly").write()
    c = mac.rec(3, mac.kite, "flyer").says(520, "yo").got(530, "bluekite", "The kite is ready: fly it").does(600, "Edit", file_path=mac.kite + "/f1.py").does(601, "Edit", file_path=mac.kite + "/f2.py").write()
    mac.rec(4, mac.other, teamName="session-00000002", agentName="painter").row("user", 420, message={"role": "user", "content": "<teammate-message teammate_id=\"team-lead\">\nPaint SECRET\n</teammate-message>"}).does(430, "Edit", file_path=mac.kite + "/paint.py").rests(450).write()
    history.look(); d = history.timeline("BlueKite"); by = names(d["sessions"])
    assert set(by) == {"1", "2", "3"} and by["2"]["begin"] == T0 + 400 and [x[2] for x in by["2"]["asks"]] == [] and [x[2] for x in by["1"]["asks"]] == ["first words", "make a kite"]
    assert [(h["kind"], h["name"]) for h in by["2"]["helpers"]] == [("lane", "painter")] and "SECRET" not in json.dumps(d)
    links = {(x["kind"], names([{"id": x["from"]}]).popitem()[0], names([{"id": x["to"]}]).popitem()[0]): x for x in d["links"]}
    assert set(links) == {("branch", "1", "2"), ("message", "2", "3"), ("files", "2", "3")} and links[("message", "2", "3")]["text"] == "Ready to fly" and links[("files", "2", "3")]["n"] == 2 and links[("message", "2", "3")]["t2"] == T0 + 530


def test_the_voice_of_the_person_and_the_words_of_programs(mac):
    voice = "[realtalk task t3] The user asked for this by voice, through realtalk:\n\nתבנה עפיפון\n\nDo it now. They hear you"; loud = "[realtalk] The user said aloud, live transcription, 18:20:24:\nיופי\n(You hear everything they say)"
    r = mac.rec(1, mac.kite).got(0, "realtalk", voice).got(60, "realtalk", loud).says(90, "[REACT WATCHDOG] no reaction yet").says(100, "This session is being continued from a previous one", isCompactSummary=True).says(110, "<command-name>/goal</command-name>\n<command-message>goal</command-message>\n<command-args>make it fly</command-args>").says(120, "Reply with SECRET", origin=None, promptSource="sdk", entrypoint="sdk-cli").row("attachment", 130, attachment={"type": "queued_command", "prompt": "and quickly", "origin": {"kind": "human"}, "commandMode": "prompt"}).write()
    history.look()
    with history.index() as db: _, L = history.life(db, r.id)
    assert [x[1:] for x in L["said"]] == [["voice", "תבנה עפיפון"], ["aloud", "יופי"], ["typed", "/goal make it fly"], ["typed", "and quickly"]] and L["folds"] == [T0 + 100] and "SECRET" not in json.dumps(L)


def test_helpers_and_workflows(mac):
    r = mac.rec(1, mac.kite).says(0, "Send them out").does(10, "Agent", description="Look for wind", prompt="SECRET").rests(900).write(); beside = r.file.with_suffix("") / "subagents"; beside.mkdir(parents=True)
    h = Rec(mac.root, 9, mac.kite); h.every = {"isSidechain": True}; h.does(20, "Edit", file_path=mac.kite + "/wind.py", model="claude-haiku-4-5", out=50).rests(200); (beside / "agent-abc123.jsonl").write_text("\n".join(h.rows) + "\n"); (beside / "agent-abc123.meta.json").write_text(json.dumps({"description": "Look for wind", "toolUseId": "x"}))
    run = beside / "workflows" / "wf_1a"; run.mkdir(parents=True); (run / "journal.jsonl").write_text(json.dumps({"type": "started", "key": "k", "agentId": "a1", "label": "north", "phase": "Fly"}) + "\n"); over = r.file.with_suffix("") / "workflows"; over.mkdir(); (over / "wf_1a.json").write_text(json.dumps({"startTime": (T0 + 100) * 1000, "durationMs": 300_000, "status": "completed", "workflowName": "winds", "summary": "All the winds", "totalTokens": 5000, "phases": [{"title": "Fly"}], "result": "SECRET", "workflowProgress": [{"type": "workflow_agent", "agentId": "a1", "label": "north", "phaseTitle": "Fly", "state": "done", "model": "claude-sonnet-5-6", "startedAt": (T0 + 110) * 1000, "durationMs": 60_000}]}))
    history.look(); d = history.timeline("BlueKite"); s = d["sessions"][0]; a, w = s["helpers"]
    assert (a["name"], a["kind"], a["s"], a["e"], a["edits"], a["acts"]) == ("Look for wind", "helper", T0 + 20, T0 + 200, 1, 1) and s["files"]["top"] == [["wind.py", 1]]
    assert (w["name"], w["kind"], w["of"], w["done"], w["tokens"], w["s"], w["e"]) == ("winds", "workflow", 1, 1, 5000, T0 + 100, T0 + 400) and w["agents"] == [["north", "Fly", "done", "claude-sonnet-5-6", T0 + 110, T0 + 170]] and "SECRET" not in json.dumps(d)


def test_commits_and_versions_go_to_whose_doing_they_were(mac):
    git = lambda *a, t=0: subprocess.run(["git", "-C", mac.kite, "-c", "user.name=x", "-c", "user.email=x@x", "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false", *a], check=True, capture_output=True, env={**os.environ, "GIT_AUTHOR_DATE": f"{int(T0 + t)} +0000", "GIT_COMMITTER_DATE": f"{int(T0 + t)} +0000"})
    git("init", "-q"); Path(mac.kite, "a.txt").write_text("1\n"); git("add", "-A"); git("commit", "-qm", "1.0: it flies", t=700); git("tag", "-a", "v1.0", "-m", "It flies", t=705)
    Path(mac.kite, "changes.jsonl").write_text(json.dumps({"version": "0.9", "t": (T0 + 300) * 1000, "text": "It hops"}) + "\n" + json.dumps({"version": "1.0", "t": T0 + 1, "text": "x"}) + "\n")
    mac.rec(1, mac.kite).says(0, "a").does(300, "Edit", file_path=mac.kite + "/a.txt").does(690, "Bash", command="git add -A && git commit -m x", description="Save it").rests(720).write(); mac.rec(2, mac.kite).says(705, "b").does(710, "Edit", file_path=mac.kite + "/b.txt").rests(720).write()
    history.look(); d = history.timeline("BlueKite")
    assert [(c["text"], c["session"], c["files"], c["plus"], c["version"]) for c in d["commits"]] == [("1.0: it flies", sid(1), 1, 1, "1.0")]
    assert [(v["v"], v["t"], v["from"], v["session"]) for v in d["versions"]] == [("0.9", T0 + 300, "list", sid(1)), ("1.0", T0 + 705, "tag", sid(1))]


def test_codex_sessions_too(mac):
    f = mac.me / ".codex" / "sessions" / "2026" / "12" / "11"; f.mkdir(parents=True); row = lambda t, kind, **p: json.dumps({"timestamp": iso(T0 + t), "type": kind, "payload": p}, separators=(",", ":"))
    (f / f"rollout-2026-12-11T00-00-00-{sid(7)}.jsonl").write_text("\n".join([row(0, "session_meta", id=sid(7), timestamp=iso(T0), cwd=mac.kite), row(-500, "event_msg", type="user_message", message="older than itself"), row(1, "event_msg", type="task_started"), row(2, "event_msg", type="user_message", message="Fold the kite"), row(3, "turn_context", model="gpt-6-astra"), row(9, "event_msg", type="token_count", info={"last_token_usage": {"input_tokens": 100, "cached_input_tokens": 90, "output_tokens": 40}}), row(60, "event_msg", type="task_complete")]) + "\n")
    history.look(); s = history.timeline("BlueKite")["sessions"][0]; assert (s["kind"], s["tokens"], s["model"], [a[2] for a in s["asks"]], s["spans"]) == ("codex", 50, "gpt-6-astra", ["Fold the kite"], [[T0 + 1, T0 + 60]])


def test_what_the_server_answers(mac):
    r = mac.rec(1, mac.kite).says(0, "Fly over the lake")
    for i in range(300): r.does(10 + i * 20, "Bash", description=f"Step {i} over the lake", command="x")
    r.write(); code, d = history.serve("/history", {"project": "bluekite"}); assert code == 200 and d["sessions"][0]["name"] == "Fly over the lake" and d["from"] == T0
    code, near = history.serve("/history/steps", {"project": "BlueKite", "session": sid(1), "from": str(T0), "to": str(T0 + 600), "n": "8"}); assert code == 200 and 1 < len(near["labels"]) <= 8 and near["flow"]
    assert history.serve("/history/search", {"project": "BlueKite", "q": "step 17"})[1]["hits"][0]["kind"] == "step" and history.serve("/history/projects", {})[1]["projects"][0]["name"] == "BlueKite"
    assert history.serve("/history", {})[0] == 400 and history.serve("/history/steps", {"project": "x", "session": "../x", "from": "0", "to": "1"})[0] == 400 and history.serve("/history/steps", {"project": "x", "session": sid(1), "from": "a"})[0] == 400
    assert history.decide({"project": "BlueKite", "session": sid(1), "yes": False}) == {} and history.serve("/history", {"project": "BlueKite"})[1]["sessions"] == []


def test_a_long_reading_happens_beside(mac, monkeypatch):
    mac.rec(1, mac.kite).says(0, "Fly").does(9, "Edit", file_path=mac.kite + "/a").write(); monkeypatch.setattr(history, "AT_ONCE", 10); real = history.look; monkeypatch.setattr(history, "look", lambda: (time.sleep(.7), real()))
    assert "reading" in history.serve("/history", {"project": "BlueKite"})[1]
    for _ in range(40):
        time.sleep(.1); d = history.serve("/history", {"project": "BlueKite"})[1]
        if "sessions" in d: break
    assert len(d["sessions"]) == 1


def test_a_broken_record_stops_nobody(mac):
    r = mac.rec(1, mac.kite).says(0, "Fly").does(9, "Edit", file_path=mac.kite + "/a"); r.rows[1:1] = ['{"type":"user","message":{"content":[1,2,null]},"timestamp":"never"}', '{"type":"assistant","message":null,"timestamp":"2026-12-11T00:00:00Z"}', "not json at all \"type\":\"assistant\"", '{"type":"attachment","attachment":{"type":"queued_command","prompt":7},"timestamp":"2026-12-11T00:00:00Z"}']; r.write()
    history.look(); assert history.find("BlueKite")["sessions"][0]["id"] == sid(1) and history.timeline("BlueKite")["sessions"][0]["acts"] == 1


# ── the page's side ─────────────────────────────────────────────────────────

def page(js: str, **data):
    import shutil
    if not (node := shutil.which("node")): pytest.skip("node is not here")
    here = Path(__file__).parents[1] / "agentwaze" / "page"; stub = "globalThis.Path2D = class { constructor() { return new Proxy(this, { get: (t, k) => k in t ? t[k] : () => {} }); } }; globalThis.window = globalThis; globalThis.document = { documentElement: {} }; globalThis.addEventListener = () => {};\n"
    r = subprocess.run([node, "-e", stub + "\n".join((here / f).read_text() for f in ("story.js", "world.js", "worlds.js", "being.js", "signs.js", "live.js", "history.js")) + f"\nconst IN = {json.dumps(data)}; console.log(JSON.stringify((() => {{ {js} }})()));"], capture_output=True, text=True, timeout=30); assert not r.returncode, r.stderr[-1500:]; return json.loads(r.stdout)


def test_quiet_time_folds_and_nothing_is_lost():
    got = page("const list = openHistory.scaled(0, 100000, [[0, 1000], [1200, 2000], [90000, 100000]], true), U = t => { const p = list.findLast(p => p.t <= t); return p.u + (t - p.t) * p.k; }; return { n: list.length, quiet: list.filter(p => p.quiet).map(p => p.quiet), us: [0, 2000, 46000, 90000, 100000].map(U), plain: openHistory.scaled(0, 9, [[0, 1]], false).length };")
    assert got["n"] == 3 and got["quiet"] == [88000] and got["us"] == sorted(got["us"]) and got["us"][1] == 2000 and got["us"][4] - got["us"][3] == 10000 and got["us"][3] - got["us"][1] < 1000 and got["plain"] == 1


def test_the_stops_of_one_map(mac):
    put = lambda t, by, *ops, person=False: board.put("m", by, list(ops), t=T0 + t, person=person)
    put(0, "you", {"op": "said", "text": "Build it. Paint it. Fly it. Sell it.", "who": "you"}); put(5, "p", {"op": "crew", "name": "a"}, *[{"op": "place", "id": i, "title": i, "said": [n], "after": after, **more} for i, n, after, more in (("build", 1, [], {"who": "a"}), ("paint", 2, ["build"], {}), ("fly", 3, ["paint"], {}), ("sell", 4, [], {"oneway": True}))])
    put(100, "a", {"op": "drive", "id": "build", "text": "go"}); put(200, "a", {"op": "wait", "id": "build", "text": "for glue"}); put(300, "a", {"op": "step", "id": "build", "text": "on"}); put(400, "a", {"op": "arrive", "id": "build", "text": "there"})
    got = {p["id"]: p for p in page("Date.now = () => IN.now * 1000; const s = new Live('m'); s.take(IN.events); return openHistory.stopsOf(s);", events=board.read("m"), now=T0 + 1000)}
    b = got["build"]; assert b["is"] == "reached" and round(b["drove"]) == 200 and round(b["asked"] - T0) == 0 and round(b["end"] - T0) == 400 and [(p["is"], round(p["s"] - T0), round(p["e"] - T0)) for p in b["parts"]] == [("drives", 100, 200), ("waits", 200, 300), ("drives", 300, 400)]
    assert got["paint"]["free"] and round(got["paint"]["lies"]) == 600 and not got["fly"]["free"] and got["fly"]["lies"] == 0 and not got["sell"]["free"]      # free since what it waited for was there; a road without a way back waits for the person's yes, it does not lie there
