"""All parts in one page and one server: nothing without the key, nothing defined twice, every view reachable from the one menu."""
import json, re, shutil, subprocess, threading, urllib.error, urllib.request
from pathlib import Path
import pytest
from agentwaze import board, costs, crew, history, minds, server

PAGE = Path(server.__file__).with_name("page")


@pytest.fixture
def web(tmp_path, monkeypatch):
    monkeypatch.setattr(board, "HOME", tmp_path / "home"); monkeypatch.setattr(crew, "HOME", tmp_path / "claude"); monkeypatch.setattr(server.App, "_look", lambda self: None); monkeypatch.setattr(server, "APP", server.App())
    s = server.http.server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler); threading.Thread(target=s.serve_forever, daemon=True).start()
    def ask(path, key=None, body=None, host="127.0.0.1"):
        try: return (r := urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{s.server_port}{path}{'&' if '?' in path else '?'}key={server.APP.key if key is None else key}", None if body is None else json.dumps(body).encode(), {"Host": host}))).status, r.read()
        except urllib.error.HTTPError as why: return why.code, why.read()
    yield ask; s.shutdown()


def test_nothing_is_told_without_the_key(web):
    board.put("m", "you", [{"op": "said", "text": "a secret wish", "who": "you"}])
    for path in (*costs.PATHS, *history.PATHS, *minds.PATHS, "/events"):
        for how in ({"key": "wrong"}, {"key": ""}, {"host": "evil.example"}):
            code, body = web(path + "?map=m", **how); assert code == 403 and b"secret" not in body, path
    for path in ("/stops", "/minds/send", "/history/choose", *costs.DOES, "/yes", "/gear", "/put", "/wake"): assert web(path, key="wrong", body={"map": "m"})[0] == 403, path

def test_every_part_answers_on_the_same_server(web):
    board.put("m", "you", [{"op": "said", "text": "one", "who": "you"}, {"op": "place", "id": "a", "title": "A", "said": [1]}])
    assert web(costs.PATHS[0] + "?map=m")[0] == 200 and web("/history/projects")[0] == 200 and web("/minds?map=m&who=x&part=y")[0] in (200, 400, 404)
    assert json.loads(web("/stops", body={"do": "plan", "map": "m", "stops": ["a"]})[1])["stops"][0]["id"] == "a" and web("/stops", body={"do": "launch", "map": "m", "stops": ["a"], "prompts": {"a": "x"}})[0] == 400      # nobody works there, so there is no folder

def test_half_a_letter_does_not_end_the_page(web):
    from io import BytesIO
    h = object.__new__(server.Handler); h.wfile = BytesIO(); h.send_response = h.send_header = lambda *a: None; h.end_headers = lambda: None; h.reply(200, {"x": "half \ud83d of one"}); assert b"half ?" in h.wfile.getvalue()

def test_the_page_loads_every_part_once():
    html = (PAGE / "app.html").read_text(); js, css = re.findall(r'<script src="([^"]+)"', html), re.findall(r'<link rel="stylesheet" href="([^"]+)"', html)
    assert len(js) == len(set(js)) and set(js) == {f.name for f in PAGE.glob("*.js")} and set(css) == {f.name for f in PAGE.glob("*.css")} and js[-1] == "menu.js" and css[0] == "page.css"

def test_no_name_is_defined_twice():
    """Two scripts with the same function at the top: the later one would silently replace the other."""
    seen = {}
    for f in PAGE.glob("*.js"):
        inside = False
        for line in f.read_text().splitlines():
            if re.match(r"(const|let) .*= \(\(\) => \{$", line): inside = True
            if re.match(r"\}\)\(\);", line): inside = False
            if not inside and (m := re.match(r"(?:async )?function (\w+)|class (\w+)|(?:const|let) (\w+)", line)): seen.setdefault(m[1] or m[2] or m[3], []).append(f.name)
    assert not {k: v for k, v in seen.items() if len(v) > 1}

def test_the_menu_knows_every_view():
    menu = (PAGE / "menu.js").read_text(); assert re.findall(r"\{ id: '(\w+)', name: '(\w+)'", menu) == [("themes", "Themes"), ("index", "Index"), ("pace", "Speed"), ("costs", "Costs"), ("history", "History")]
    for name in ("window.openCosts", "window.openHistory"): assert name in menu and name + " = " in "".join(f.read_text() for f in PAGE.glob("*.js") if f.name != "menu.js")
    assert "window.launchStops" in (PAGE / "pace.js").read_text() and "window.launchStops = " in (PAGE / "pick.js").read_text()

def test_the_voice_can_open_every_view():
    from agentwaze import tools
    spec = next(s for s in tools.SPECS if s["name"] == "view")["parameters"]["properties"]["view"]["enum"]; assert "view" in tools.SCREEN and spec == ["themes", "speed", "costs", "history"] and "a.view === 'speed' ? 'pace'" in (PAGE / "voice.js").read_text() and "WAYPOINT" in tools.PERSONA

@pytest.mark.skipif(not shutil.which("node"), reason="node is not here")
def test_all_scripts_can_live_in_one_page():
    """They share one space of names: a const that two of them have ends the second one, and with it a whole part of the page."""
    order = re.findall(r'<script src="([^"]+)"', (PAGE / "app.html").read_text()); r = subprocess.run(["node", "--check", "-"], input="\n".join((PAGE / f).read_text() for f in order), capture_output=True, text=True); assert not r.returncode, r.stderr[:600]

def test_the_page_tells_his_words_from_what_others_pass_on():
    from test_page import page
    said = lambda n, by, **k: {"n": n, "t": n, "by": by, "o": {"op": "said", "text": "x", "phrases": [], **k}}
    got = page("const s = new Live('m'); s.take(IN.events); return { by: s.messages.map(m => m.by), no: s.signs('p', 1e9).no, woke: s.notes.filter(n => n.op === 'wake').map(n => n.text), helped: s.helped.length };", events=[said(1, "you", who="you"), said(2, "you", who="you", direct="lab"), said(3, "smith", who="you"), said(4, "smith"),
        {"n": 5, "t": 5, "by": "smith", "o": {"op": "place", "id": "p", "title": "P", "no": "never"}}, {"n": 6, "t": 6, "by": "smith", "o": {"op": "wake", "name": "lab"}}, {"n": 7, "t": 7, "by": "watchman", "o": {"op": "wake", "name": "lab"}}])
    assert got == {"by": ["you", "lab says you said", "smith says you said", "smith"], "no": "never", "woke": ["Woken by smith: there is still way to go.", "Woken by the watchman: there is still way to go."], "helped": 1}
