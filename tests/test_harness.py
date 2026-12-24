"""What an agent has with it, how much it did, how fast it goes, and what a workflow is doing. All rows here are invented."""
import json, os, time
import pytest
from agentwaze import harness, watch

SECRET = "SECRET-4711"
SID = "00000000-aaaa-bbbb-cccc-000000000001"
iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(t))


def add(f, *rows):
    f.parent.mkdir(parents=True, exist_ok=True)
    with open(f, "a") as fh:
        for d in rows: fh.write(json.dumps(d, separators=(",", ":")) + "\n")

def mind(t, mid, *blocks, out=100, model="claude-opus-5-6", **more):
    """One row of a message; the real record repeats the whole usage on each."""
    return {"type": "assistant", "timestamp": iso(t), "message": {"id": mid, "model": model, "usage": {"input_tokens": 2, "cache_creation_input_tokens": 50, "cache_read_input_tokens": 90_000, "output_tokens": out}, "content": list(blocks), **more}}
use = lambda i, name, **k: {"type": "tool_use", "id": i, "name": name, "input": k}
words = lambda s: {"type": "text", "text": s}
human = lambda t, s, **k: {"type": "user", "timestamp": iso(t), "origin": {"kind": "human"}, "message": {"content": s}, **k}
back = lambda t, i, s="ok", extra=None, **k: {"type": "user", "timestamp": iso(t), "message": {"content": [{"type": "tool_result", "tool_use_id": i, "content": s, **k}]}, **({"toolUseResult": extra} if extra else {})}

@pytest.fixture
def one(tmp_path):
    f = tmp_path / "projects" / "-x" / f"{SID}.jsonl"; add(f)
    h = harness.Harness(watch.Watch(tmp_path / "projects")); return f, h, f.with_suffix("")

def news(h, start=0, version=0):
    h.look({SID}); return h.news(SID, version, start)


# ── figures ─────────────────────────────────────────────────────────────────

def test_a_message_counts_once_however_many_rows_it_has(one):
    f, h, _ = one
    add(f, human(1000, "go"), mind(1001, "m1", words("a")), mind(1002, "m1", use("t1", "Edit", file_path="/x/a.py")), mind(1003, "m1", use("t2", "Bash", description="Look")), back(1004, "t1"), back(1005, "t2"), mind(1006, "m2", words("done"), out=30))
    s = news(h)[1]["stats"]; assert (s["turns"], s["tokens"], s["written"], s["tools"], s["edits"], s["files"]) == (1, 152 + 82, 130, 2, 1, 1) and s["since"] == 1000

def test_the_last_row_of_a_message_is_the_true_one(one):
    f, h, _ = one; add(f, mind(1, "m", words("a"), out=3), mind(2, "m", words("b"), out=70)); assert news(h)[1]["stats"]["written"] == 70

def test_only_since_the_map_began(one):
    f, h, _ = one; add(f, human(100, "old"), mind(101, "m1", use("a", "Write", file_path="/x/1")), human(200, "new"), mind(201, "m2", use("b", "Write", file_path="/x/2")))
    assert (s := news(h, 150)[1]["stats"])["turns"] == s["edits"] == s["files"] == s["tools"] == 1 and s["since"] == 150 and h.news(SID, 0, 0)[1]["stats"]["edits"] == 2

def test_an_edit_that_failed_changed_nothing_and_shells_are_counted(one):
    f, h, _ = one
    add(f, mind(1, "m", use("a", "Edit", file_path="/x/1"), use("b", "Edit", file_path="/x/1"), use("c", "Bash", description="Serve"), use("d", "Bash", description="List")), back(2, "a", "no match", is_error=True), back(2, "b"), back(3, "c", "Command running in background with ID: abc1234. Output …"), back(3, "d", "x"))
    s = news(h)[1]["stats"]; assert (s["tools"], s["edits"], s["files"], s["shells"]) == (4, 1, 1, 1)

def test_what_a_turn_is(one):
    f, h, _ = one
    add(f, {**human(1, "<command-name>/model</command-name>"), "origin": None}, {**human(2, "<local-command-stdout>set</local-command-stdout>"), "origin": None}, human(3, "go on"), mind(4, "m1", use("s", "Skill", skill="x")), back(5, "s"),
        {**human(6, "Base directory for this skill"), "origin": None, "isMeta": True}, mind(7, "m2", words("x")), human(8, "<task-notification>…", isMeta=True), mind(9, "m3", words("y")), human(10, "[Request interrupted by user]"), mind(11, "e", words("API Error"), model="<synthetic>"))
    assert news(h)[1]["stats"]["turns"] == 2

def test_folds_and_permission(one):
    f, h, _ = one; may = lambda m: {"type": "permission-mode", "permissionMode": m, "sessionId": SID}
    add(f, mind(1, "m", words("x"))); assert (d := news(h)[1])["folds"] == 0 and d["permission"] == ""
    for mode, is_ in (("auto", "auto"), ("bypassPermissions", "free"), ("plan", "plan"), ("default", "")):
        v = h.traces[SID].version; add(f, may(mode)); assert news(h, 0, v)[1]["permission"] == is_
    v = h.traces[SID].version; add(f, may("default")); assert news(h, 0, v)[1] is None                       # the same again is no news
    add(f, {"type": "user", "timestamp": iso(5), "isCompactSummary": True, "uuid": "u", "message": {"content": SECRET}}); assert (d := news(h)[1])["folds"] == 1 and d["parts"][-1]["b"] == "fold"


# ── speed ───────────────────────────────────────────────────────────────────

def test_speed_falls_to_nothing_when_nothing_happens(one):
    f, h, _ = one; now = time.time()
    add(f, *[mind(now - 170 + 20 * i, f"m{i}", use(f"t{i}", "Bash", description="Work"), out=900) for i in range(9)])
    v, d = news(h); s = d["speed"]; assert s["tokens_min"] == 2700 and s["tools_min"] == 3 and .4 < s["level"] < 1
    tr, seen = h.traces[SID], [s["level"]]
    for later in range(20, 200, 20):
        tr.pace(now + later); got = h.news(SID, v, 0); seen.append(got[1]["speed"]["level"]); assert got[0] > v; v = got[0]      # time alone is news
    assert seen == sorted(seen, reverse=True) and got[1]["speed"] == {"tokens_min": 0, "tools_min": 0, "level": 0}
    tr.pace(now + 999); assert h.news(SID, v, 0)[1] is None

def test_level_never_leaves_its_scale(one):
    f, h, _ = one; add(f, *[mind(time.time(), f"m{i}", use(f"t{i}", "Read", file_path="/x"), out=50_000) for i in range(200)]); assert news(h)[1]["speed"]["level"] == 1


# ── subagents ───────────────────────────────────────────────────────────────

def test_a_helper_shows_its_model_and_never_its_answer(one):
    f, h, home = one; sub = home / "subagents" / "agent-abc999def.jsonl"
    add(f, mind(100, "m", use("1", "Agent", description="Read the docs", prompt=SECRET, model="opus")), back(101, "1", "Async agent launched successfully. agentId: abc999def"))
    add(sub, mind(102, "h1", use("x", "Bash", command=SECRET, description="Look at the docs"), model="claude-haiku-4-5", stop_reason="tool_use"))
    p = news(h)[1]["parts"][0]; assert p["model"] == "claude-haiku-4-5" and p["now"] == "Look at the docs" and h.news(SID, 0, 0)[1]["stats"]["minds"] == 1
    add(sub, mind(103, "h2", words(SECRET), stop_reason="end_turn")); assert SECRET not in json.dumps(news(h)[1])

def test_a_helper_of_a_team_stays_and_rests(one):
    f, h, home = one; now = time.time(); say = lambda t, who, **d: {"type": "user", "timestamp": iso(t), "origin": {"kind": "peer"}, "message": {"content": f'Another session sent a message:\n<teammate-message teammate_id="{who}" color="blue">\n{json.dumps(d)}\n</teammate-message>'}}
    add(f, mind(now - 90, "m", use("1", "Agent", description="Make themes", prompt=SECRET)), back(now - 89, "1", "Spawned successfully. agent_id: athemes-b55b", extra={"status": "teammate_spawned", "agentId": "athemes-b55b", "name": "themes", "resolvedModel": "claude-opus-5-6", "prompt": SECRET}))
    p = news(h)[1]["parts"][0]; assert p["e"] is None and p["model"] == "claude-opus-5-6" and p["rests"] is False
    mate = home / "subagents" / "agent-athemes-b55b.jsonl"; add(mate, mind(now - 60, "h", use("x", "Bash", description="Draw the sea"))); assert news(h)[1]["parts"][0]["now"] == "Draw the sea"
    add(f, say(now + 5, "themes", type="idle_notification", **{"from": "themes"})); p = news(h)[1]["parts"][0]; assert p["rests"] is True and p["now"] == "" and p["e"] is None
    add(mate, mind(now + 60, "h2", use("y", "Bash", description="Draw a storm"))); os.utime(mate, (now + 60, now + 60)); p = news(h)[1]["parts"][0]; assert p["rests"] is False and p["now"] == "Draw a storm"
    add(f, say(now + 70, "system", type="teammate_terminated", message="themes has shut down.")); d = news(h)[1]; assert d["parts"][0]["e"] and SECRET not in json.dumps(d)

def test_a_long_answer_does_not_hide_what_a_helper_does(one):
    f, h, home = one; sub = home / "subagents" / "agent-abc999def.jsonl"; add(f, mind(100, "m", use("1", "Agent", description="Read")), back(101, "1", "Async agent launched successfully. agentId: abc999def"))
    add(sub, mind(102, "h1", use("x", "Read", file_path="/x/plan.md")), back(103, "x", "y" * 400_000)); p = news(h)[1]["parts"][0]; assert p["now"] == "Reading plan.md" and p["model"]

def test_a_helper_whose_answer_is_waited_for(one):
    f, h, home = one; add(f, mind(100, "m", use("use1", "Agent", description="Check it", prompt=SECRET)))
    (home / "subagents").mkdir(parents=True); (home / "subagents" / "agent-aa11bb22.meta.json").write_text(json.dumps({"toolUseId": "use1", "description": "Check it"})); add(home / "subagents" / "agent-aa11bb22.jsonl", mind(101, "h", use("x", "Read", file_path="/x/plan.md")))
    p = news(h)[1]["parts"][0]; assert p["now"] == "Reading plan.md" and p["model"] == "claude-opus-5-6" and p["e"] is None
    add(f, back(105, "use1", SECRET)); d = news(h)[1]; assert d["parts"][0]["e"] == 105 and SECRET not in json.dumps(d)

def test_the_end_of_something_older_than_the_map_is_told(one):
    f, h, _ = one; add(f, mind(100, "m", use("1", "Bash", description="Serve")), back(101, "1", "Command running in background with ID: abc1234.")); v, d = news(h, 500); assert d["parts"][0]["e"] is None
    add(f, {"type": "user", "timestamp": iso(600), "message": {"content": "<task-id>abc1234</task-id><status>completed</status>"}}); assert news(h, 500, v)[1]["parts"][0]["e"] == 600


# ── workflows ───────────────────────────────────────────────────────────────

SCRIPT = """// it's a plan
export const meta = {
  name: 'two-steps', description: 'Build it, then look: title: "no"',
  phases: [ { title: 'Build', detail: 'side } by ] side' }, { title: "Look \\"twice\\"", detail: 'x' } ], /* don't */
}
const later = { phases: [{ title: 'SECRET-4711' }] }
await agent('SECRET-4711 do it', { label: 'x', title: 'SECRET-4711' })
"""

def start(f, home, run="wf_1a-2", at=None, task="wtask12"):
    at = at or time.time() - 60; script = home / "workflows" / "scripts" / f"{run}.js"; script.parent.mkdir(parents=True, exist_ok=True); script.write_text(SCRIPT)
    add(f, mind(at, f"m{run}", use(f"u{run}", "Workflow", script=SCRIPT)), back(at + 1, f"u{run}", f"Workflow launched in background. Task ID: {task}\nSummary: …", extra={"runId": run, "workflowName": "two-steps", "summary": "Build it, then look", "scriptPath": str(script)}))
    add(home / "subagents" / "workflows" / run / "journal.jsonl", {"type": "launched"}); return home / "subagents" / "workflows" / run

def off(d, a, label, phase): add(d / "journal.jsonl", {"type": "started", "key": "k" + label, "agentId": a, "label": label, "phase": phase})
def came(d, a, label, how="result"): add(d / "journal.jsonl", {"type": how, "key": "k" + label, "agentId": a, "result": {"summary": SECRET}})
def does(d, a, says, **k): add(d / f"agent-{a}.jsonl", {"type": "user", "timestamp": iso(1), "message": {"content": SECRET}}, mind(time.time(), "x" + says, use("t" + says, "Bash", command=SECRET, description=says), **k))
run_of = lambda d: next(p for p in d["parts"] if p["b"] == "workflow")["run"]
states = lambda r: {a["label"]: a["state"] for a in r["agents"]}

def test_a_workflow_that_grows_while_it_is_read(one):
    f, h, home = one; d = start(f, home); v, n = news(h); r = run_of(n)
    assert r == {"name": "two-steps", "phases": ["Build", 'Look "twice"'], "phase": "Build", "agents": [], "log": ""} and n["parts"][0]["text"] == "Build it, then look"
    for i in "abc": off(d, i, f"build:{i}", "Build")
    does(d, "a", "Write the engine"); does(d, "b", "Test the page", model="claude-haiku-4-5")
    with open(d / "journal.jsonl", "a") as fh: fh.write('{"type":"started","key":"kd","agen')                    # half a line, as it is being written
    v, n = news(h, 0, v); r = run_of(n); assert states(r) == {"build:a": "works", "build:b": "works", "build:c": "waits"} and [a["now"] for a in r["agents"]] == ["Write the engine", "Test the page", ""] and r["agents"][1]["model"] == "claude-haiku-4-5"
    assert h.news(SID, v, 0)[1] is None and news(h, 0, v)[1] is None                                                 # nothing new, nothing sent
    with open(d / "journal.jsonl", "a") as fh: fh.write('tId":"d","label":"look:d","phase":"Look \\"twice\\""}\n')
    came(d, "a", "build:a"); came(d, "b", "build:b", "failed"); does(d, "d", "Try to break it"); off(d, "e", "look:e", 'Look "twice"')
    v, n = news(h, 0, v); r = run_of(n)
    assert states(r) == {"build:a": "done", "build:b": "failed", "build:c": "waits", "look:d": "works", "look:e": "waits"} and r["phase"] == 'Look "twice"' and r["agents"][0]["now"] == "" and n["stats"]["minds"] == 5
    assert set(r) == {"name", "phases", "phase", "agents", "log"} and all(set(a) == {"id", "label", "phase", "state", "model", "now", "s", "e"} for a in r["agents"]) and SECRET not in json.dumps(h.news(SID, 0, 0)[1])

def test_when_each_one_set_off_and_was_back(one):
    f, h, home = one; d = start(f, home); off(d, "a", "one", "Build"); off(d, "b", "two", "Build"); does(d, "a", "Write"); now = time.time(); a, b = run_of(news(h)[1])["agents"]
    assert now - 5 < a["s"] <= now + 1 and a["e"] is None and b["s"] is b["e"] is None
    came(d, "a", "one"); os.utime(d / "agent-a.jsonl", (now + 9, now + 9)); a = run_of(news(h)[1])["agents"][0]; assert a["s"] < a["e"] == pytest.approx(now + 9, abs=.1)

def over(home, run="wf_1a-2", status="completed", **last):
    (home / "workflows" / f"{run}.json").write_text(json.dumps({"runId": run, "status": status, "startTime": time.time() * 1000 - 50_000, "durationMs": 50_000, "script": SECRET, "result": SECRET, "logs": [SECRET], "error": SECRET, "phases": [{"title": "Build", "detail": SECRET}, {"title": "Look"}],
        "workflowProgress": [{"type": "workflow_phase", "index": 1, "title": "Build"}] + [{"type": "workflow_agent", "index": i, "agentId": a, "label": l, "phaseTitle": p, "state": s, "model": "claude-opus-5-6", "promptPreview": SECRET, "resultPreview": SECRET, "lastToolSummary": SECRET, "error": SECRET} for i, (a, l, p, s) in enumerate((("a", "build:a", "Build", "done"), ("b", "build:b", "Build", "error"), ("c", "look:c", "Look", last.get("c", "done"))))]}))

@pytest.mark.parametrize("status,c,how", [("completed", "done", None), ("killed", "progress", "killed")])
def test_a_workflow_that_is_over(one, status, c, how):
    f, h, home = one; d = start(f, home); off(d, "a", "build:a", "Build"); does(d, "a", "Write"); v, _ = news(h); over(home, status=status, c=c)
    v, n = news(h, 0, v); p = n["parts"][0]; assert p["e"] and p.get("how") == how and states(p["run"]) == {"build:a": "done", "build:b": "failed", "look:c": "done" if c == "done" else "failed"} and SECRET not in json.dumps(n) and news(h, 0, v)[1] is None

def test_a_workflow_that_only_the_session_says_is_over(one):
    f, h, home = one; d = start(f, home); off(d, "a", "build:a", "Build"); does(d, "a", "Write"); v, _ = news(h)
    add(f, {"type": "queue-operation", "timestamp": iso(time.time()), "content": "<task-notification><task-id>wtask12</task-id><status>killed</status></task-notification>"}); p = news(h, 0, v)[1]["parts"][0]
    assert p["how"] == "killed" and states(p["run"]) == {"build:a": "failed"} and p["run"]["agents"][0]["now"] == ""

def test_several_at_once_and_a_task_tried_again(one):
    f, h, home = one; d1, d2 = start(f, home), start(f, home, "wf_3b-4", task="wtask34"); off(d1, "a", "one", "Build"); off(d2, "b", "two", "Build"); came(d2, "b", "two", "failed"); off(d2, "c", "two", "Build")
    n = news(h)[1]; assert [[(a["id"], a["state"]) for a in p["run"]["agents"]] for p in n["parts"]] == [[("a", "waits")], [("c", "waits")]]

def test_a_run_name_is_not_a_way_out_of_the_folder(one):
    f, h, _ = one; add(f, mind(1, "m", use("u", "Workflow", script="x")), back(2, "u", "Workflow launched in background. Task ID: wtask12", extra={"runId": "wf_/../../x"})); assert "run" not in news(h)[1]["parts"][0]

def test_a_script_without_phases_is_no_trouble():
    for s in ("", "export const meta = {", "export const meta = { name: 'x' }\nphases: [{title: 'no'}]", "const meta = 7"): assert harness.phases_of(s) == []


# ── nothing leaves, and it is quick ─────────────────────────────────────────

def test_nothing_but_descriptions_leaves(one):
    f, h, _ = one; every = [("Bash", {"command": SECRET}), ("Write", {"file_path": "/x/a", "content": SECRET}), ("Edit", {"file_path": "/x/a", "old_string": SECRET, "new_string": SECRET}), ("Agent", {"description": "Look", "prompt": SECRET}), ("Workflow", {"script": SECRET}), ("mcp__mail__send", {"description": SECRET, "body": SECRET}),
        ("AskUserQuestion", {"questions": [SECRET]}), ("SendMessage", {"to": "x", "message": SECRET}), ("WebSearch", {"query": SECRET}), ("Skill", {"skill": "watch", "args": SECRET}), ("CronCreate", {"prompt": SECRET}), ("Grep", {"pattern": SECRET})]
    add(f, human(1, SECRET), *[mind(2 + i, f"m{i}", {"type": "thinking", "thinking": SECRET}, use(f"t{i}", n, **k)) for i, (n, k) in enumerate(every)], *[back(20 + i, f"t{i}", SECRET, extra={"stdout": SECRET}) for i in range(len(every))])
    n = news(h)[1]; assert n["stats"]["tools"] == len(every) and SECRET not in json.dumps(n)
    for name, k in every: assert SECRET not in watch.Watch.say({"type": "assistant", "message": {"content": [use("x", name, **k)]}})[0]
    assert SECRET not in watch.Watch.say({"type": "assistant", "message": {"content": [use("x", "StructuredOutput", description=SECRET)]}})[0]

def test_a_long_record_is_read_quickly_and_only_once(one):
    f, h, _ = one; big = "x" * 40_000
    with open(f, "w") as fh:
        i = 0
        while fh.tell() < 50 << 20:
            for d in (mind(1000 + i, f"m{i}", words("a")), mind(1000 + i, f"m{i}", use(f"t{i}", "Read", file_path=f"/x/{i}")), back(1000 + i, f"t{i}", big, extra={"file": big})): fh.write(json.dumps(d, separators=(",", ":")) + "\n")
            i += 1
    t = time.perf_counter(); n = news(h)[1]; first = time.perf_counter() - t; assert n["stats"]["tools"] == i and first < 2, first
    tr, was = h.traces[SID], h.traces[SID].at; seen = []; row = tr.row; tr.row = lambda d, known: (seen.append(d), row(d, known)); add(f, mind(9000, "new", words("b")))
    t = time.perf_counter(); tr.look(); again = time.perf_counter() - t; assert len(seen) == 1 and tr.at == os.path.getsize(f) > was and again < .1, again


# ── what it costs to tell a page ────────────────────────────────────────────

def test_the_figures_kept_up_are_the_ones_counted_anew(one):
    """They are added to as rows arrive, for every map apart; whoever counts everything again gets the same."""
    import random
    f, h, home = one; r = random.Random(7); starts = (0, 1040, 1100, 1300); news(h)
    for s in starts: h.news(SID, 0, s)
    for i in range(120):
        t, k = 1000 + i * 3, f"t{i}"; tool = r.choice(("Edit", "Write", "Bash", "Read", "Agent"))
        add(f, *([human(t, "go")] if r.random() < .2 else []), mind(t, f"m{i // 2}", words("a"), out=r.randint(1, 90)), mind(t + 1, f"m{i // 2}", use(k, tool, file_path=f"/x/{r.randint(0, 6)}", description="Do it")),
            back(t + 2, k, *([f"Command running in background with ID: shell{i:04}."] if tool == "Bash" and r.random() < .5 else ["no"]), **({"is_error": True} if r.random() < .25 else {})))
        if i % 9 == 0: news(h)
    news(h); anew = harness.Harness(watch.Watch(f.parents[1])); anew.look({SID})
    for s in starts: assert h.news(SID, 0, s)[1]["stats"] == anew.news(SID, 0, s)[1]["stats"]
    assert (a := h.news(SID, 0, 0)[1]["stats"])["edits"] > a["files"] > 3 and a["shells"] and a["minds"] and a["turns"] > h.news(SID, 0, 1100)[1]["stats"]["turns"] > 0

def test_only_what_changed_is_looked_at(one):
    f, h, _ = one; add(f, *[x for i in range(300) for x in (mind(1000 + i, f"m{i}", use(f"t{i}", "Bash", description="Look")), back(1000 + i, f"t{i}"))]); v, n = news(h); assert len(n["parts"]) == 300
    add(f, mind(2000, "new", use("t300", "Bash", description="Look")), mind(2001, "new2", use("t301", "Read", file_path="/x/a"))); v2, n = news(h, 0, v); assert [p["id"] for p in n["parts"]] == ["t300", "t301"]
    add(f, back(2002, "t300")); assert [(p["id"], p["e"]) for p in news(h, 0, v2)[1]["parts"]] == [("t300", 2002)]
    tr = h.traces[SID]; looked = []; every = tr.said.values; tr.said = type("Said", (dict,), {"values": lambda s: looked.append(1) or dict.values(s)})(tr.said); tr.figures(0); assert not looked      # not one message is counted a second time

def test_twenty_maps_cost_little_more_than_one(one):
    f, h, _ = one; add(f, *[x for i in range(9000) for x in (mind(1000 + i, f"m{i}", use(f"t{i}", "Read", file_path=f"/x/{i % 90}")), back(1000 + i, f"t{i}"))]); v, _ = news(h); seen = {s: h.news(SID, 0, s)[0] for s in range(900, 920)}
    add(f, mind(20_000, "new", use("last", "Bash", description="Look"))); h.look({SID}); t = time.perf_counter()
    for s, v in seen.items(): assert [p["id"] for p in h.news(SID, v, s)[1]["parts"]] == ["last"]
    assert time.perf_counter() - t < .05

def test_a_sinking_speed_is_told_in_steps_and_not_every_second(one):
    f, h, _ = one; now = time.time(); add(f, *[mind(now - 170 + 20 * i, f"m{i}", use(f"t{i}", "Bash", description="Work"), out=900) for i in range(9)]); v, _ = news(h); tr, told = h.traces[SID], []
    for later in range(1, 200):
        tr.pace(now + later); v, n = h.news(SID, v, 0); told += [n["speed"]["level"]] if n else []
    assert 5 < len(told) < 30 and told == sorted(told, reverse=True) and told[-1] == 0

def test_a_map_nobody_looks_at_gets_only_what_runs(one):
    f, h, _ = one; add(f, *[x for i in range(50) for x in (mind(1000 + i, f"m{i}", use(f"t{i}", "Bash", description="Look")), back(1000 + i, f"t{i}"))], mind(1100, "s", use("sh", "Bash", description="Serve")), back(1101, "sh", "Command running in background with ID: abc1234.")); h.look({SID})
    v, n = h.news(SID, 0, 0, past=False); assert [p["id"] for p in n["parts"]] == ["sh"] and n["stats"]["tools"] == 51 and len(h.news(SID, 0, 0)[1]["parts"]) == 51
    add(f, mind(1200, "x", use("q", "Bash", description="Look")), {"type": "user", "timestamp": iso(1201), "message": {"content": "<task-id>abc1234</task-id><status>completed</status>"}}); h.look({SID}); assert [(p["id"], p["e"]) for p in h.news(SID, v, 0, past=False)[1]["parts"]] == [("sh", 1201)]      # it has to hear that it ended


# ── a session that was closed ───────────────────────────────────────────────

def test_what_ran_in_a_killed_session_ended_with_it(one):
    """Nobody writes down that a killed session took its shell, its monitor and its workflow along. Opened anew it does not have them any more; for a moment out of sight is not closed."""
    f, h, home = one; now = time.time(); d = start(f, home, at=now - 900); off(d, "a", "build:a", "Build"); does(d, "a", "Write"); add(f, mind(now - 800, "m1", use("sh", "Bash", description="Serve")), back(now - 799, "sh", "Command running in background with ID: abc1234."), mind(now - 700, "last", words("x")))
    runs = lambda n: {p["id"]: (p["e"], p.get("how")) for p in n["parts"] if p["lasts"]}; h.look({SID}, lambda s: True, lambda s: now - 5000); assert set(runs(h.news(SID, 0, 0)[1]).values()) == {(None, None)}
    for _ in range(5): h.look({SID}, lambda s: False)
    assert set(runs(h.news(SID, 0, 0)[1]).values()) == {(None, None)}; h.look({SID}, lambda s: True, lambda s: now - 5000); assert set(runs(h.news(SID, 0, 0)[1]).values()) == {(None, None)}
    h.look({SID}, lambda s: True, lambda s: now - 60); n = h.news(SID, 0, 0)[1]; assert all(abs(e - (now - 700)) < 2 and how == "closed" for e, how in runs(n).values()); assert states(run_of(n)) == {"build:a": "failed"}
    add(f, mind(now - 30, "m2", use("sh2", "Bash", description="Serve")), back(now - 29, "sh2", "Command running in background with ID: def1234.")); h.look({SID}, lambda s: True, lambda s: now - 60); assert runs(h.news(SID, 0, 0)[1])["sh2"] == (None, None)
    for _ in range(7): h.look({SID}, lambda s: False)
    assert runs(h.news(SID, 0, 0)[1])["sh2"][0]

def test_a_monitor_that_is_taken_up_again_runs_again(one):
    """Some versions of Claude Code start a session's monitors anew when it is resumed. The first thing it sees says so."""
    f, h, _ = one; now = time.time(); add(f, mind(now - 900, "m", use("mo", "Monitor", description="Errors", persistent=True)), back(now - 899, "mo", "Monitor started (task moni0001, persistent).")); of = lambda: h.news(SID, 0, 0)[1]["parts"][0]
    h.look({SID}, lambda s: True, lambda s: now - 60); assert of()["how"] == "closed" and of()["e"]
    add(f, {"type": "user", "timestamp": iso(now - 30), "message": {"content": "<task-notification><task-id>moni0001</task-id>an error</task-notification>"}}); h.look({SID}, lambda s: True, lambda s: now - 60); assert of()["e"] is None and "how" not in of() and of()["n"] == 1
    h.look({SID}, lambda s: True, lambda s: now - 10); assert of()["how"] == "closed"


def test_a_word_in_what_a_command_prints_does_not_keep_it_running(one):
    f, h, _ = one; add(f, mind(100, "m", use("1", "Bash", description="See the two sessions")), back(101, "1", "waze-m3: 1 window. m3 driving, Just started, task ID: abc1234. Reading its task")); v, d = news(h, 500); assert all(p["e"] is not None for p in d["parts"])
    add(f, mind(110, "m2", use("2", "Bash", description="Serve")), back(111, "2", "Command was manually backgrounded by user with ID: def1234. Output is being written")); v, d = news(h, 500); assert [p["e"] for p in d["parts"] if p["id"] == "2"] == [None]
