"""Speaks the engine's lines without realtalk: for the tests. What it should do comes as `type` lines: "tool NAME {json}", "user TEXT", "partial TEXT", "die", "asked off"."""
import json, sys
n = 0; mode = "off"; log = open(sys.argv[sys.argv.index("--profile") + 1] + ".log", "w")
def say(**d): print(json.dumps(d, ensure_ascii=False), flush=True)
say(**{"is": "ready", "v": 1, "version": "test", "name": "x", "mode": "off"})
for line in sys.stdin:
    d = json.loads(line); log.write(line); log.flush()
    if d["do"] == "mode":
        mode = d["mode"]; say(**{"is": "mode", "mode": mode, "why": ""})
        if mode != "off": say(**{"is": "mic", "open": True}); say(**{"is": "level", "v": .4})
        else: say(**{"is": "mic", "open": False})
    elif d["do"] == "type":
        n += 1; what, _, rest = d["text"].partition(" ")
        if what == "tool": name, _, args = rest.partition(" "); say(**{"is": "tool", "id": f"c{n}", "name": name, "args": json.loads(args or "{}")})
        elif what in ("user", "partial"): say(**{"is": "user", "id": f"u{n}" if what == "user" else "live", "text": rest, "done": what == "user"})
        elif what == "asked": say(**{"is": "asked", "what": "off"})
        elif what == "die": sys.exit(3)
    elif d["do"] == "result": say(**{"is": "reply", "id": d["id"], "text": json.dumps(d["output"], ensure_ascii=False)[:400], "done": True})
