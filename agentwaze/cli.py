"""waze: Agent Wayz from the command line, for people and for agents.

  waze                              every map, and where it stands
  waze MAP                          one map: its places, who has them, what is ready to be driven
  waze follow                      import this conversation and keep its own local page live
                                   [--runtime claude|codex] [--as NAME] [--no-open] [--manual reads stdin]
  waze sync MAP                    catch up, check coverage and show waypoint IDs
  waze reroute MAP NEW EXISTING "TITLE"    fold a new draft into an unfinished waypoint and keep both sets of phrases
  waze phrases MAP                 numbered words on a followed map
  waze pause MAP                   stop reading the transcript. Run follow again to resume
  waze update MAP -                add missing words from stdin to a followed map
  waze new "WORDS"                  words become a map        (--as NAME, --id ID, --no-plan)
  waze say MAP "MORE WORDS"         more words change it. They go on as "NAME says the user said": as the person's own count only their words on the page or by voice

An agent at work, with a word about what it is doing. Everybody sees it at once:
  waze drive  MAP PLACE             I am on my way there
  waze step   MAP PLACE "TEXT"      what I am doing now, in a few plain words
  waze wait   MAP PLACE "TEXT" [--on PLACE]    I can only go on when something else is there. Then nobody wakes me before
  waze arrive MAP PLACE "TEXT"      I am there: what there is now, and how I know it works
  waze block  MAP PLACE "TEXT"      this road is closed, and why
  waze back   MAP PLACE "TEXT"      open it again

A question never stops the work. Ask it here, get every good answer ready, take the best one, and go on:
  waze ask     MAP PLACE "QUESTION" --options "A" "B" [--best "A"]    2 to 4 short answers. The person chooses on the page, any time
  waze answer  MAP PLACE "TEXT"     it is settled, or was needless: the question goes away
  waze upgrade MAP PLACE "TEXT"     a reached waypoint is better now: what, and how I know
A one-way place (no way back: publishing, deleting, spending, writing to people) opens only when the person says yes on the page. What they said no to stays closed. Mark one:
  waze op MAP '{"op":"change","id":"PLACE","oneway":true,"oneway_why":"it goes to customers"}'

  waze crew MAP NAME [--session ID] [--does "TEXT"]    who takes part; with a session, what it does is shown by itself
  waze wake MAP NAME                 wake one that sleeps on the way
  waze brief MAP WAYPOINT                all that somebody who takes this waypoint on has to know: the job, the words behind it, the chain, who else is at work
  waze launch MAP WAYPOINT … --why "WORDS"     a new Claude session of its own for each, in its own window (--model opus|sonnet|haiku), or with --lead one that leads them all and sends out helpers of its own. WORDS: what the person said that asks for it
  waze close MAP WAYPOINT …          close those windows when their waypoint is reached. The conversations are kept
  waze op MAP 'JSON' …              anything else in the map language: place, change, drop, area, way, aside, note (docs/LANGUAGE.md); - reads lines
  waze old FILE.jsonl [--id ID] [--words N]    a whole past conversation of Claude Code becomes a map, with a replay of what happened (oldtalk.py)
  waze eyes [on|off|look MAP PLACE] [--yes]    a second, smart look at what is reached: off until the person turns it on, its price shown first
  waze like MAP WAYPOINT             what was reached before, on any map, that is like it (again.py)
  waze start [--no-open]            the page: starts it in the background if it is not running yet, says where it is, and opens it
  waze serve [PORT] | open          the page, in this terminal · opens the one that runs
  waze doctor                       is everything there that is needed, and what to do if not

Who you are: --as NAME, or your session if the crew knows it.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request

from . import board, crew, guides, planner


def flag(args: list[str], name: str, default: str = "") -> str:
    if name in args:
        i = args.index(name)
        if i + 1 >= len(args):
            raise board.Refused(f"{name} needs a value")
        value = args[i + 1]
        del args[i:i + 2]
        return value
    return default


def many(args: list[str], name: str) -> list[str]:
    """Everything after a flag, up to the next one."""
    if name not in args:
        return []
    i = args.index(name)
    j = next((k for k in range(i + 1, len(args)) if args[k].startswith("--")), len(args))
    values = args[i + 1:j]
    del args[i:j]
    return values


def serve_(path: str, ask: dict) -> dict:
    """Ask the server that runs, as its own page does."""
    try:
        url, key = json.loads((board.HOME / "server.json").read_text())["url"].split("?")[0].rstrip("/"), (board.HOME / "key").read_text().strip()
        with urllib.request.urlopen(urllib.request.Request(f"{url}/{path}?key={key}", data=json.dumps(ask).encode(), headers={"Content-Type": "application/json"}), timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise board.Refused(json.load(e).get("error", "the server said no")) from None
    except (OSError, ValueError):
        raise board.Refused("the page is not running: waze serve") from None


def show(mid: str) -> str:
    ev = board.read(mid)
    if not ev:
        raise board.Refused(f"there is no map {mid!r}. There are: {', '.join(m['id'] for m in board.maps()) or 'none yet'}")
    b, out, life = board.Board(ev), [], crew.Life(ev)
    out.append(f"{b.title or mid}: {b.goal}")
    for p in b.places.values():
        waits = [d for d in b.waits(p["id"]) if d != p["id"]]
        state = "refused" if b.refused(p["id"]) else p["state"] if p["state"] != "open" else f"waits for {', '.join(waits)}" if waits else "waits for a yes" if b.gate(p["id"]) else "READY"
        out.append(f"  {p['id']:<6} {state:<22} {p['who'] or '-':<14} {p['title']}" + (f"  · {board.short(p['text'], 90)}" if p.get("text") else ""))
        if b.refused(p["id"]) and not p.get("oneway"):
            out.append(f"         the person said no: {p['no']}")
        if p.get("oneway"):
            says = f"the person said no: {p['no']}" if p.get("no") else "done" if p["state"] == "arrived" else "the person said yes" if p.get("yes") else "nobody goes there before the person says yes"
            out.append(f"         one-way{' (' + p['oneway_why'] + ')' if p.get('oneway_why') else ''}: {says}")
        if q := p.get("question"):
            out.append(f"         question: {q['text']}  [{' | '.join(a + ' (best)' * (a == q['best']) for a in q['options'])}]")
        if w := p.get("word"):
            out.append(f"         the person answered: {w['text']}")
        if p.get("upgrades"):
            out.append(f"         upgraded {p['upgrades']}x, last: {board.short(p['upgraded']['text'], 90)}")
    for name in b.crew:
        s, g = life.states.get(name) or {}, life.gear[name]
        out.append(f"  {name}: {s['is'] + '. ' + s['text'] if s else 'no news yet.'}".rstrip() + f"  · gear {g} ({crew.GEARS[g]['letter']})")
    if b.missing():
        out.append(f"  not on the map yet: phrases {b.missing()}")
    return "\n".join(out)


def mine(mid: str) -> str:
    """The one of the crew whose own session this command runs in."""
    sid = os.environ.get("CLAUDE_CODE_SESSION_ID", "")
    return next((c["name"] for c in board.Board(board.read(mid)).crew.values() if sid and c.get("session") == sid), "")


def signed(name: str) -> str:
    """Nobody is the person here, or one of the guides: what is written from the command line carries the name of who wrote it."""
    if board.line_of(name, "a name").lower() in board.NAMES:
        raise board.Refused(f'"{name}" cannot sign here. Only the page and the voice speak as the person. Leave --as out, or give your own name; what the person said to you goes on as your report of it')
    return name


def me(mid: str, name: str) -> str:
    return signed(name or mine(mid) or os.environ.get("WAZE_AS", "") or "someone")


def heard(mid: str, name: str, wrote: int = 1) -> list[str]:
    """What the person said and decided since this agent last wrote, before the `wrote` events it has just written."""
    ev, out = board.read(mid), []
    b = board.Board(ev)
    before = max((e["n"] for e in ev[:len(ev) - wrote] if e["by"] == name and not e.get("source") and not e["o"].get("draft") and e["o"]["op"] not in ("said", "crew")), default=0)        # these two show it nothing
    title = lambda o: (b.places.get(o["id"]) or {}).get("title", o["id"])
    for e in ev:
        o = e["o"]
        if e["n"] <= before or e["by"] == name:
            continue
        if o["op"] == "said" and o.get("direct") != name:
            who = o.get("who") or e["by"]
            out.append(f'NEW WORDS from the person: {o["text"]}' if guides.own(e) else f'{o.get("direct") or e["by"]} says the person said: {board.quoted(o["text"])}' if who == board.YOU else f'WORDS of {who}: {board.quoted(o["text"])}')
        elif o["op"] == "answer":
            out.append(f'ANSWER from the person at "{title(o)}": {o["text"]}' if e["by"] == board.YOU else f'{e["by"]} settled the question at "{title(o)}": {board.quoted(o["text"])}')
        elif o["op"] == "take":
            out.append(f'ANOTHER ROAD, chosen by the person, to "{title(o)}": {o["way"]}')
        elif o["op"] in ("yes", "no"):
            out.append(f'{o["op"].upper()} from the person to "{title(o)}"' + (f': {o["text"]}' if o.get("text") else ""))
        elif o["op"] == "gear" and o["name"] == name:
            out.append(crew.GEARS[o["gear"]]["says"])
    return out


def run(args: list[str]) -> str:
    from . import follow
    who = flag(args, "--as")
    if args and args[0] == "follow":
        runtime = flag(args, "--runtime")
        if set(args[1:]) - {"--no-open", "--manual"}:
            raise board.Refused("waze follow [--runtime claude|codex] [--as NAME] [--no-open] [--manual]")
        return follow.start(runtime, signed(who) if who else "", sys.stdin.read() if "--manual" in args else None, "--no-open" not in args)
    if args:
        mid = args[0] if follow.MAP.fullmatch(args[0]) else args[1] if len(args) > 1 else ""
        if follow.MAP.fullmatch(mid) and (board.HOME / "following" / mid / follow.BINDING).is_file():
            with follow.scoped(mid):
                state = follow.read()
                if state["runtime"] != "manual":
                    from . import conversation
                    if conversation.identity(state["runtime"])[1] != state["sid"]:
                        raise board.Refused("this map belongs to another session")
                name = who or state["name"]
                if args[0] == "pause":
                    with board.alone(mid):
                        follow.save({**follow.read(), "paused": True})
                    return "Paused. This map stays here. Resume with waze follow in the same session."
                if args[0] == "update" and args[2:] == ["-"]:
                    follow.update(mid, sys.stdin.read())
                    return follow.report(mid)
                if args[0] == "phrases":
                    return "\n".join(f"[{p['n']}] {e['o']['text'][p['a']:p['b']]}" for e in board.read(mid)
                                     if e["o"]["op"] == "said" for p in e["o"]["phrases"])
                if args[0] == "reroute" and len(args) == 5:
                    follow.reroute(mid, *args[2:])
                    return follow.report(mid)
                if args[0] == "sync":
                    status = follow.poll()
                    if status != "Paused":
                        with board.alone("start"):
                            status += " · " + follow.setup.start(False).splitlines()[0]
                    return "\n".join([status, follow.report(mid), *heard(mid, name, 0), *follow.loose(mid)])
                if args[0] in (*board.DRIVE, "ask", "answer", "upgrade", "op", "brief", mid):
                    said = command(args, name)
                    return said if args[0] == "brief" else "\n".join([said, *follow.loose(mid)])
                raise board.Refused("this local conversation accepts sync, pause, update MAP -, and waypoint operations")
        if args[0] in ("sync", "pause", "update", "reroute", "phrases"):
            raise board.Refused("expected an existing followed map ID. Use waze follow")
    return command(args, who)


def command(args: list[str], who: str) -> str:
    if not args:
        rows = board.maps()
        return "\n".join(f"{m['id']:<34} {m['arrived']}/{m['places']} reached, {m['driving']} driving{', ' + str(m['blocked']) + ' blocked' if m['blocked'] else ''}  {m['title']}" for m in rows) or 'no maps yet. Try: waze new "what you want"'
    do, *rest = args
    if do in ("-h", "--help", "help"):
        return __doc__.strip()
    if do == "old" and rest:                                          # alone it is the name of a map
        from . import oldtalk
        return oldtalk.main(rest)
    if do == "eyes":
        from . import eyes
        return eyes.run(rest, who)
    if do == "like":
        from . import again
        return again.told(rest[0], rest[1]) or "Nothing like it was reached yet."
    if do in ("start", "doctor"):
        from . import setup
        return setup.start("--no-open" not in rest) if do == "start" else setup.doctor()
    if do == "serve":
        from . import server
        server.serve(int(rest[0]) if rest else 8390)
        return ""
    if do == "open":
        subprocess.run(["open", json.loads((board.HOME / "server.json").read_text())["url"]], check=True)
        return "opened"
    if do == "new":
        mid, plan = flag(rest, "--id"), "--no-plan" not in rest
        text = " ".join(r for r in rest if r != "--no-plan")
        if text == "-":
            text = sys.stdin.read()
        mid = board.new(text, signed(who or os.environ.get("WAZE_AS", "") or "someone"), mid)
        return f"{mid}\n" + (json.dumps(planner.plan(mid)) if plan else "not planned yet")
    if do == "say":
        mid, text = rest[0], " ".join(rest[1:])
        board.put(mid, me(mid, who), [{"op": "said", "text": sys.stdin.read() if text == "-" else text, "who": board.YOU, "direct": mine(mid) or None}])       # from an agent's window: that one heard it already
        return json.dumps(planner.plan(mid))
    if do == "crew":
        o = {"op": "crew", "session": flag(rest, "--session") or None, "does": flag(rest, "--does") or None, "name": rest[1]}
        board.put(rest[0], signed(who or rest[1]), [o])
        return "ok"
    if do == "wake":
        return guides.Guides().wake(rest[0], rest[1], by=me(rest[0], who))
    if do == "gear":
        life = crew.Life(board.read(rest[0])) if rest else None
        now = f" {rest[1]} is in gear {life.gear[rest[1]]} now: {crew.GEARS[life.gear[rest[1]]]['says'].split('. ', 1)[1]}" if len(rest) > 1 else ""
        raise board.Refused("only the person sets gears, on the page or by voice. If another gear would suit the work better, say so and go on in this one." + now)
    if do in ("yes", "no"):
        raise board.Refused("a yes or a no is the person's own, given on the page or by voice. Get everything ready up to that place, and go on with the rest.")
    if do in ("ask", "answer", "upgrade"):
        options, best = many(rest, "--options"), flag(rest, "--best")
        if len(rest) < 3:
            raise board.Refused(f'waze {do} MAP PLACE "TEXT"' + (' --options "A" "B"' if do == "ask" else ""))
        mid, pid, name = rest[0], rest[1], me(rest[0], who)
        board.put(mid, name, [{"op": do, "id": pid, "text": " ".join(rest[2:])} | ({"options": options, "best": best} if do == "ask" else {})])
        out, b = ["ok", *heard(mid, name)], board.Board(board.read(mid))
        if do == "ask":
            ready = ", ".join(p["id"] for p in b.ready(name) if p["id"] != pid)
            rest_ = "Go on with the rest" + (f": {ready}" if ready else "")
            out.append(f"There is no way back from here, so this waypoint waits for the person. Get every answer ready up to it. {rest_}" if b.places[pid].get("oneway") else
                       f"Do not wait for the answer. Take the best one{f' ({best})' if best else ''}, get the others ready so that the choice only switches between them, and leave the question standing. {rest_}")
        return "\n".join(out)
    if do == "brief":
        from . import launch
        ev = board.read(rest[0])
        return launch.prompt(board.Board(ev), ev, rest[1], mid=rest[0], name=who)
    if do in ("launch", "close"):
        from . import launch
        why, model, by = flag(rest, "--why"), flag(rest, "--model", "opus"), me(rest[0], who)
        if by == "someone":
            raise board.Refused("say who you are: --as NAME")
        if do == "launch" and by != "you" and not why.strip():
            raise board.Refused("agents are launched only when the person asked for it: --why \"their words\"")
        how = launch.LEAD if "--lead" in rest else ""
        ask = {"map": rest[0], "stops": [s for s in rest[1:] if s != "--lead"], "by": by, "how": how}
        if do == "close":
            return serve_("stops", {**ask, "do": "close"})["told"]
        plan = serve_("stops", {**ask, "do": "plan"})
        if left := [f"{r['title']}: {r['left']}" for r in plan["stops"] if r["left"]]:
            raise board.Refused("nothing was started. " + " · ".join(left))
        sent = f'{by}, who coordinates this work, launched you, because the person asked for it in these words: "{" ".join(why.split())[:600]}".'
        rows = serve_("stops", {**ask, "do": "launch", "model": model, "prompts": {k: t if by == "you" else t.replace(launch.CHOSE[0], sent).replace(launch.CHOSE[1], sent) for k, t in [*((r["id"], r["prompt"]) for r in plan["stops"]), *([(how, plan["lead"]["prompt"])] if how else [])]}, "names": {r["id"]: r["name"] for r in plan["stops"]}})["rows"]
        return "\n".join(f"{r['name']}: {r['title']} · {r['state']} {r['open'] or ''}" for r in rows if set(launch.of(r)) & set(ask["stops"]) and r["map"] == rest[0] and r["state"] != "done")
    if do in board.DRIVE:
        on = [flag(rest, "--on")] if "--on" in rest else None
        if len(rest) < 2:
            raise board.Refused(f"waze {do} MAP PLACE")
        ev, told = board.put(rest[0], me(rest[0], who), [{"op": do, "id": rest[1], "text": re.sub(r"\s+--as \S+$", "", " ".join(rest[2:])), "on": on}])
        b = board.Board(board.read(rest[0]))
        ready = [p["id"] for p in b.ready(me(rest[0], who))]
        told += heard(rest[0], me(rest[0], who))
        return "\n".join(["ok", *told] + ([f"ready for you next: {', '.join(ready)}"] if do == "arrive" and ready else []))
    if do == "op":
        lines = sys.stdin.read().split("\n") if rest[1:] == ["-"] else rest[1:]
        ops = [json.loads(line) for line in lines if line.strip()]
        if own := {o.get("op") for o in ops if isinstance(o, dict)} & {"state", "wake", "calm", "told"}:
            raise board.Refused(f"{', '.join(sorted(own))}: written by the map itself, or by the person on the page. Nobody else says who sleeps, or who was told what")
        ev, told = board.put(rest[0], me(rest[0], who), ops)
        return "\n".join([f"{len(ev)} done", *told, *heard(rest[0], me(rest[0], who), len(ev))])
    return show(do)


def main() -> None:
    try:
        out = run(sys.argv[1:])
        if out:
            print(out)
    except OSError as why:
        sys.exit(f"waze: {why.strerror or 'local file or page unavailable'}")
    except (board.Refused, planner.Off) as why:
        sys.exit(f"waze: {why}")
    except (IndexError, ValueError, KeyError) as why:
        sys.exit(f"waze: not understood ({why}). waze help")
    except KeyboardInterrupt:
        pass
