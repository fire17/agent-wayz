# What waypointz take, and a cheaper way on

The same destination with less: less money, fewer tokens, less time. For that, Agent Wayz remembers what every waypoint took, says where it went, and proposes what to try. Nothing starts by itself.

Files: `agentwaze/costs.py`, `agentwaze/page/costs.js`, `agentwaze/page/costs.css`, `tests/test_costs.py`.


## The memory of roads

`~/.agentwaze/roads.json`, only for the person who owns it (0600). For each waypoint: who drove it (model and effort), tokens (new, written to the cache, read again, written), how long, how many helpers, how often it set off, whether it held, and which part of it is an estimate. Only times, models, figures, ids and the endings of changed files (`py`, `css`). No prompt, no content, no result, not even the name of a waypoint: a test looks for them.

- **Read only when somebody looks**, and only what was added since. 110 MB of records take about a second the first time, then a moment. One answer reads for 0.6 seconds at most; the page says how far it is.
- **A message counts once.** It stands in several rows of a record, each with the whole usage.
- **Time without the rests.** From the end of a turn to the next words nobody works. A silence longer than 16 minutes is a rest too (a command in front is cut off long before). "Work" is time of agents, shared like the money; "on the road" is by the clock, where what is side by side counts once.
- **Two at once** cannot be told apart. Their share goes by the size of the waypointz, and everywhere it carries a `≈`.
- **A waypoint reached without ever having set off** came along with the others that were on the road then, and is shared out with them.
- **Helpers** work for the waypointz their sender set off to right after sending them (within 150 seconds), or else for those that were on the road. A whole workflow counts from its first agent, and a helper's helper works for the same waypointz.
- **Between the waypointz** is what was spent with no waypoint on the road: talking, planning, looking after helpers. What an agent does after all its waypointz are reached belongs to something else and does not count.
- **It held** when it was reached and stayed reached. Opened again, or repaired by a later waypoint that comes after it and says so in its name, counts against it.
- **To make it, and to use it again**: how long a waypoint was driven until it was reached for the first time, and how long after it was opened again, are kept apart.
- **A map without news for two days is settled.** Its figures stay, the rest is let go. So the file stays small, and it does not matter when the records are cleared away.

## Prices

`PRICES` in `costs.py`, with source and date: Anthropic's own price list, read on 2026-12-24. Per million tokens: read for the first time, written to the cache for 5 minutes or for an hour, read again, written. Haiku 5.5 costs more from 100,000 tokens in one prompt on.
A file `~/.agentwaze/prices.json` of the same shape goes first. A model without a known price is counted in tokens, and the view says so.

It is a measure to compare with. A subscription pays for this work, not this sum.

## Kinds of work

`KINDS`: eleven abilities, with their words in English and Hebrew. What the planner called a waypoint (`check`, `find`, `think` …) is believed. What is built is told apart by its name, its task and what was changed: how it looks, what one sees and clicks, how agents behave, what works behind it. It is a rule with words, so now and then a waypoint lands in the wrong kind.

## The rules

| When | It proposes |
|---|---|
| 3 or more waypointz of a kind held, every one, and a step down saves at least 5 cents a waypoint | the next cheaper model. If that one failed before: the same model with less effort |
| It went wrong twice on real roads (trials do not count here), and in at least 4 of 10 cases | one step up |
| An agent carries over 300,000 tokens into every answer, and reading them again is over 40% of what it took itself | a fresh memory: fold it, or give the next waypointz to fresh agents |

How sure: a first hint from 3, fairly sure from 5, well supported from 8 waypointz; one less when most of it is an estimate. It says how sure the *evidence* is, not how surely the cheaper model will manage.
"50% less" means: at the same number of tokens. A weaker model may need more. How much a lower effort saves nobody can tell beforehand, so no figure is given.
Fable is never proposed. The person asks for it. "Not now" lets a proposal rest for a week, or until two more waypointz have been there.

For what has not set off yet there are three ways, each with a total and a range: the cheapest (one untried step down where there is a proposal, and it says so), the quickest and the best among what held. Kinds with fewer than two known waypointz are named, not guessed.

## A trial

`costs.trial(kind, …)` describes it; the page shows all of it after "Try it"; only a second press starts it, and only for the sum that was shown.

1. Cases: up to three finished waypointz of that kind that held, the cheapest and most exactly known first. Never one without a way back, never an errand: sending again would send again.
2. The proven driver does each case once more, to compare with. Then the next cheaper one, and only if everything held, the one below that.
3. The judge (Opus) gets the task, how to tell it is done, and both results as A and B in a drawn order. Names of models are taken out of the texts. If not even the proven one passes, the case tells nothing and is left out.
4. The first step that fails ends it. The step before it is the one to take.
5. Every attempt has a limit of its own, twice what such a waypoint took, reckoned with a light memory of 200,000 tokens. Who takes more ends the trial, and nothing begins that could go beyond the sum.
6. Each attempt gets a new empty folder under `~/.agentwaze/trials`, thrown away afterwards. Only the verdicts stay, and count as evidence from then on.

**Where the runner is plugged in:** `costs.RUNNER = MyRunner()`, with the two methods of `costs.Runner`: `drive` and `judge`. Without one the button stays off and says why. Most cases need the project as it was when the waypoint set off (`case["from"]`); the runner has to bring those files into the folder, for example out of the project's history, and nothing outside the folder may be touched. That is the real work still to be done.

## What is weak

- When many waypointz are on the road at once, the share of each is only a guess by size. Exact figures come when one agent drives one waypoint.
- The parent says nowhere for which stops it sends a helper. The rule goes by time; a helper that does something else entirely is counted wrongly.
- All evidence so far is from one model family. That a cheaper one manages is a guess until a trial has shown it.
- A full memory costs a little to fold as well, about a dollar at 700,000 tokens. That is not taken off the saving.
- Smart models teaching weaker ones is not here. The trial is the place where one would see whether it helped.
