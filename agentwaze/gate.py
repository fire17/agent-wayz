"""Nobody ends a turn beside open road.

A Stop hook of Claude Code: it runs each time an agent wants to end its turn, before it rests. If a waypoint of its own is begun and nobody has said how it stands, the turn goes on, and the agent is told what is open.
It gives no permission for anything. It never holds back who waits (and said so), whom the person stopped ("Wait!"), who was let rest by the person, or who has a closed road; and it says the same thing twice at most, so that nobody goes in circles.
A person who presses Esc is never held up: then this does not run at all."""
import json
import sys
import time
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).parent.parent))
from agentwaze import board, crew, guides

TWICE = 2


def open_for(session: str) -> list[tuple[str, dict]]:
    """(map, waypoint) that this session began, or could begin, and has not said a last word about."""
    out, look = [], guides.Guides()
    for f in sorted(board.files()):
        events = board.read(f.stem)
        b, life = board.Board(events), crew.Life(events)
        for name, c in b.crew.items():
            if c.get("session") != session or name in getattr(life, "calm", ()) or getattr(life, "gear", {}).get(name) == "park":
                continue
            if look.stopped(session, b, guides.Story(events), name):
                continue
            out += [(f.stem, p) for p, *_ in crew.way(b, name, time.time())["go"] if p["state"] in ("driving", "open")]            # never what the person said no to, lets be, or has not said yes to
    return out


def verdict(session: str, told: dict) -> tuple[str, dict]:
    """("" to let it rest, or what to say; what was said so far)"""
    rows = open_for(session)
    mark = "|".join(sorted(f"{m}/{p['id']}/{p['state']}/{p.get('text', '')}" for m, p in rows))
    n = told.get("n", 0) + 1 if told.get("mark") == mark else 1
    if not rows or n > TWICE:
        return "", {"mark": mark, "n": n}
    shown = "\n".join(f'- "{str(p["title"])[:90]}" ({p["id"]}) on {m}: {"begun" if p["state"] == "driving" else "open, and nothing is in its way"}' for m, p in rows[:12])
    m, p = rows[0]
    return (f"[Agent Wayz] You are about to rest, and this is still open for you:\n{shown}\n\nGo on with it now. Helpers, workflows and shells that are running are no reason to rest: do what does not need them. "
            f"If a waypoint is finished, say so: waze arrive {m} {p['id']} \"what there is now, and how you know\". If you truly cannot go on: waze wait {m} {p['id']} \"what for\", or waze block {m} {p['id']} \"why\". Then you may rest. "
            "This is only a reminder. It gives no permission for anything, and a stop or a no from the user still stands."), {"mark": mark, "n": n}


def main() -> None:
    try:
        d = json.load(sys.stdin)
        session = str(d.get("session_id") or "")
        file = board.folder().parent / "gate" / f"{session}.json"
        told = json.loads(file.read_text()) if file.is_file() else {}
        say, told = verdict(session, told)
        file.parent.mkdir(mode=0o700, exist_ok=True)
        file.write_text(json.dumps(told))
        if say:
            told |= {"t": time.time(), "ids": [f"{m}/{p['id']}" for m, p in open_for(session)]}           # for the guides: they do not say the same right after
            file.write_text(json.dumps(told))
            print(json.dumps({"decision": "block", "reason": say}))
    except Exception as why:                                          # a gate that is broken stands open
        print(f"agentwaze gate: {type(why).__name__}: {why}", file=sys.stderr)


if __name__ == "__main__":
    main()
