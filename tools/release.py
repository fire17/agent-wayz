"""A new version of Agent Wayz goes into the open window in one safe step.

  python3.14 tools/release.py check FOLDER     does it hold? All tests, and does the page really start in a browser, on a harmless copy of the maps. Changes nothing
  python3.14 tools/release.py go FOLDER        the same, and then puts it in place: a copy of the old one is kept, the program goes first, the page only when the new server answers
  python3.14 tools/release.py back             the version before this one again

It says no while somebody dictates or talks: the server never renews itself then, and a new page would stand before an old server.
Needs uvx, node and Chrome on this Mac; Agent Wayz itself does not."""
import asyncio
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

LIVE = Path(__file__).resolve().parent.parent
HOME = Path(os.environ.get("AGENTWAZE_HOME") or Path.home() / ".agentwaze")
PARTS = ("tests", "docs", "skills", "bin", "tools")
NOT = shutil.ignore_patterns("__pycache__", ".pytest_cache")
SHARED = "docs/SHARED.md"                                          # another agent writes in the live one


def no(why: str):
    sys.exit(f"NOT DONE: {why}")


def harmless(home: Path) -> None:
    """The maps, without the sessions in them: the guides of a trial must never write to anybody."""
    shutil.rmtree(home, ignore_errors=True)
    (home / "maps").mkdir(parents=True, mode=0o700)
    os.chmod(home, 0o700)
    for p in (HOME / "maps").glob("*.jsonl"):
        rows = []
        for line in p.read_text(encoding="utf-8").split("\n"):
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if e["o"].get("session"):
                e["o"]["session"] = f"trial-{e['o'].get('name')}"
            rows.append(json.dumps(e, ensure_ascii=False))
        (home / "maps" / p.name).write_text("\n".join(rows) + "\n", encoding="utf-8")


LOOK = """() => { const c = document.querySelector('#map'), d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data, n = new Set(); for (let i = 0; i < d.length; i += 4 * 997) n.add(d[i] >> 4 << 8 | d[i + 1] >> 4 << 4 | d[i + 2] >> 4);
  return { board: app.board, places: app.last?.places?.length || 0, colours: n.size }; }"""


# the whole past of a map, moment by moment, with shells, monitors and helpers that come and go, in every look there is: nothing in it may fail to be drawn
PAST = """all => { const s = app.story, end = s.end, was = [app.t, app.pinned], own = app.world.id, looks = all ? WORLDS.map(w => w.id) : [own], few = []; app.pinned = false; s.gear ||= new Map(); let fault = '';
  for (const n of s.crew) { const g = s.gear?.get(n) || {}; g.parts ||= new Map(); s.gear?.set(n, g); const kinds = ['shell', 'monitor', 'helper']; for (let i = 0; i < 24; i++) { const at = end * i / 24; g.parts.set('trial' + i, { id: 'trial' + i, b: kinds[i % 3], text: 'trial', s: at, e: i % 4 ? at + end / 9 : null, lasts: i % 4 === 0, last: i % 3 === 1 ? s.t0 + end : 0 }); } }
  for (const look of looks) { let drawn = 0; if (app.world.id !== look) setWorld(look); for (let i = 0; i <= 160 && !fault; i++) { app.t = end * i / 160; app.now += .05; app.playing = false; try { before = 0; app.touched = 1e12; picture_(60); drawn += +(app.last?.t === app.t); } catch (why) { fault = `${why.message} at ${Math.round(app.t)} of ${Math.round(end)} s in the look ${look}`; } } if (!fault && drawn < 100) few.push(`${look} drew only ${drawn} pictures`); }
  for (const n of s.crew) for (const k of [...(s.gear?.get(n)?.parts?.keys() || [])]) if (String(k).startsWith('trial')) s.gear.get(n).parts.delete(k);
  if (app.world.id !== own) setWorld(own); [app.t, app.pinned] = was; before = performance.now() - 20; return fault || (app.faults ? app.fault : '') || few.join(', '); }"""


async def starts(folder: str, home: str, port: int, shots: str) -> None:
    """Runs inside uvx, where there is a browser."""
    from playwright.async_api import async_playwright
    server, bad = subprocess.Popen(["bin/waze", "serve", str(port)], cwd=folder, env={**os.environ, "AGENTWAZE_HOME": home, "REALTALK_PRETEND": "1"}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL), []
    try:
        await asyncio.sleep(3)
        async with async_playwright() as p:
            browser = await p.chromium.launch(channel="chrome", headless=True)
            for w, h in ((1512, 900), (1280, 800), (390, 844)):
                page = await browser.new_page(viewport={"width": w, "height": h})
                page.on("pageerror", lambda e: bad.append(str(e)[:200]))
                page.on("response", lambda r: bad.append(f"{r.status} {r.url.split('?')[0]}") if r.status >= 400 else None)
                await page.goto(f"http://127.0.0.1:{port}/")
                await page.wait_for_timeout(4500)
                view = page.frames[-1]
                for m in await view.evaluate("[...app.boards.keys()].slice(0, 6)"):
                    await view.evaluate("m => show(m)", m)
                    await page.wait_for_timeout(2500)
                    got = await view.evaluate(LOOK)
                    await page.screenshot(path=f"{shots}/{w}-{m}.png")
                    if fault := await view.evaluate(PAST, w == 1512):
                        bad.append(f"playing the past of {m} at {w} wide: {fault}")
                    if got["places"] < 1 or got["colours"] < 12:
                        bad.append(f"no map to be seen: {m} at {w} wide, {got}")
                    print(f"  {w:>4} wide  {m[:34]:<34} {got['places']} waypointz")
                await page.close()
            await browser.close()
    finally:
        server.terminate()
    print("\n".join(dict.fromkeys(bad)) if bad else "STARTS")


def check(new: Path) -> None:
    gone = [str(p.relative_to(LIVE)) for d in ("agentwaze", *PARTS) for p in (LIVE / d).rglob("*") if p.is_file() and not {"__pycache__", ".pytest_cache"} & set(p.parts) and not (new / p.relative_to(LIVE)).exists()]
    if gone:
        print("the new one no longer has:", ", ".join(gone[:12]))
    got = subprocess.run(["nice", "uvx", "--quiet", "--python", "3.14", "--with", "pytest", "python", "-m", "pytest", "-q", "tests"], cwd=new, capture_output=True, text=True)
    print(got.stdout.strip().splitlines()[-1] if got.stdout.strip() else got.stderr[-300:])
    if got.returncode:
        no("tests fail")
    home, shots = HOME / f"trial-{os.getpid()}", HOME / "trial-pictures" / str(os.getpid())          # two can check at the same time
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    for old in (HOME / "trial-pictures").glob("*"):               # pictures of a day ago are of no use to anybody
        if time.time() - old.stat().st_mtime > 86400:
            shutil.rmtree(old) if old.is_dir() else old.unlink()
    harmless(home)
    shutil.rmtree(shots, ignore_errors=True)
    shots.mkdir(mode=0o700, parents=True)
    got = subprocess.run(["nice", "uvx", "--quiet", "--with", "playwright", "python", __file__, "starts", str(new), str(home), str(port), str(shots)], capture_output=True, text=True, timeout=900)
    print(got.stdout.rstrip())
    shutil.rmtree(home, ignore_errors=True)
    if not got.stdout.rstrip().endswith("STARTS"):
        no("the page does not start properly in a browser" + (f": {got.stderr.strip()[-400:]}" if got.returncode else ""))
    print("pictures to look at:", shots)


def address() -> str:
    try:
        return json.loads((HOME / "server.json").read_text())["url"].split("?")[0].rstrip("/")
    except (OSError, ValueError, KeyError):
        no("the page is not running: waze serve")


def talking() -> str:
    with urllib.request.urlopen(f"{address()}/events?key={(HOME / 'key').read_text().strip()}", timeout=6) as r:
        end = time.time() + 5
        while time.time() < end:
            line = r.readline().decode()
            if line.startswith("data:") and isinstance(v := json.loads(line[5:]).get("voice"), dict):
                return (v.get("state") or v).get("mode") or "?"
    return "?"


def place(new: Path, keep: bool = True) -> None:
    if (mode := talking()) != "off":
        no(f"voice is {mode!r}. Turn dictation or talk off on the page first")
    if keep:
        old = HOME / "before" / time.strftime("version-%Y%m%d-%H%M%S")
        for d in ("agentwaze", *PARTS):
            if (LIVE / d).is_dir():
                shutil.copytree(LIVE / d, old / d, ignore=NOT)
        (HOME / "before" / "last").write_text(str(old))
        print("the old one is kept in", old)
        if (LIVE / SHARED).is_file():
            shutil.copy2(LIVE / SHARED, new / SHARED)
    log = HOME / "server.log"
    lines = len(log.read_text().splitlines()) if log.is_file() else 0
    subprocess.run(["rsync", "-a", "--checksum", "--exclude=__pycache__", "--exclude=page", f"{new}/agentwaze/", f"{LIVE}/agentwaze/"], check=True)
    for _ in range(80):
        time.sleep(.5)
        if log.is_file() and len(log.read_text().splitlines()) > lines:
            break
    else:
        no("the program is in place, but its server did not renew itself, so the page was left as it was. Look into server.log")
    time.sleep(1)
    subprocess.run(["rsync", "-a", "--checksum", f"{new}/agentwaze/page/", f"{LIVE}/agentwaze/page/"], check=True)
    for d in PARTS:
        if (new / d).is_dir():
            subprocess.run(["rsync", "-a", "--checksum", "--exclude=__pycache__", "--exclude=.pytest_cache", f"{new}/{d}/", f"{LIVE}/{d}/"], check=True)
    for f in ("README.md", "PRODUCT.md"):
        if (new / f).is_file():
            shutil.copy2(new / f, LIVE / f)
    print("IN THE WINDOW SINCE", time.strftime("%H:%M:%S"))


if __name__ == "__main__":
    match sys.argv[1:]:
        case ["starts", folder, home, port, shots]:
            asyncio.run(starts(folder, home, int(port), shots))
        case ["check", folder]:
            check(Path(folder).resolve())
        case ["go", folder]:
            check(Path(folder).resolve())
            place(Path(folder).resolve())
        case ["back"]:
            place(Path((HOME / "before" / "last").read_text()), keep=False)
        case _:
            sys.exit(__doc__)
