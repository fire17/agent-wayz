"""A page that is newer than its server, an update that waits while somebody dictates, and what agents write coming in whole."""
import json, os, re, shutil, subprocess, time, types
from pathlib import Path
import pytest
from agentwaze import board, crew, guides, harness, push, server, watch

PAGE = Path(server.__file__).with_name("page")


# ── the page and its server ─────────────────────────────────────────────────

def news(js):
    """news.js alone, with a microphone that only the person can close and nobody here can open."""
    if not shutil.which("node"): pytest.skip("node is not here")
    stub = """const LOG = [], box = { dataset: {}, hidden: true, kids: [], replaceChildren(...k) { this.kids = k; } }; const $ = s => s === '#news' ? box : null, el = (t, p = {}, ...k) => ({ t, ...p, k });
      const voice = { mode: 'dictate' }, setVoice = async m => { LOG.push(m); voice.mode = m; }; globalThis.setTimeout = (f, ms) => { LATER.push(f); }; const LATER = [];
      const says = () => box.hidden ? '' : box.kids[0].textContent, button = () => box.kids[1];"""
    r = subprocess.run(["node", "-e", stub + (PAGE / "news.js").read_text() + f"\n(async () => {{ {js} }})().then(x => console.log(JSON.stringify(x)));"], capture_output=True, text=True); assert not r.returncode, r.stderr[-900:]; return json.loads(r.stdout)

def test_a_new_page_before_an_old_server_while_he_dictates():
    """As it was on 24 December: dictation on since 23:47, the page renewed itself at 00:57, and "Launch agents" answered 404."""
    got = news("""const out = [able('stops')]; hearServer({ ready: true }); out.push(able('stops'), able('minds'), able('costs'), says(), button()?.textContent, LOG.length);
      await button().onclick(); out.push(LOG.join(), says(), able('stops')); hearServer({ can: ['stops', 'update'], runs: 'new' }); hearServer({ ready: true }); out.push(says(), able('stops'), able('costs'), LOG.join()); LATER.at(-1)(); out.push(says()); return out;""")
    assert got == [False, False, False, False, "An update is ready. It goes in when dictation is off.", "Turn it off and update", 0, "off", "The microphone is closed. The update is going in…", False, "The update is in. You can dictate again.", True, False, "off", ""]

def test_a_server_that_knows_of_a_newer_one_says_so_and_nothing_is_shown_without_need():
    got = news("""hearServer({ can: ['stops', 'update'], runs: 'a' }); hearServer({ ready: true }); const out = [says()]; hearServer({ waits: 'voice' }); out.push(says()); voice.mode = 'talk'; paintNews(); out.push(button().textContent); voice.mode = 'off'; paintNews(); out.push(says(), LOG.length);
      voice.mode = 'dictate'; paintNews(); await button().onclick(); hearServer({ can: ['stops', 'update'], runs: 'a' }); hearServer({ ready: true }); out.push(says()); LATER[0](); out.push(says()); button().onclick(); out.push(says()); return out;""")
    assert got == ["", "An update is ready. It goes in when dictation is off.", "Stop and update", "", 0, "The microphone is closed. The update is going in…", "It has not come yet. Everything goes on as it was.", ""]

def test_only_the_person_closes_the_microphone_and_nobody_opens_it():
    js = (PAGE / "news.js").read_text(); assert re.findall(r"setVoice\(([^)]*)\)", js) == ["'off'"] and js.count("letItIn") == 2 and "onclick: letItIn" in js

def test_the_server_waits_with_its_own_new_code_while_he_dictates(monkeypatch):
    app = types.SimpleNamespace(voice=types.SimpleNamespace(state={"mode": "dictate"}), planning={}, guides=types.SimpleNamespace(lock=__import__("threading").RLock())); monkeypatch.setattr(server, "APP", app); begun, rounds = [], []; now = [("a.py", 1)]
    monkeypatch.setattr(server, "RUNS", tuple(now)); monkeypatch.setattr(server, "code", lambda: tuple(now)); monkeypatch.setattr(server.os, "execv", lambda *a: begun.append(1) or (_ for _ in ()).throw(KeyboardInterrupt()))
    def sleep(s):
        rounds.append(s); server.App.newer(app)
        if len(rounds) == 3: now[0] = ("a.py", 2)
        if len(rounds) == 20: assert app.waits == "voice" and not begun; app.voice.state["mode"] = "off"
        if len(rounds) > 40: raise KeyboardInterrupt()
    monkeypatch.setattr(server.time, "sleep", sleep)
    with pytest.raises(KeyboardInterrupt): server.renew()
    assert begun and len(rounds) < 30 and app.waits == ""

def test_what_a_server_says_it_can_is_there():
    src = Path(server.__file__).read_text(); assert all(f'"/{x}"' in src for x in ("stops", "shown")) and "costs.PATHS" in src and "history.PATHS" in src and "minds.PATHS" in src and set(re.findall(r"able\('(\w+)'\)", "".join(f.read_text() for f in PAGE.glob("*.js")))) <= set(server.CAN)


# ── every helper of a session, one by one ───────────────────────────────────

def drawn(n, k):
    """Where the helpers of one session stand, and what is written: blocks.js itself, with a pen that only takes notes."""
    if not shutil.which("node"): pytest.skip("node is not here")
    src = (PAGE / "blocks.js").read_text(); part = src[src.index("function gear(S, c"):src.index("/* the road an agent has open but is not on */")]
    js = """const ease = v => 1 - Math.pow(1 - Math.min(1, Math.max(0, v)), 4), mix = (a, b, k) => a + (b - a) * k, clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v)), LINGER = 6, app = { flyers: new Map() }, said = [], coin = () => {}, helper = () => {}, say = (c, text, x, y, o) => said.push([text, x, y, o.width || 0]);
      const c = new Proxy({}, { get: () => () => {}, set: () => true }), parts = [...Array(N)].map((_, i) => ({ id: 'p' + i, b: 'helper', text: 'Helper ' + i, s: i, e: null, rests: i % 2 === 0 })), S = { with: () => parts, now: 1, t: 1, kind: 'genie', hits: [], cam: { k: K } };
      """.replace("N)", f"{n})").replace("K }", f"{k} }}") + part + "\ngear(S, c, 0, 0, 1, 'ada', 0, { tiers: [['#fff', '#000']] }); console.log(JSON.stringify({ hits: S.hits.filter(h => h[4]?.run).map(h => [h[4].run, h[0], h[1]]), said, more: S.hits.filter(h => !h[4]).length }));"
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True); assert not r.returncode, r.stderr[-900:]; return json.loads(r.stdout)

@pytest.mark.parametrize("n", [1, 6, 7, 12, 18])
@pytest.mark.parametrize("k", [.6, 3])
def test_every_helper_stands_on_the_map_and_none_under_another(n, k):
    """The page drew six of them at most, and said nothing of the others."""
    got = drawn(n, k); assert len({h[0] for h in got["hits"]}) == n and not got["more"]
    assert all(abs(a[1] - b[1]) >= 24 or abs(a[2] - b[2]) >= 24 for i, a in enumerate(got["hits"]) for b in got["hits"][:i]) and got["hits"][0][0] == ("p1" if n > 1 else "p0")       # those at work first
    if k > 2: names = got["said"]; assert len(names) == n and all(abs(a[1] - b[1]) >= 45 or abs(a[2] - b[2]) >= 20 for i, a in enumerate(names) for b in names[:i])

def test_more_than_the_ranks_hold_are_counted_and_all_are_on_the_card():
    got = drawn(30, .6); assert len(got["hits"]) == 17 and got["more"] == 1 and got["said"][-1][0] == "+13"
    js = (PAGE / "cards.js").read_text(); assert "...rest_.filter(p => p.b === 'helper'), ...rest_.filter(p => p.b !== 'helper').slice(0, 9)" in js

def test_closing_is_offered_only_for_those_that_are_done_and_rest():
    if not shutil.which("node"): pytest.skip("node is not here")
    src = (PAGE / "pick.js").read_text(); line = next(l for l in src.split("\n") if l.startswith("const busy = "))
    js = "const row = (name, stop, state, map = 'm') => ({ name, stop, state, map }), picks = { rows: [row('a', '1', 'open'), row('b', '2', 'open'), row('c', '3', 'open'), row('d', '4', 'done'), row('e', '1', 'open', 'n')] }, app = { last: { people: [{ name: 'a', is: 'idle' }, { name: 'b', is: 'works' }, { name: 'c', is: 'idle' }] } }, standing = () => new Map([['1', { state: 'arrived' }], ['2', { state: 'arrived' }], ['3', { state: 'driving' }], ['4', { state: 'arrived' }]]);" + line + "console.log(JSON.stringify(doneOnes({ id: 'm' }).map(r => r.name)))"
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True); assert not r.returncode, r.stderr[-600:]; assert json.loads(r.stdout) == ["a"]


# ── what agents write ───────────────────────────────────────────────────────

def test_half_an_emoji_in_a_description_is_mended_where_it_comes_in(tmp_path):
    f, now = tmp_path / "s.jsonl", time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime()); raw = '{"timestamp":"%s","type":"assistant","message":{"model":"m","content":[{"type":"tool_use","id":"1","name":"Agent","input":{"description":"Draw \\ud83d it","run_in_background":true}}]}}' % now
    f.write_text(raw + "\n"); tr = harness.Trace(f); tr.look(); [p] = tr.since(0, 0); assert p["text"].startswith("Draw ") and p["text"].endswith(" it") and json.dumps(p, ensure_ascii=False).encode()
    assert board.row(b'{"a":["\\ud83d\\ude00","\\udc00x"]}')["a"][0] == "\U0001f600" and json.dumps(board.row('{"a":"\\uD83D"}'), ensure_ascii=False).encode()

def test_every_record_comes_in_by_that_one_door():
    for f in ("harness", "watch", "push", "costs", "history", "minds", "oldtalk"): assert not re.search(r"json\.loads\((?:line|raw)\)", (PAGE.parent / f"{f}.py").read_text()), f

@pytest.mark.parametrize("tail", ["\\" * 60000, "\\'" * 30000, "/* " * 20000, "`" + "\\`" * 30000])
def test_a_script_whose_text_never_ends_does_not_hold_the_server(tail):
    t = time.time(); harness.phases_of("export const meta = { phases: [{ title: 'Build' }, { title: '" + tail); harness.phases_of("meta = {" + tail); assert time.time() - t < 1.5
    assert harness.phases_of("meta = { phases: [{ title: 'Build' }, { title: \"It's done\" }] }") == ["Build", "It's done"]


def test_a_row_that_repeats_an_old_call_does_not_make_a_helper_empty(tmp_path):
    """Records hold copies of what was sent to the model (24 December): the mender opened without its record."""
    from agentwaze import minds
    call = {"content": [{"type": "tool_use", "id": "toolu_abcd1", "name": "Agent", "input": {"description": "Repair it"}}]}; at = "2026-12-24T00:00:00.000Z"
    rows = [{"type": "assistant", "timestamp": at, "message": call}, {"type": "user", "timestamp": at, "message": {"content": [{"type": "tool_result", "tool_use_id": "toolu_abcd1"}]}, "toolUseResult": {"status": "teammate_spawned", "agentId": "amender-12ab", "name": "mender"}}, {"type": "api-request-blob", "message": call}]
    f = tmp_path / "s.jsonl"; f.write_text("".join(json.dumps(r) + "\n" for r in rows)); sub = tmp_path / "s" / "subagents"; sub.mkdir(parents=True); (sub / "agent-amender-12ab.jsonl").write_text(json.dumps({"type": "user", "timestamp": at, "message": {"content": "Repair the core"}}) + "\n"); (sub / "agent-amender-12ab.meta.json").write_text('{"name": "mender"}')
    story = minds.Story(f); story.look(); assert story.calls["toolu_abcd1"]["mate"] == "mender" and minds.Minds.find(f.with_suffix(""), story, "toolu_abcd1").alone == "amender-12ab"


# ── the gate and the guides ─────────────────────────────────────────────────

def test_the_guides_do_not_repeat_the_gate(tmp_path, monkeypatch):
    monkeypatch.setattr(board, "HOME", tmp_path); d = tmp_path / "gate"; d.mkdir(); say = guides.Guides.gate_said
    (d / "S.json").write_text(json.dumps({"mark": "x", "n": 1, "t": 1000.0, "ids": ["m/a", "m/b", "n/c"]}))
    assert say("S", "m", {"a"}, 1060, 180) and say("S", "m", {"a", "b"}, 1060, 180) and not say("S", "m", {"a", "z"}, 1060, 180) and not say("S", "m", {"a"}, 1200, 180) and not say("S", "n", {"a"}, 1060, 180) and not say("T", "m", {"a"}, 1060, 180)

def test_the_gate_leaves_word_of_what_it_said(tmp_path, monkeypatch, capsys):
    import io, sys
    from agentwaze import gate
    monkeypatch.setattr(board, "HOME", tmp_path); board.put("m", "you", [{"op": "crew", "name": "ada", "session": "S"}, {"op": "place", "id": "a", "title": "Engine", "who": "ada"}]); monkeypatch.setattr(sys, "stdin", io.StringIO('{"session_id": "S"}')); gate.main(); assert "Engine" in capsys.readouterr().out
    assert guides.Guides.gate_said("S", "m", {"a"}, time.time() + 5, 180)
    board.put("m", "ada", [{"op": "crew", "name": "ada"}]); board.put("m", "you", [{"op": "gear", "name": "ada", "gear": "park"}], person=True); monkeypatch.setattr(sys, "stdin", io.StringIO('{"session_id": "S"}')); gate.main(); assert not capsys.readouterr().out       # parked: never
