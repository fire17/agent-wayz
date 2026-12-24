# Smart eyes, simple hands

When an agent says it reached a waypoint, a second, smart model takes a short look about twenty seconds later. It checks two things:

1. **Words**: does what is there answer the exact words that asked for this waypoint? The person's words count more than the job a planner wrote.
2. **Proof**: did the agent show how it saw it working, and do the facts agree?

The verdict (`pass`, `doubt` or `miss`, with one sentence for each check and what is missing) goes on the map as a note by `smart-eyes`.
It is information only: it starts nothing and stops nobody.

**Simple hands.** Before any model is called, plain code collects the facts: for every path the report names, whether it exists, how big it is, and whether it
changed after the agent set out. Nothing inside a file is read or sent.

## Off until you turn it on

    waze eyes                         on or off, the model, what one look costs, and what today cost
    waze eyes on                      shows the price only
    waze eyes on --yes                turns it on, from now on (nothing reached before is looked at)
    waze eyes off
    waze eyes look MAP PLACE [--yes]  one look now; without --yes only its price

 Settings are in `~/.agentwaze/eyes.json`: `model` (default `claude-opus-5-5`,
or `eyes_model` in settings.json), `per_day` (at most this many dollars a day for the looks it starts itself, default 1), and `price` (dollars a million
tokens in and out, to replace the guess by model family). Prices are API prices, not what a plan really charges.

The model is only called through `planner.stream`.


## Not yet

- On the page the verdict shows as a plain note. A mark on the waypoint itself is the page's work.
- It looks at every waypoint reached, not only those of simple models: the map does not yet know which model each agent runs.
- Proof is judged from the report and the facts about files. It does not run the tests again.
