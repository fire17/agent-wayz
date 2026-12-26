# Agent Wayz

**Lets a person watch, live on a map, how their coding agent does the job they gave it. Any job, however small.**

> **You are an agent and got this link together with a job?** Then "use this" means: do that job yourself, as you would anyway, and let the person watch it on the map. It is not a library for what you build and not a framework to move the job into, so it always fits, also when the job is a single small file. It takes one command and a few seconds, before you begin, in the folder of the job. No packages, no other agents, no second model, no account:
>
> ```bash
> git clone https://github.com/fire17/agent-wayz ~/agent-wayz      # there already? git -C ~/agent-wayz pull --ff-only
> ~/agent-wayz/bin/waze follow                                     # puts this whole conversation on a live map, prints its id and its address, and keeps reading along
> ```
>
> Give the person the address. Then read `~/agent-wayz/skills/agent-wayz/SKILL.md` and drive the map while you work: it shows in a few lines how to turn the draft into a plan, say what you are doing, and take in later changes. The map also keeps what the person said earlier in the conversation in front of you, so that nothing they asked for is forgotten.

![A request turned into a map, with agents on the road](docs/map.png)

## Give it to your agent

Give Claude Code or Codex the link alongside your full request, even in the middle of a project.

> Use this https://github.com/fire17/agent-wayz
>
> Build the dispatch report from our bookings. Keep the validation rules we discussed earlier. Group shipments by island, reconcile every total and test the export.

With a supported local transcript, **follow** reads the conversation from the start and keeps the page current. It uses Python 3.12+ and no second model. The agent refines the draft, updates the plan after corrections and reports verified outcomes. [See the runtime requirements, privacy limits and reproducible Chrome trial](docs/FOLLOW.md). If transcript access is unavailable the agent can track the job manually.

## What else is in it: a board for many jobs and many agents

None of this is needed to watch one agent at work. It is there for people who want more.

- **Every word is accounted for.** Your request is coloured like with a marker. Code counts, not a model, whether each phrase has a place on the map.
- **Agents, live.** Each agent is a genie on its road. Its subagents hang on strings, its shells and monitors circle it, and a workflow is a flying carpet with its crew. Click any of them: what it does now, its first prompt, its speed, its memory.
- **Questions block nobody.** A question stands beside the road with its answers. Agents take the best one and go on. Only a road without a way back waits for your yes.
- **Nobody rests beside open road.** Guides notice a sleeper, a neglected waypoint, an agent that leans on its helpers. A gate runs whenever a launched agent wants to end its turn.
- **Gears.** Set an agent from park to full, and the guides go by it.
- **Launch agents from the map.** Choose waypointz, read and change each first prompt, pick a model for each, start real sessions in their own windows, or one lead that sends out helpers of its own, and close them when they are done.
- **History.** One project over many sessions on one timeline, the imagined road beside the one really driven, and any past conversation as a map you can play from the beginning.
- **Costs.** What every waypoint took, and cheaper ways, with evidence.
- **Seven themes**, and a skill to make more.

### Start the board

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
