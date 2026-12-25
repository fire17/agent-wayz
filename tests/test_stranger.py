"""Somebody who has only the link: installing, starting, and maps without a server of one's own. Claude Code is pretended here, and nothing outside a trial folder is touched."""
import json, os, re, shutil, signal, socket, subprocess, sys, time, urllib.request
from pathlib import Path
import pytest
from agentwaze import board, cli, planner, setup

ROOT = Path(__file__).parents[1]
CLAUDE = r'''#!%s
import json, os, sys
open(%r, "w").write(json.dumps({"argv": sys.argv[1:], "stdin": sys.stdin.read(), "env": sorted(os.environ), "cwd": os.getcwd()}))
if os.path.exists(%r): print(json.dumps({"type": "result", "is_error": True, "result": "Not logged in"})); sys.exit(1)
text = '{"op":"map","title":"Coffee cart","goal":"Open on Friday"}\n{"op":"place","id":"p1","title":"Find a name","said":[1]}\n{"op":"yes","id":"p1"}\n{"op":"place","id":"p2","title":"Open the cart","after":["p1"],"said":[2]}'
print("not json"); print(json.dumps({"type": "system"}))
for i in range(0, len(text), 7): print(json.dumps({"type": "stream_event", "event": {"type": "content_block_delta", "delta": {"type": "text_delta", "text": text[i:i + 7]}}}), flush=True)
print(json.dumps({"type": "result", "is_error": False, "result": text, "usage": {"input_tokens": 5, "cache_read_input_tokens": 100, "output_tokens": 40}}))
'''


@pytest.fixture
def mac(tmp_path, monkeypatch):
    home = tmp_path / "home"; home.mkdir(); exe = tmp_path / "claude"; exe.write_text(CLAUDE % (sys.executable, str(tmp_path / "got.json"), str(tmp_path / "out"))); exe.chmod(0o755)
    monkeypatch.setattr(board, "HOME", home); monkeypatch.setenv("WAZE_CLAUDE", str(exe)); monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://somebody-elses"); monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "the-agents-own"); monkeypatch.delenv("CLAUDE_CONFIG_DIR", raising=False); return tmp_path


# ── maps without a server ───────────────────────────────────────────────────

def test_words_become_a_map_through_claude_code(mac):
    mid = board.new("I need a name. Open the cart.", "claude"); got = planner.plan(mid); b = board.Board(board.read(mid)); assert got["open"] == [] and [p["title"] for p in b.places.values()] == ["Find a name", "Open the cart"] and not b.places["p1"].get("yes")
    asked = json.loads((mac / "got.json").read_text()); a = asked["argv"]; assert "I need a name." in asked["stdin"] and a[a.index("--tools") + 1] == "" and {"-p", "--safe-mode", "--no-session-persistence"} <= set(a) and a[a.index("--model") + 1] == "sonnet"
    assert not {"ANTHROPIC_BASE_URL", "CLAUDE_CODE_SESSION_ID"} & set(asked["env"]) and "I need a name." not in " ".join(a)              # the words of a person never stand in the list of programs

def test_the_tokens_are_counted(mac): use = {}; list(planner.stream([{"role": "system", "content": "s"}, {"role": "user", "content": "u"}], usage=use)); assert use == {"prompt_tokens": 105, "completion_tokens": 40}

def test_a_model_that_is_named_is_taken(mac):
    (board.HOME / "settings.json").write_text('{"model": "haiku"}'); list(planner.stream([{"role": "user", "content": "u"}])); a = json.loads((mac / "got.json").read_text())["argv"]; assert a[a.index("--model") + 1] == "haiku"

def test_a_server_of_ones_own_comes_first(mac, monkeypatch):
    (mac / "key").write_text("k"); (board.HOME / "settings.json").write_text(json.dumps({"base": "http://127.0.0.1:9", "key_file": str(mac / "key"), "model": "m"}))
    with pytest.raises(planner.Off, match="cannot be reached"): list(planner.stream([{"role": "user", "content": "u"}]))
    assert not (mac / "got.json").exists()

def test_not_signed_in_is_said_in_words(mac):
    (mac / "out").write_text("")
    with pytest.raises(planner.Off, match="Not logged in"): list(planner.stream([{"role": "user", "content": "u"}]))

def test_nobody_waits_for_a_rest_that_nobody_wants(mac): s = planner.stream([{"role": "user", "content": "u"}]); assert next(s)["op"] == "map"; s.close()

def test_without_claude_code_it_says_what_to_do(mac, monkeypatch):
    monkeypatch.setattr(planner, "program", lambda: "")
    with pytest.raises(planner.Off, match="Claude Code is not on this Mac"): list(planner.stream([{"role": "user", "content": "u"}]))


# ── the page ────────────────────────────────────────────────────────────────

def test_it_starts_once_in_the_background_and_takes_a_free_port(tmp_path):
    env = {**os.environ, "AGENTWAZE_HOME": str(tmp_path / "w"), "PYTHONPATH": str(ROOT)}; run = lambda *a: subprocess.run([sys.executable, "-c", "from agentwaze.cli import main; main()", *a], env=env, capture_output=True, text=True, timeout=40)
    with socket.socket() as s:                                                # the first port may be somebody else's
        with __import__("contextlib").suppress(OSError): s.bind(("127.0.0.1", 8390)); s.listen()
        one = run("start", "--no-open"); assert not one.returncode, one.stderr; pid = json.loads((tmp_path / "w/server.json").read_text())["pid"]
        try:
            url = one.stdout.split("\n")[0]; assert ":8390/" not in url and "stays up" in one.stdout and urllib.request.urlopen(url, timeout=5).status == 200
            two = run("start", "--no-open"); assert two.stdout.startswith(url) and "up already" in two.stdout and json.loads((tmp_path / "w/server.json").read_text())["pid"] == pid
            busy = run("serve", url.rsplit(":", 1)[1].strip("/")); assert busy.returncode and "Traceback" not in busy.stderr and "waze start" in busy.stderr
        finally: os.kill(pid, signal.SIGTERM)

def test_the_check_up_names_what_is_missing(mac, monkeypatch):
    out = setup.doctor(); assert "Claude Code itself" in out and "Everything that is needed is there" in out; monkeypatch.setattr(planner, "program", lambda: "")
    with pytest.raises(board.Refused, match="(?s)MISSING.*claude.com"): setup.doctor()


# ── installing ──────────────────────────────────────────────────────────────

def test_installing_links_twice_the_same_and_replaces_nothing(tmp_path):
    env = {"HOME": str(tmp_path), "PATH": os.environ["PATH"], "AGENTWAZE_HOME": str(tmp_path / "w")}; run = lambda *a: subprocess.run([str(ROOT / "install.sh"), *a], env=env, capture_output=True, text=True, timeout=60).stdout
    (tmp_path / ".claude/skills/waze-theme").mkdir(parents=True); (tmp_path / ".claude/skills/waze-theme/mine").write_text("mine"); first = run()
    assert "linked" in first and "left as it is" in first and (tmp_path / ".claude/skills/waze-theme/mine").read_text() == "mine" and (tmp_path / ".claude/skills/agent-wayz/SKILL.md").is_file() and (tmp_path / ".claude/skills/waze/SKILL.md").is_file()
    assert os.path.samefile(tmp_path / ".local/bin/waze", ROOT / "bin/waze") and "linked" not in run() and "removed" in run("--remove") and not (tmp_path / ".local/bin/waze").exists() and (tmp_path / ".claude/skills/waze-theme/mine").exists()


# ── what an agent reads ─────────────────────────────────────────────────────

def test_every_command_an_agent_is_told_is_there():
    told = "\n".join((ROOT / f).read_text() for f in ("AGENTS.md", "skills/agent-wayz/SKILL.md")); known = set(re.findall(r"^  waze (\w+)", cli.__doc__, re.M)) | {"open"}
    assert (used := set(re.findall(r"\bwaze ([a-z]+)\b", told)) - {"is", "and", "tells", "shows", "also", "alone"}) <= known, used - known
    assert all((ROOT / f).exists() for f in re.findall(r"`((?:docs|skills|bin)/[\w./-]+)`", told)) and "@AGENTS.md" in (ROOT / "CLAUDE.md").read_text()

def test_the_skill_says_when_it_is_meant():
    head = (ROOT / "skills/agent-wayz/SKILL.md").read_text().split("---")[1]; assert re.search(r"^name: agent-wayz$", head, re.M) and 200 < len(re.search(r"^description: (.*)$", head, re.M)[1]) < 1024 and re.search(r'^argument-hint: ".+"$', head, re.M)
