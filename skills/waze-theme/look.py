#!/usr/bin/env python3
"""Makes the pictures to judge a theme by, and measures it.

    python3 look.py ID                 all pictures, on one sheet: OUT/ID.png
    python3 look.py ID near            one picture, large: OUT/ID-near.png   (names: see SHOTS)
    python3 look.py ID all --page DIR  another copy of the page (default: the page of this repo)

It starts a small server on port 8411 for itself, opens the real page in one hidden browser, and closes both again."""
import asyncio, functools, http.server, json, os, shutil, subprocess, sys, tempfile, threading
from pathlib import Path

HERE, PORT = Path(__file__).resolve().parent, int(os.environ.get("WAZE_LOOK_PORT", 8411))
# name: example, moment (chapter @ how far into it), how large the map is seen (0: as the page chooses it), what it is for
SHOTS = {
    "states": ("states", "0", 0, "every state a place can be in, side by side"),
    "blind": ("states", "0", 0, "the same without colours: can they still be told apart?"),
    "live": ("live", "0", 0, "as it is most of the time: agents at work now, some places long done, one just now"),
    "busy": ("busy", "0", 0, "everything the page puts on a road: jam, carpets, guides, golden roads, a genie that changes"),
    "travellers": ("travellers", "0", 0, "a genie of every maker, with sparks and gold, on a driven road, an empty one and the bare ground"),
    "near": ("cart", "drive@.42", 0, "a small map while it is driven, a message has just come in"),
    "hebrew": ("waze", "drive@.45", 0, "the large map in Hebrew, followed closely"),
    "far": ("waze", "drive@.62", -1, "the large map, all of it"),
    "close": ("cart", "drive@.6", 1.7, "zoomed in"),
    "born": ("cart", "map@.7", 0, "the map while it is being drawn"),
    "done": ("articles", "drive@.985", 0, "nearly everything is reached"),
}


def argument(name: str, other: str) -> str:
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else other


async def shoot(theme: str, only: list[str], page_dir: Path, out: Path) -> None:
    from playwright.async_api import async_playwright
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
        def end_headers(self): self.send_header("Cache-Control", "no-store"); super().end_headers()
    for i in range(90):                                     # one at a time: the Mac may be in the middle of a conversation
        try:
            server = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), functools.partial(Quiet, directory=str(page_dir))); break
        except OSError:
            if not i: print(f"port {PORT} is in use, probably by another look; waiting for it")
            await asyncio.sleep(2)
    else:
        sys.exit(f"port {PORT} did not get free. Give another one: WAZE_LOOK_PORT=…")
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(channel="chrome", headless=True)
            try:
                page = await b.new_page(viewport={"width": 1512, "height": 900}); wrong: list[str] = []
                page.on("pageerror", lambda e: wrong.append(str(e))); page.on("console", lambda m: wrong.append(m.text) if m.type == "error" and "favicon" not in m.text else None)
                await page.goto(f"http://127.0.0.1:{PORT}/app.html#streets/cart"); await page.wait_for_timeout(400)
                await page.add_script_tag(path=str(HERE / "look.js")); await page.evaluate("id => Look.wear(id)", theme); await page.wait_for_timeout(500)
                cdp = await page.context.new_cdp_session(page); made = []
                for name in only:
                    example, at, zoom, what = SHOTS[name]
                    await cdp.send("Emulation.setEmulatedVisionDeficiency", {"type": "achromatopsia" if name == "blind" else "none"})
                    await page.evaluate("([e, at, z]) => Look.go(e, at, z)", [example, at, zoom]); await page.wait_for_timeout(2700 if name == "busy" else 1700 if at != "0" or name == "live" else 500)
                    await page.evaluate("Look.still()") if name not in ("live", "busy") else None; await page.wait_for_timeout(120)
                    f = out / f"{theme}-{name}.png"; await page.screenshot(path=str(f)); made.append(f); print(f"{name:10} {what}")
                await cdp.send("Emulation.setEmulatedVisionDeficiency", {"type": "none"})
                if len(only) > 1:
                    print("\n" + await page.evaluate("Look.measure()"))
                    names = json.dumps([[f.name, SHOTS[n][3]] for f, n in zip(made, only)]); sheet = await b.new_page(viewport={"width": 1800, "height": 1140})
                    for f in made: shutil.copy(f, page_dir / f".look-{f.name}")
                    await sheet.goto(f"http://127.0.0.1:{PORT}/app.html"); await sheet.set_content(f"""<body style="margin:0;background:#888;font:13px sans-serif;display:grid;grid-template-columns:1fr 1fr;gap:6px"></body><script>for (const [f, t] of {names}) document.body.insertAdjacentHTML('beforeend', `<figure style="margin:0"><img src="http://127.0.0.1:{PORT}/.look-${{f}}" style="width:100%;display:block"><figcaption style="padding:2px 6px">${{t}}</figcaption></figure>`)</script>"""); await sheet.wait_for_load_state("networkidle")
                    await sheet.screenshot(path=str(out / f"{theme}.png"), full_page=True); [(page_dir / f".look-{f.name}").unlink(missing_ok=True) for f in made]; print("\nall together:", out / f"{theme}.png")
                print("one by one:", out / f"{theme}-NAME.png"); print("errors:", wrong[:4] or "none")
            finally:
                await b.close()
    finally:
        server.shutdown()


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1].startswith("-"):
        sys.exit(__doc__ + "\nSHOTS\n" + "\n".join(f"  {n:10} {s[3]}" for n, s in SHOTS.items()))
    try:
        import playwright  # noqa: F401
    except ImportError:
        sys.exit(subprocess.call(["nice", "uvx", "--quiet", "--with", "playwright", "python", "-u", *sys.argv]))
    asked = [a for a in sys.argv[2:] if a in SHOTS]; out = Path(argument("--out", str(Path(tempfile.gettempdir()) / "waze-look"))); out.mkdir(parents=True, exist_ok=True)
    asyncio.run(shoot(sys.argv[1], asked or list(SHOTS), Path(argument("--page", str(HERE.parents[1] / "agentwaze" / "page"))).resolve(), out))
