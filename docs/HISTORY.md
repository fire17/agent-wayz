# Time

Two views of the same thing, how time passed, behind one button ("Time"):

- **Time on lanes**: one map. Every waypoint is a bar from when it was asked for, over when somebody drove, to when it was reached, in lanes by agent. What was asked for and lies there although nothing is in its way is framed; the longest drive and what lies longest are named at the top.
- **A whole project**: every session that ever worked on it, one row each, from the first moment until now. Its road is thick where it worked hard and dotted where it rested, pale where it was on something else. Signposts are what you asked for (round: by voice; small dots: said aloud), flags are versions, dots above are commits, bars below a road are its helpers, arcs show how one session handed over to the next.

Pinch, `+` `-`, or the wheel over the time zooms, from months to minutes; two fingers or the hand move it. Looking closer brings more words. `/` searches, Enter goes from one find to the next, Escape closes. "Skip quiet time" folds the stretches in which nobody worked.
With more than 16 sessions a closer look shows only those who worked in that stretch, and with very many messages only those of the row one points at.

    python -m agentwaze.history              the projects there are
    python -m agentwaze.history realtalk     the same story in words

## Which sessions belong

Found in the records of Claude Code (`~/.claude/projects`) and Codex (`~/.codex/sessions`). Each reason has a worth; from 50 on a session belongs, from 20 on you are asked. Your yes or no stays (`history/choices.json`) and can be taken back.

| Reason | Worth |
|---|---|
| it ran in the project's folder (at least 30 % of its time) | 60, less often or if it had to do with other folders nearly all the time 30 |
| it changed files there: 10 times or more, 3, once | 65, 50, 30 |
| it worked on the folder from elsewhere: often and as much of its work, often, 3 times, less | 45, 25, 12, 4 |
| its name begins with the project's, or has it somewhere | 40, 22 |
| it ran in another folder that bears the name | 35, a temporary one 20 |
| you spoke of the project there: 5 times or in a third of what you said, twice, once | 25, 15, 8; half if a great many sessions speak of it |
| a session of the project branched off from it · it is a branch of one · it worked for one | 55 · 30 · 50 |

A session that ran elsewhere counts only while it was on the project: from a touch of the folder until the last one before it turned to something else.

## What is kept

In `~/.agentwaze/history/index.db`, readable only by you: of each record the times, names, folders and file names, the short descriptions of actions, counts, models, who wrote to whom, when, and the short label of the message (its text only as a checksum, to find it again at the other end), and **your own words**, because they are searched. Never what a file, a command or an answer holds, and never the task an agent was given. Where an action has no description, the names of the files it speaks of stand in for it.

The first reading of everything took 21 seconds for 12.7 GB when the Mac was free, longer when it is busy, side by side in processes that give way to others. After that only what was added is read. Deleting the folder loses nothing but your yes and no.


## What it cannot know

- **Files** are those changed with the editing tools. What a command wrote is not seen; the commits show it.
- **Hard work** is measured by actions and written words, like the speed on the map. One long test run looks like little.
- **A commit** is given to the session that gave the order to commit shortly before, else to who was at work then. Two at the same moment can be mixed up.
- **Versions** come from tags, else from the project's own `changes.jsonl` or `CHANGELOG.md`. Such a time is what the project wrote down, not proof.
- **What programs type into a window** looks like you typing. The ways it begins that are known here are left out (`SCRIPT` in `history.py`); others can slip through.
- **What you said over WhatsApp** reaches an agent as an event of a monitor, and is not seen as yours. Such agents show few or no signposts.
- **A project's name in another script or spelling** (Hebrew letters for an English name) is not recognised in what you said.
- **Codex** seals what its agents did. Its rows show when they worked, how much, and what you typed. Only the folder says that they belong.
- A record that was deleted is gone from the past too, once the index is made anew.
