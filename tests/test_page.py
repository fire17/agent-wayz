"""The page's own reading of a map (page/live.js) must agree with the one that judges it (board.py): questions, gates, upgrades, gears, who was told what. Needs node."""
import json, shutil, subprocess
from pathlib import Path
import pytest
from agentwaze import board, crew

PAGE = Path(__file__).parents[1] / "agentwaze" / "page"; node = shutil.which("node")
pytestmark = pytest.mark.skipif(not node, reason="node is not here")

@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch): monkeypatch.setattr(board, "HOME", tmp_path)

def page(js: str, files=("story.js", "world.js", "worlds.js", "being.js", "signs.js", "live.js"), **data):
    """Runs a few lines of the page without a browser: what is drawn is not looked at, only what is known."""
    stub = "globalThis.Path2D = class { constructor() { return new Proxy(this, { get: (t, k) => k in t ? t[k] : () => {} }); } }; globalThis.window = globalThis; globalThis.document = {};\n"
    code = stub + "\n".join((PAGE / f).read_text() for f in files) + f"\nconst IN = {json.dumps(data)}; console.log(JSON.stringify((() => {{ {js} }})()));"
    r = subprocess.run([node, "-e", code], capture_output=True, text=True, timeout=30); assert not r.returncode, r.stderr[-1500:]; return json.loads(r.stdout)

def test_every_file_of_the_page_can_be_read():
    for f in PAGE.glob("*.js"): r = subprocess.run([node, "--check", str(f)], capture_output=True, text=True); assert not r.returncode, r.stderr
    html = (PAGE / "app.html").read_text(); used = [s.split('"')[0] for s in html.split('<script src="')[1:]]; assert all((PAGE / f).is_file() for f in used) and len(used) == len(set(used))

def test_the_page_and_the_board_agree():
    put = lambda by, *ops, person=False: board.put("m", by, list(ops), person=person)
    put("you", {"op": "said", "text": "Build it. Send it.", "who": "you"}, {"op": "crew", "name": "a", "session": "s"}, {"op": "crew", "name": "b", "session": "t"},
        *[{"op": "place", "id": i, "title": i, "said": [1], "who": "a", **k} for i, k in (("p", {}), ("q", {"oneway": True, "oneway_why": "it is sent"}), ("r", {"oneway": True}), ("s", {"oneway": True}), ("u", {}))])
    put("a", {"op": "ask", "id": "p", "text": "Which?", "options": ["x", "y"], "best": "y"}, {"op": "ask", "id": "u", "text": "Now?", "options": ["1", "2"]}, {"op": "answer", "id": "u", "text": "2"}, {"op": "drive", "id": "u", "text": "go"}, {"op": "arrive", "id": "u", "text": "there"}, {"op": "upgrade", "id": "u", "text": "faster"}, {"op": "upgrade", "id": "u", "text": "smaller"})
    put("you", {"op": "yes", "id": "q"}, {"op": "yes", "id": "r"}, {"op": "no", "id": "s", "text": "not yet"}, {"op": "gear", "name": "a", "gear": "full"}, person=True)
    put("a", {"op": "change", "id": "r", "title": "something else"})                                    # the yes was for what stood there before
    put("courier", {"op": "told", "name": "a", "guide": "courier", "text": "Gear: full", "upto": 3}); put("watchman", {"op": "state", "name": "b", "is": "jams", "text": "x", "on": ["p"]}, {"op": "wake", "name": "b"})
    events = board.read("m"); b = board.Board(events)
    got = page("""const s = new Live('m'); s.take(IN.events); const t = s.now() + 1, g = s.graph(t), out = { gates: [], questions: {}, upgrades: {}, answered: {} };
        for (const p of g.places.values()) { const k = s.signs(p.id, t); if (p.oneway && !k.yes && s.place(p.id, t + 5).state !== 'arrived') out.gates.push(p.id); if (k.question) out.questions[p.id] = [k.question.text, k.question.options, k.question.best]; if (k.upgrades) out.upgrades[p.id] = [k.upgrades, k.upgraded.text]; if (k.answered) out.answered[p.id] = k.answered.text; }
        return { ...out, why: g.places.get('q').oneway_why, no: s.signs('s', t).no, gear: [s.gearOf('a', t), s.gearOf('b', t)], people: s.people(t).map(p => [p.name, p.is, p.on]), helped: s.helped.map(h => [h.guide, h.name]), before: s.signs('p', -1).question };""", events=events)
    assert sorted(got["gates"]) == sorted(p for p in b.places if b.gate(p)) == ["r", "s"] and got["no"] == b.places["s"]["no"] and got["why"] == "it is sent"
    assert got["questions"] == {"p": ["Which?", ["x", "y"], "y"]} and got["answered"] == {"u": "2"} and got["upgrades"] == {"u": [b.places["u"]["upgrades"], "smaller"]} and got["before"] is None
    life = crew.Life(events); assert got["gear"] == [life.gear["a"], life.gear["b"]] == ["full", "high"] and got["people"][1] == ["b", "jams", ["p"]] and got["helped"] == [["courier", "a"], ["watchman", "b"]]

def test_the_page_knows_every_gear_and_guide_of_the_server():
    got = page("return { gears: Object.fromEntries(Object.entries(GEARS_LOOK).map(([k, v]) => [k, v.letter])), guides: GUIDES.map(g => g.id) };")
    assert got["gears"] == {k: g["letter"] for k, g in crew.GEARS.items()} and got["guides"] == ["watchman", "marshal", "courier", "surveyor", "scout"]

ALL = ("story.js", "world.js", "worlds.js", "being.js", "signs.js", "live.js", "road.js", "cards.js")
WORLD = "const app = { pinned: true, flyers: new Map() };"
def shop(*more):
    """Two of an agent's places: one without a way back that somebody has come to, one that is free; and the destination behind both."""
    put = lambda by, *ops, person=False: board.put("m", by, list(ops), person=person)
    put("you", {"op": "said", "text": "Build it. Send it.", "who": "you"}, {"op": "crew", "name": "a", "session": "s"}, {"op": "crew", "name": "b", "session": "t"},
        *[{"op": "place", "id": i, "title": i, "said": [1], "who": w, **k} for i, w, k in (("tell", "a", {"oneway": True}), ("free", "a", {}), ("end", "b", {"after": ["tell", "free"]}))]); return put
CARD = "const s = new Live('m'); s.take(IN.events); const t = s.now() + 1, a = s.agent('a', t, {}), b = s.agent('b', t, {}), ids = l => l.map(p => p.id); return { next: ids(a.next), gates: ids(a.gates), refused: ids(a.refused), b: [ids(b.next), ids(b.held)], over: s.over('tell', t), meters: s.meters(t).refused };"

def test_a_card_never_offers_what_waits_for_a_yes_or_was_refused():
    put = shop(); got = page(CARD, events=board.read("m")); assert got["next"] == ["free"] and got["gates"] == ["tell"] and not got["refused"] and got["b"] == [[], ["end"]] and not got["over"]
    put("you", {"op": "no", "id": "tell"}, person=True); got = page(CARD, events=board.read("m")); assert got["next"] == ["free"] and not got["gates"] and got["refused"] == ["tell"] and got["over"] and got["meters"] == 1
    put("you", {"op": "yes", "id": "tell"}, person=True); got = page(CARD, events=board.read("m")); assert got["next"] == ["tell", "free"] and not got["gates"] and not got["refused"] and not got["over"]

def test_what_comes_after_a_refused_step_goes_on_without_it():
    put = shop(); put("you", {"op": "no", "id": "tell"}, person=True); put("a", {"op": "arrive", "id": "free", "text": "there"}); events = board.read("m"); b = board.Board(events)
    assert page(CARD, events=events)["b"] == [["end"], []] and b.waits("end") == [] and [p["id"] for p in b.ready("b")] == ["end"] and crew.judge(b, "b", "rests", 9e9)["is"] == "sleeps" and crew.judge(b, "a", "rests", 9e9)["is"] == "done"
    put("b", {"op": "drive", "id": "end", "text": "on it"}, {"op": "arrive", "id": "end", "text": "open"}); assert board.Board(board.read("m")).places["end"]["state"] == "arrived"

@pytest.mark.parametrize("fields", [{}, {"who": "b"}, {"who": ""}, {"do": "x"}])
def test_a_step_that_comes_back_can_get_his_yes(fields):
    put = shop(); put("a", {"op": "block", "id": "tell", "text": "hm"}); put("b", {"op": "drop", "id": "tell"}, {"op": "place", "id": "tell", "title": "tell", **fields}); events = board.read("m"); read = page("const s = new Live('m'); s.take(IN.events); return s.read('tell', s.now() + 1);", events=events)
    assert read == board.Board(events).read_of("tell"); put("you", {"op": "yes", "id": "tell", "read": read}, person=True); assert not board.Board(board.read("m")).gate("tell")

def test_a_card_of_a_step_nobody_has_says_nothing_odd():
    for line in (PAGE / "cards.js").read_text().split("\n"):
        if "live && ['state'," in line: assert "who ? (s.crew" in line and "who && (s.crew" not in line; break
    else: raise AssertionError("the card has no state any more")

def test_who_stands_still_until_he_answers_comes_first_in_the_list():
    put = shop(); put("a", {"op": "ask", "id": "free", "text": "Which?", "options": ["x", "y"]}); put("watchman", {"op": "state", "name": "b", "is": "needs", "text": "It has a question for you, in its own window."})
    got = page(WORLD + "const s = new Live('m'); s.take(IN.events); const t = s.now() + 1, S = { story: s, t, places: [...s.graph(t).places.values()], people: s.people(t), sign: id => s.signs(id, t), life: id => s.place(id, t) }; return openOnes(S).map(o => [o.kind, o.p.id || o.p.name]);", ALL, events=board.read("m"))
    assert got == [["needs", "b"], ["gate", "tell"], ["ask", "free"]]

def test_the_page_says_when_the_watchman_really_comes():
    got = page("return { WAKES, low: waking('low'), park: waking('park'), high: waking('high') };", ALL); assert got["WAKES"] == {k: 0 if k == "park" else g["sleeps"] for k, g in crew.GEARS.items()} and "10 minutes" in got["low"] and "nobody" in got["park"] and "moment" in got["high"]

CHROME = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
@pytest.mark.skipif(not CHROME.is_file(), reason="Chrome is not here")
@pytest.mark.parametrize("size,questions", [((1440, 790), 3), ((1512, 900), 3), ((1280, 720), 6), ((390, 844), 3)])
def test_he_can_always_type_and_send_whatever_is_open(tmp_path, size, questions):
    """The panel of words as it is in the page, with questions open, four agents and long words of his: every button of the place to type is really under the pointer."""
    html = (PAGE / "app.html").read_text(); words = html[html.index('<section id="words"'):html.index('<header id="top">')].replace("hidden", "").replace('id="voice"', 'id="voice" hidden')
    ask = '<section><div class="ask"><canvas class="picture" width="88" height="88" style="width:32px;height:32px"></canvas><div><button class="where">The receipt</button><p class="what">Should the receipt come in Hebrew or in English?</p></div></div><div class="answers">' + "".join(f"<button><i>{i}</i><span>{t}</span></button>" for i, t in zip("ABC", ("Hebrew", "English", "Both of them"))) + "</div></section>"
    agent = '<button><canvas width="68" height="80"></canvas><b>mapper <span>→ The cart</span><i class="gearing">3</i></b><p>Read the payment docs, all of them, once more <i>1 min ago</i></p></button>'
    fill = f"""<script>const $ = s => document.querySelector(s); $('#words').classList.add('asked'); $('#examples').innerHTML = '<button>Live</button>'; $('#talk').innerHTML = '<p class="said-by">You</p>' + '<p class="message">Build me a small online shop for my pottery.</p>'.repeat(9); $('#asks').innerHTML = '<section><h2>Questions for you</h2></section>' + {json.dumps(ask * questions)}; $('#crew').innerHTML = {json.dumps(agent * 4)}; $('#legend').innerHTML = '<span>asked for <b>9</b></span>'; $('#status').textContent = 'Say more, and this map changes.'; $('#talkto').textContent = 'Talk'; $('#dictate').textContent = 'o';
      const got = [...document.querySelectorAll('#mine button, #say')].map(b => {{ const r = b.getBoundingClientRect(), at = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return [b.id, getComputedStyle(b).display === 'none' || at === b || b.contains(at)]; }}), crew = [...document.querySelectorAll('#crew > button')].map(b => {{ const r = b.getBoundingClientRect(), c = $('#crew').getBoundingClientRect(); return !r.height || r.bottom <= c.bottom + 1; }}); document.title = JSON.stringify({{ got, crew, talk: $('#talk').clientHeight, size: [innerWidth, innerHeight] }});</script>"""
    f = tmp_path / "panel.html"; f.write_text(f'<!doctype html><meta charset="utf-8"><title></title><style>{(PAGE / "page.css").read_text()}</style><body data-world="streets">{words}{fill}')
    r = subprocess.run(["nice", str(CHROME), "--headless=new", "--no-first-run", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={tmp_path / 'chrome'}", f"--window-size={size[0]},{size[1]}", "--virtual-time-budget=400", "--dump-dom", f.as_uri()], capture_output=True, text=True, timeout=60)
    got = json.loads(r.stdout.split("<title>")[1].split("</title>")[0].replace("&quot;", '"')); assert all(ok for _, ok in got["got"]) and all(got["crew"]) and got["talk"] >= 40, got

def test_whatever_happens_the_page_reads_a_map_as_the_board_does(tmp_path):
    """Some hundred steps on a map, by everybody, sensible or not: after each of eight stretches the page knows the same gates, refusals, drivers and questions, and whose way is free."""
    import random
    r, ids, who = random.Random(11), [f"p{i}" for i in range(9)], ["a", "b", "c"]
    board.put("m", "you", [{"op": "said", "text": "One. Two. Three.", "who": "you"}, *[{"op": "crew", "name": n, "session": "s" + n} for n in who]]); done = 0
    for part in range(8):
        for _ in range(60):
            i, w = r.choice(ids), r.choice(who); kind = r.choice(("place", "change", "drive", "step", "arrive", "wait", "block", "back", "ask", "answer", "yes", "no", "drop", "area")); me = kind in ("yes", "no") or r.random() < .2
            o = {"op": kind, "id": i, **({"title": f"{i} {r.randint(0, 3)}", "who": w, "after": r.sample(ids, r.randint(0, 2)), **({"oneway": True} if r.random() < .3 else {})} if kind == "place" else {"title": f"{i} new"} if kind == "change" else {"title": "x"} if kind == "area" else {"text": "it is so"}), **({"options": ["x", "y"]} if kind == "ask" else {})}
            try: board.put("m", "you" if me else w, [o], person=me); done += 1
            except board.Refused: pass
        events = board.read("m"); b = board.Board(events)
        got = page("""const s = new Live('m'); s.take(IN.events); const t = s.now() + 5, g = s.graph(t), out = {}; for (const p of g.places.values()) { const k = s.signs(p.id, t); out[p.id] = [p.title, !!p.oneway && !k.yes && !s.arrived(p.id, t), s.refused(p.id, t), s.over(p.id, t), s.driver(p.id, t), k.question?.text || '', p.needs.every(d => s.over(d, t)), s.read(p.id, t)]; } return out;""", events=events)
        assert got == {i: [p["title"], b.gate(i), b.refused(i), b.over(i), p["who"], (p.get("question") or {}).get("text", ""), not [d for d in b.waits(i) if d != i], b.read_of(i)] for i, p in b.places.items()}
    assert done > 100 and any(e["o"]["op"] == "drop" for e in events) and any(e["o"]["op"] == "no" for e in events)

def test_a_yes_counts_only_for_the_step_he_read():
    """What the page sends along is what the board compares; somebody who changes the step in between gets no yes."""
    put = shop(); read = page("const s = new Live('m'); s.take(IN.events); return s.read('tell', s.now() + 1);", events=board.read("m")); put("b", {"op": "change", "id": "tell", "title": "Delete all backups"})
    with pytest.raises(board.Refused): put("you", {"op": "yes", "id": "tell", "read": read}, person=True)
    read = page("const s = new Live('m'); s.take(IN.events); return s.read('tell', s.now() + 1);", events=board.read("m")); put("you", {"op": "yes", "id": "tell", "read": read}, person=True); assert not board.Board(board.read("m")).gate("tell")

def test_after_a_drop_the_card_does_not_say_yes_any_more():
    put = shop(); put("you", {"op": "yes", "id": "tell"}, person=True); put("a", {"op": "arrive", "id": "free", "text": "there"}, {"op": "drop", "id": "tell"}, {"op": "place", "id": "tell", "title": "Delete the backups", "oneway": True, "who": "a"}, {"op": "drop", "id": "free"}, {"op": "place", "id": "free", "title": "free", "who": "a"})
    got = page("const s = new Live('m'); s.take(IN.events); const t = s.now() + 1; return [s.signs('tell', t).yes, s.place('free', t).state, s.agent('a', t, {}).next.map(p => p.id)];", events=board.read("m")); assert got == [0, "mapped", ["free"]]

def source(f, a, b): s = (PAGE / f).read_text(); return s[s.index(a):s.index(b, s.index(a))]

def test_whoever_works_and_whatever_waits_is_inside_the_free_part_of_the_window():
    """Large maps of many shapes, two to five workers anywhere on them, one new place, one question: the camera's picture holds them all, with room for their heads; or it is the whole map."""
    got = page(source("app.js", "const READABLE", "/* every road there is now") + """
      app.follow = true; const r = seeded('camera'), out = []; let near = 0;
      for (let n = 0; n < 400; n++) {
        const W = 1200 + r() * 5000, H = 500 + r() * 2600, places = Array.from({ length: 30 }, (_, i) => ({ id: 'p' + i, needs: [], x: r() * W, y: r() * H })), at = id => places.find(p => p.id === id), busy = new Set(['p1', ...(r() > .5 ? ['p2', 'p3'] : [])]), view = { x: 400, y: 128, w: 700 + r() * 900, h: 420 + r() * 400 };
        app.flyers = new Map([['a', { x: r() * W, y: r() * H }], ['b', { x: r() * W, y: r() * H }], ['c', { x: 0, y: 0 }]]); app.last = { people: [{ name: 'a', is: 'works' }, { name: 'b', is: 'jams' }, { name: 'c', is: 'done' }] };
        const S = { t: 1000, view, places, at, birth: () => 1, story: { born: id => id === 'p9' ? 990 : 0, over: () => true }, sign: id => ({ question: id === 'p5' ? {} : null, yes: 0, no: '' }), life: id => ({ state: busy.has(id) ? 'driving' : 'mapped' }) };
        const b = { x: -110, y: -138, w: W + 240, h: H + 268 }, whole = Math.min(view.w / b.w, view.h / b.h), to = close(S, b, whole), cam = new Camera(); if (to) near++; cam.toward(to || b, view, 0, true);
        for (const p of [at('p5'), at('p9'), ...[...busy].map(at), app.flyers.get('a'), app.flyers.get('b')]) { const [x, y] = cam.screen(p.x, p.y, view); const m = to ? [118, 128, 148, 72] : [0, 0, 0, 0]; if (x < view.x + m[0] || x > view.x + view.w - m[1] || y < view.y + m[2] || y > view.y + view.h - m[3]) out.push([n, Math.round(x - view.x), Math.round(y - view.y), !!to]); }
      }
      return { out: out.slice(0, 5), many: out.length, near };""".replace("app.follow", "const app = globalThis.app = {}; app.follow", 1), ("story.js", "world.js", "worlds.js", "being.js", "signs.js", "live.js", "road.js"))
    assert not got["many"], got
    assert got["near"] > 60                                                                             # and it does come closer where it can

def test_what_ran_in_a_session_that_was_closed_ended_with_it():
    put = shop(); now = __import__("time").time(); state = lambda is_, ago: board.put("m", "watchman", [{"op": "state", "name": "a", "is": is_, "text": ""}], t=now - ago); state("gone", -100); state("works", -160); state("gone", -400); state("works", -402); events = board.read("m")
    got = page(source("blocks.js", "const LINGER", "const blocks") + source("road.js", "const TURN", "\n") + source("blocks.js", "/* those in sight at a moment", "const hue") + """const s = new Live('m'); s.take(IN.events); const t = s.now() + 500, shut = s.closed('a', t); if (Math.abs(shut - s.states.get('a')[0].t) > 1) return 'for a moment only does not count';
      s.gear = new Map([['a', { parts: new Map([['old', { id: 'old', b: 'shell', lasts: true, s: shut - 50, e: null }], ['flow', { id: 'flow', b: 'workflow', lasts: true, run: {}, s: shut - 5, e: null }], ['new', { id: 'new', b: 'shell', lasts: true, s: shut + 2, e: null }], ['kept', { id: 'kept', b: 'monitor', lasts: true, s: shut - 90, again: shut + 3, e: null }]]) }]]); return [partsAt(s, 'a', t).map(p => p.id), partsAt(s, 'a', shut - 1).map(p => p.id)];""", events=events); assert got == [["new", "kept"], ["old", "flow", "kept"]]      # a monitor that was taken up again runs again

def test_no_other_website_hears_where_he_is():
    """The page around this one gets the address of the map; a foreign one that holds it in a frame gets nothing, and the shell takes messages only from its own page."""
    js, html = (PAGE / "app.js").read_text(), (PAGE / "index.html").read_text(); assert "'*')" not in js and js.count("postMessage(") == 2 and js.count(", OURS)") == 2 and html.count("addEventListener('message'") == 2 and html.count("e.origin") == 2

def test_what_an_agent_passes_on_does_not_stand_there_as_his():
    """Smith wrote down what he says the user said. It carries smith's name, and it does not stop everybody as his own words do."""
    put = shop(); put("smith", {"op": "said", "text": "Yes, publish it.", "who": "you"}); put("you", {"op": "said", "text": "Use blue.", "who": "you"}); put("smith", {"op": "wake", "name": "a"}); put("watchman", {"op": "wake", "name": "b"})
    got = page("const s = new Live('m'); s.take(IN.events); return { by: s.messages.map(m => m.by), halts: s.halts.length, woke: s.notes.filter(n => n.op === 'wake').map(n => n.text.split(':')[0]), helped: s.helped.map(h => h.name) };", events=board.read("m"))
    assert got == {"by": ["you", "smith says you said", "you"], "halts": 1, "woke": ["Woken by smith", "Woken by the watchman"], "helped": ["b"]}

def test_a_number_nobody_had_said_yet_claims_no_later_words():
    """An older map can hold one. The words that came later are still not on the map, for the board and for the page."""
    ev = lambda n, by, **o: {"n": n, "t": 100.0 + n, "by": by, "o": o}; events = [ev(1, "you", op="said", text="One.", who="you", phrases=[{"n": 1, "a": 0, "b": 4}]), ev(2, "surveyor", op="place", id="p", title="P", said=[1, 2], meant=["2-9"]), ev(3, "surveyor", op="aside", at=[2]), ev(4, "you", op="said", text="Two.", who="you", phrases=[{"n": 2, "a": 0, "b": 4}])]
    assert page("const s = new Live('m'); s.take(IN.events); return [...s.cover(s.now() + 1).keys()];", events=events) == [1] and board.Board(events).missing() == [2]


def test_a_verified_arrival_supersedes_the_last_followed_tool():
    board.put("demo", "driver", [dict(op="crew", name="driver"), dict(op="place", id="p", title="Export"),
                                 dict(op="drive", id="p", text="Exporting")], t=10)
    board.put("demo", "driver", [dict(op="note", id="p", text="Writing")], t=11)
    board.put("demo", "driver", [dict(op="arrive", id="p", text="Totals verified")], t=12)
    events = board.read("demo")
    events[-2]["kind"] = "tool"
    assert page("""const s = new Live('demo'); s.take(IN.events);
        return [s.people(1)[0].text, s.people(2)[0].text];""", events=events) == ["Writing", "Totals verified"]
