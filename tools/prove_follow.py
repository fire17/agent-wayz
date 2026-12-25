"""Run with uvx --with playwright python tools/prove_follow.py in a checkout with Chrome.
A repeatable offline integration exercise. Transcript writers are fixtures, the CLI, server,
installation, port selection, browser and changed work product are real.
"""
import csv
import json
import os
import signal
import socket
import subprocess
import tempfile
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
PRIOR = "We ship orders by ferry. 🛳️ A manifest must never contain a street address."
CHANGE = "Replace the CSV export with JSON. Keep the trip totals, sorted by island."
BRIEF = """Use this https://github.com/fire17/agent-wayz
## Read the booking file
Parse these bookings from the dispatch office. Each line has a reference, island and crates.
## Check booking references
Report duplicate references and reject empty island names or nonpositive integer counts.
## Group by island
Sum crates independently for each island and reconcile with the source total.
## Export a CSV manifest
One row per island. Use deterministic island ordering. No customer details.
## Verify the file
Read the result back and compare the figures against all original bookings before finishing.
## Booking data
""" + "".join(f"F-{n:05d}, {('Bute', 'Arran', 'Islay')[n % 3]}, {1 + n % 7}\n" for n in range(1500))


def exercise(browser, home, runtime):
    sid = str(uuid.uuid4())
    src = home / (f".claude/projects/demo/{sid}.jsonl" if runtime == "claude"
                  else f".codex/sessions/2025/05/12/rollout-2025-05-12T11-12-13-{sid}.jsonl")
    src.parent.mkdir(parents=True)
    src.with_name(src.name.replace(sid, str(uuid.uuid4()))).write_text('{"other":"UNRELATED"}\n')
    env = {"HOME": str(home), "PATH": os.environ["PATH"],
           "CLAUDE_CODE_SESSION_ID" if runtime == "claude" else "CODEX_THREAD_ID": sid}
    cmd = home / ".local/bin/waze"

    def run(*args):
        return subprocess.check_output(args, text=True, env=env, cwd=home, timeout=50)

    def record(typ, **fields):
        event = {"type": typ, "timestamp": datetime.now(timezone.utc).isoformat(), **fields}
        with src.open("a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")

    def turn(message):
        if runtime == "claude":
            record("user", sessionId=sid, uuid=str(uuid.uuid4()), message=dict(role="user", content=message))
        else:
            record("event_msg", payload=dict(type="user_message", message=message))
            record("response_item", payload=dict(type="message", role="user", content=[dict(type="input_text", text=message)]))

    def work(reply, tool, name):
        if runtime == "claude":
            record("assistant", sessionId=sid, uuid=str(uuid.uuid4()), message=dict(role="assistant", content=[
                dict(type="thinking", thinking="HIDDEN"), dict(type="text", text=reply),
                dict(type="tool_use", id=tool, name=name, input={"command": "PRIVATE"})]))
            record("user", sessionId=sid, message=dict(role="user", content=[dict(type="tool_result", content="PRIVATE")]))
        else:
            record("response_item", payload=dict(type="reasoning", summary="HIDDEN"))
            record("response_item", payload=dict(type="message", role="assistant", phase="commentary",
                                                 content=[dict(type="output_text", text=reply)]))
            record("response_item", payload=dict(type="function_call", call_id=tool, name="exec_command", arguments="PRIVATE"))
            record("response_item", payload=dict(type="function_call_output", call_id=tool, output="PRIVATE"))

    if runtime == "codex":
        record("session_meta", payload=dict(id=sid))
    turn(PRIOR)
    work("I will keep only island totals.", "first", "Read")
    turn(BRIEF)
    run(ROOT / "install.sh")
    assert (home / ".agents/skills/agent-wayz/SKILL.md").exists()
    assert (home / ".claude/skills/agent-wayz/SKILL.md").exists()
    mid, url, *_ = run(cmd, "follow", "--no-open").splitlines()
    folder = home / ".agentwaze/following" / mid

    def server():
        return json.loads((folder / "server.json").read_text())["pid"]

    try:
        assert ":8390/" not in url
        first = server()
        assert run(cmd, "follow", "--no-open").splitlines()[:2] == [mid, url] and server() == first
        page = browser.new_page()
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.goto(url)
        page.wait_for_selector("iframe")
        frame = page.frames[-1]
        frame.wait_for_function("window.LIVE && app.last?.places?.length >= 6 && app.tracking === 'Following'")
        assert frame.locator("#talk .message").all_text_contents() == [PRIOR, BRIEF]
        ids = frame.evaluate("Object.fromEntries(app.last.places.map(p=>[p.title,p.id]))")
        assert {"Check booking references", "Export a CSV manifest", "Verify the file"} <= ids.keys(), ids
        pid = ids["Export a CSV manifest"]
        run(cmd, "drive", mid, pid, "Preparing the manifest")
        rows = list(csv.reader(BRIEF.split("## Booking data\n")[1].splitlines(), skipinitialspace=True))
        assert len(set(r[0] for r in rows)) == len(rows) and all(r[1] and int(r[2]) > 0 for r in rows)
        totals = {}
        for _, island, crates in rows:
            totals[island] = totals.get(island, 0) + int(crates)
        work("All booking references are unique.", "second", "Bash")
        frame.wait_for_function("app.story.events.filter(e=>e.kind==='tool').length === 2", timeout=12000)
        turn(CHANGE)
        frame.wait_for_function("app.story.messages.length === 3 && app.last.places.some(p=>p.title.includes('Replace'))", timeout=12000)
        changed = frame.evaluate("app.last.places.find(p=>p.title.includes('Replace')).id")
        run(cmd, "reroute", mid, changed, pid, "Export a JSON manifest")
        result = home / "manifest.json"
        result.write_text(json.dumps(totals, sort_keys=True))
        got = json.loads(result.read_text())
        assert list(got) == sorted(got) and sum(got.values()) == sum(int(r[-1]) for r in rows)
        work("The JSON totals reconcile.", "third", "Write")
        run(cmd, "arrive", mid, pid, "Verified the JSON file against every booking.")
        frame.wait_for_function("id=>app.story.arrived(id,app.t) && app.last.places.some(p=>p.title==='Export a JSON manifest')", arg=pid)
        frame.wait_for_function("app.story.events.filter(e=>e.kind==='tool').length === 3")
        frame.locator("#activity").click()
        assert "The JSON totals reconcile." in frame.locator("#conversation").inner_text()
        frame.locator("#conversation button").click()
        frame.locator("#say").fill("Add a separate totals check.")
        frame.locator("#send").click()
        frame.wait_for_function("app.story.messages.length===4")
        assert "NEW WORDS from the person" in run(cmd, "sync", mid)
        page.set_viewport_size({"width": 390, "height": 844})
        page.wait_for_timeout(600)
        assert frame.evaluate("app.last.places.length > 0 && !app.faults")
        page.close()
        assert not errors, errors
        os.kill(first, signal.SIGTERM)
        time.sleep(.6)
        turn("Retain the manifest for tomorrow.")
        assert run(cmd, "follow", "--no-open").splitlines()[0] == mid and server() != first
        report = run(cmd, "sync", mid)
        assert "0 uncovered" in report and "4 chat messages" in report and "3 tool calls" in report
        text = (folder / "maps" / f"{mid}.jsonl").read_text()
        assert not any(s in text for s in ("UNRELATED", "PRIVATE", "HIDDEN", sid))
        events = [json.loads(line) for line in text.split("\n") if line]
        assert [e["o"]["text"] for e in events if e.get("kind") == "message"] == [PRIOR, BRIEF, CHANGE, "Retain the manifest for tomorrow."]
        assert [e["n"] for e in events] == list(range(1, 1 + len(events)))
        print(f"{runtime} · {len(BRIEF):,} characters · {len(rows)} bookings · {len(ids)} initial stops · {report.splitlines()[1]}")
        print(f"  {pid} · CSV → JSON · {sum(got.values())} crates · browser, live edits and restart passed")
    finally:
        try:
            os.kill(server(), signal.SIGTERM)
        except ProcessLookupError:
            pass


if __name__ == "__main__":
    with socket.socket() as busy, sync_playwright() as pw:
        try:
            busy.bind(("127.0.0.1", 8390))
            busy.listen()
        except OSError:
            pass
        chrome = pw.chromium.launch(channel="chrome")
        for engine in ("claude", "codex"):
            with tempfile.TemporaryDirectory(prefix="wayz-proof-") as tmp:
                exercise(chrome, Path(tmp), engine)
        chrome.close()
