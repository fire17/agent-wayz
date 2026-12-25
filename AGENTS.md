# For an agent that was given this repository

"Use this" means: install it, open the page, and work on it so that the person can watch. Do it in this order.

1. **Put it where it can stay**, not in a temporary folder and not inside the person's project. Everything is linked to this place.

       git clone https://github.com/fire17/agent-wayz ~/agent-wayz && cd ~/agent-wayz

   If it is there already: `git -C ~/agent-wayz pull --ff-only`.

2. **`./install.sh`** links the command `waze` and the skills, then says what is there and what is missing. It downloads nothing, changes no settings and replaces nothing that is not its own. If it says that `waze` is not on the PATH, use `~/agent-wayz/bin/waze` instead.

3. **`waze start`** starts the page in the background and opens it. Tell the person the address.

4. **Read `skills/agent-wayz/SKILL.md` now, and work by it.** The skill is there by itself only in sessions that are opened from now on, so in this one you read the file. If the person has said what they want done, make a map of their exact words and drive it. If not, ask them in one sentence.

## What it touches

- `~/.agentwaze/`: the maps, the settings, the log of the page. Nothing else is written outside this folder, except the links of step 2.
- It reads the records Claude Code keeps of its own sessions on this Mac, to show what agents do. The page listens on this Mac only.
- Maps are drawn by the person's own Claude Code (`claude -p`, no tools), or by a server named in `~/.agentwaze/settings.json`. The words go there and nowhere else.
- Launching agents starts real sessions that cost real tokens: only when the person asks for it.

## If something does not work

- `waze doctor` names what is missing and how to get it.
- Launching needs `tmux` (`brew install tmux`), and a folder that the person has opened with `claude` once and trusts.
- Launched agents use the login of Claude Code. A key that stands only in your shell does not reach them; one in the settings of Claude Code does.
- Speaking and dictating need [realtalk](https://github.com/fire17/realtalk), which has a setup and an account of its own. Everything else works without it.
- `~/.agentwaze/server.log` holds what the page had to say. `./install.sh --remove` takes the links away again.

## If you change the code

`README.md` says how it is built and tested. No packages, plain Python and plain JavaScript. Run the tests before you say that something works.
