"""Playing the past never freezes the page (blocks.js, app.js). Needs node."""
from pathlib import Path
from test_page import PAGE, home, page, pytestmark  # noqa: F401


def test_a_sign_that_lies_ahead_is_no_beat():
    src = (PAGE / "blocks.js").read_text(encoding="utf-8"); line = next(l for l in src.split("\n") if l.startswith("const beatAge"))
    got = page(line + " return [beatAge([{ last: 900 }], 100, 0), beatAge([{ last: 99 }, { last: 900 }], 100, 0), beatAge([{}], 100, 0), beatAge([{ last: 50 }, { last: 99.5 }], 100, 0)];", files=())
    assert got == [99, 1, 99, .5]                                   # 900 is still to come at 100: before, it made a circle of minus 46,000

def test_the_heartbeat_outlives_a_fault():
    src = (PAGE / "app.js").read_text(encoding="utf-8"); i = src.index("function frame(at) {"); body = src[i:src.index("\n}\n", i) + 3]
    got = page("const app = {}, ctx = { restore() {} }, octx = ctx, asked = []; globalThis.requestAnimationFrame = f => asked.push(f); console.error = () => {}; let n = 0; function picture_() { if (++n < 3) throw new Error('no circle'); }\n" + body + "\nfor (let i = 0; i < 4; i++) frame(i); return [asked.length, app.faults, app.fault, n];", files=())
    assert got == [4, 2, "no circle", 4]

def test_a_version_that_cannot_draw_is_still_never_shown():
    src = (PAGE / "app.js").read_text(encoding="utf-8"); first = src[src.index("before = t; app.touched = t;"):][:400]; assert first.index("picture_(t)") < first.index("'ready'")
