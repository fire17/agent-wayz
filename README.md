# Agent Wayz

**Any request becomes a road map, and AI agents drive it, live.**

![A request turned into a map, with agents on the road](docs/map.png)

Say or type what you want. A model turns it into a map: a destination, areas, and waypointz, with what depends on what and which of your exact words asked for each. Then coding agents ([Claude Code](https://claude.com/claude-code) sessions) take the roads, and you watch them drive.

## What it does

- **Every word is accounted for.** Your request is coloured like with a marker. Code counts, not a model, whether each phrase has a place on the map.
- **Agents, live.** Each agent is a genie on its road. Its subagents hang on strings, its shells and monitors circle it, and a workflow is a flying carpet with its crew. Click any of them: what it does now, its first prompt, its speed, its memory.
- **Questions block nobody.** A question stands beside the road with its answers. Agents take the best one and go on. Only a road without a way back waits for your yes.
- **Nobody rests beside open road.** Guides notice a sleeper, a neglected waypoint, an agent that leans on its helpers. A gate runs whenever a launched agent wants to end its turn.
- **Gears.** Set an agent from park to full, and the guides go by it.
- **Launch agents from the map.** Choose waypointz, read and change each first prompt, pick a model for each, start real sessions in their own windows, or one lead that sends out helpers of its own, and close them when they are done.
- **History.** One project over many sessions on one timeline, the imagined road beside the one really driven, and any past conversation as a map you can play from the beginning.
- **Costs.** What every waypoint took, and cheaper ways, with evidence.
- **Seven themes**, and a skill to make more.

## Give it to your agent

Say this to Claude Code, and then what you want done:

> Use this: https://github.com/fire17/agent-wayz

It installs it, opens the page, turns your words into a map and drives it while you watch. **If you are that agent: your instructions are in [AGENTS.md](AGENTS.md).**

## Or start it yourself

You need a Mac, Python 3.12 or newer, and Claude Code. To launch agents from the map, also `tmux`. The server and the page use no packages.

```bash
git clone https://github.com/fire17/agent-wayz ~/agent-wayz && cd ~/agent-wayz
./install.sh               # links the command and the skills, and says what is missing
waze start                 # opens the page
```

Your own Claude Code draws the maps. A server that speaks the OpenAI chat format can do it instead, and faster; name it in `~/.agentwaze/settings.json`:

```json
{"base": "https://your-model-server", "key_file": "~/.config/your-key", "model": "claude-sonnet-5-6"}
```

Then, from any agent's session:

```bash
waze new "Open a small coffee cart at the Friday market in three weeks"
waze help                  # everything an agent can say on a map
```

To talk with the map or dictate to it, install [realtalk](https://github.com/fire17/realtalk). It runs as an engine of its own, with this app's tools and nothing else.

## How it is built

A map is one file of events, `~/.agentwaze/maps/ID.jsonl`; everything on the page comes from it. Pages, agents, guides and the planner all write the same small language: [docs/LANGUAGE.md](docs/LANGUAGE.md). The server is plain Python and listens on this Mac only. The page updates itself without a reload, and a version that cannot draw is never shown.

More: [themes](docs/THEMES.md) · [history](docs/HISTORY.md) · [costs](docs/COSTS.md) · [a second look at finished work](docs/EYES.md) · [old conversations as maps](docs/OLD-TALK.md)

```bash
uvx --python 3.14 --with pytest python -m pytest -q tests      # no model, no real session, no microphone
python3 tools/release.py check .                               # and in a real browser, playing the past of every map
```

**Good to know.** It is young, and made for one person on one Mac. It reads Claude Code's own session records, on this Mac only; what it shows of them is described in [docs/LANGUAGE.md](docs/LANGUAGE.md). Launching agents starts real sessions that spend real tokens. It is not affiliated with Waze.

MIT License.
