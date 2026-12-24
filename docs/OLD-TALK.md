# Old talk becomes a map

A whole past conversation of Claude Code (a session record in `~/.claude/projects/…/SESSION.jsonl`) becomes a map, and the page plays it back from its first word.

    waze old FILE.jsonl [--id ID] [--words N]       # or: python3 -m agentwaze.oldtalk FILE.jsonl …
    python3 -m agentwaze.oldtalk --list 30          # recent conversations: how many messages of the person, how many actions
    python3 -m agentwaze.oldtalk --check FILE.jsonl ID     # is every word on the map, exactly and in order?

## What is on such a map, and from where

| On the map | From |
|---|---|
| `said`: the person's words | every line of the record that the person typed (`origin.kind` "human", or older lines with no origin that are not notices, reminders, hooks or teammates). Word for word, at the second they were sent. A typed `/command` is written the way it was typed: `/compact keep it`. |
| places, areas, ways | the planner (`planner.plan`), one message after the other, seeing only what had been said up to then: the map grows the way it would have grown live |
| `drive`, `step`, `arrive`, `block` | the agent's real actions, at their real times. Which place an action served, and whether the record shows it reached, the planner's model says (`oldtalk.ASSIGN`, through `planner.stream`). The text of a step is the action's own short description, or, when it had none, the first sentence the agent had just said |
| `crew` | the agent of the conversation, and each helper it started (`Agent`), by name. With `record`, never `session`: nobody of an old talk is woken |
| `note` at the start, `map` with `replay` at the end | that this is a replay, of which session, from when to when, how many words and actions |

Nothing the agent read, wrote or ran is taken: of an action only its kind and its description, the same as `harness.py`. Everything stays on this Mac.

## Words complete

A map line holds at most 2000 characters. A longer message is written as parts in a row (`"part": [i, n]`, and `"gap"`: the spaces that stood between two parts); joined, they are the message exactly. The page joins them back into one message. `--check` compares every message of the record with the map and names the ones that differ; `build` runs it at the end and reports `missing` (empty = complete).

## The replay

The `map` line with `replay` stops the page's clock where the conversation ended, and opening such a map starts it at its beginning, playing: the words land at their times, the planner draws, the agents drive.

