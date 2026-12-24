---
name: waze-theme
description: Makes a new theme (look, skin) for the Agent Wayz map, from a wish like "a theme like the deep sea" to a finished one that is drawn, looked at and measured. Use whenever somebody asks for another look, theme, skin, style or mood of the map, wants one changed or repaired, or says that a theme is hard to read. Not for the panels alone, new signs or building blocks.
argument-hint: "what it should feel like, for example: a theme like the deep sea"
---

# A new theme for the map

A theme takes from Streets, Nest or Lines where things stand and draws them in its own way. The kit in `agentwaze/page/themes.js` does everything that all looks must do alike; you write one file. Work in the folder of the repo. What a theme can say, word for word: `docs/THEMES.md`. Two good files to read before you begin: `themes/foundry.js` (short) and `themes/wizards-map.js` (rich).

## 1. Find the one idea

Not the colours: what will one look at this map tell that Streets does not? Take the world that was asked for and ask what in it changes by itself when work goes on.

| What it can tell | How a theme there is told it |
|---|---|
| what is new | metal cools (`q.since`, `S.minute`) |
| how far everything is | the time of day (`S.part`) |
| where the heavy work is | the height of a hill (`q.size`) |
| what runs side by side | notes that sound together (base `lines`, `q.from`) |
| planned or done | pencil and ink (`r.drive`, `q.drive`) |
| what the work is about | the words that fall (`S.story`, `q.title`) |

Free still: who did it, what could begin now, how long something has been waiting, how sure it is. Or one of these in a world where it is told better. Write three ideas in one sentence each, and take the one a child would understand. If your sentence is about how it looks, it is not yet an idea.

Then choose the ground it stands on: left to right `streets`, top to bottom `nest` (depth, falling, growing; the words stand along its top edge, and a theme shows them there), along time `lines`. If genies should travel on `nest` or `lines`, say `driver: 'genie'`.

Inspired by a film, a book, a game: take the feeling, the light, the movement. Never a name, logo, character, picture, quote, letter shape or sound, also not in the name of the theme.

## 2. Say how each state looks, before you draw

Write this down, and read it as if you saw no colours:

waiting (empty) · free to start (empty, and something small moves) · on the road (filling up, `q.drive`) · reached (full, still, with a tick) · blocked (another shape, with a cross) · other way (thin, broken) · closed road

If two lines sound alike, change one now. What is not done must look *hollow*, what is done *solid*. If the world is green, green cannot mean "reached"; if it is orange, the orange traveller must still stand out.

## 3. Draw it

```bash
cp skills/waze-theme/template.js agentwaze/page/themes/deep-sea.js     # then set id, name, says
```
Add the id to `THEMES` in `agentwaze/page/themes.js`. Order that works: colours and panels (`colors`, `names`, `css`) → `roads` → `place` → `background` and `ground` → `area` and `title` → `start` → the small moments (`q.since < 1`: reached, `q.age < 1`: new, `S.fresh < 3`: something was said).

Must stay: names in Hebrew and in English; text at least 4.5 to 1 against what is behind it; every state clear at first glance; nothing moving over names; movement slow enough to look at for hours; everything a function of `S.now`, `q` and `r`, because the clock can be dragged back and forth.

## 4. Look at it, every time you changed something

```bash
python3 skills/waze-theme/look.py deep-sea                 # eleven pictures on one sheet, and what was measured
python3 skills/waze-theme/look.py deep-sea states near     # only some, while you work
```
It prints where the pictures are. Open them and look; do not trust the code. In this order:

1. `states`, then `blind`: name each state without reading. Could you?
2. `live`, `busy` and `near`: is the idea visible *without being told*? Then `far`, `hebrew`: still? Is it calm?
3. `travellers`: does a genie of every maker stand out on the driven road, the empty one and the ground, and are sparks and gold still seen? Claude's own is orange.
4. `close`: is it beautiful from near? `born`, `done`: beginning and end are looked at the most.
5. The numbers: no text too weak, `errors: none`, a whole drawing under 8 ms with the painting. Judge by that and not by frames a second: with a low battery Chrome shows only 30, Streets too. The longest drawing under 8 ms as well, or the map stumbles when it changes.

Change what is weakest, look again. Three rounds are usual. If after two rounds the idea has to be explained, throw the theme away and take the second idea.

## 5. Finish

Add its line to the table in `docs/THEMES.md`. Look once more at the whole sheet, and at one older theme, if you touched the kit. If you learned something this page does not say, write it here, below.

## What usually goes wrong

- **A map without places.** `S.L.spots`, `S.see` and `S.areas` can be empty: the page begins so. A theme that throws is replaced by the look it stands on: when `look` shows plain Streets, read `errors`.
- **Roads that share a stretch.** Footprints, letters and stones land on top of each other and become dirt. Ask `S.free(x, y, r)` first.
- **Too faint.** Waiting places and empty roads disappear on the big screen. They need 3 to 1 against the ground too.
- **Mud.** A see-through colour over its own shadow, or a dark veil over everything, turns bright into grey. Mix the colour yourself, and keep the veil under a third.
- **Light from below.** Relief lit from the lower right is seen as a hole. Light comes from above left.
- **Tall places.** Names are written over places, so nothing hides a name; but a name that finds no room of its own wanders to the neighbour, and then it lies. Rows are 104 apart and a name needs 30: what stands there may be about 75 high, seen from far too (`grow`). Say with `body(q)` which box it really fills, and with `anchor` where a sign has room beside it.
- **From far away** a place is six pixels wide. Scale your drawing by `q.grow`, and let shape and brightness speak there, not fine lines.
- **Working too much.** Paths, gradients, noise and hills belong in `once` or `sheet`. A key that changes with every frame keeps nothing; a gradient made for the window needs its size in the key. What takes longer than 3 ms at once (a land, a noise) goes through `steadily`: a few milliseconds of each frame, and the old one stays until the new one is ready.
- **Light on a light ground.** Gold, sparks and pale trails vanish on paper. Give them a dark rim there; on a dark ground they need none.
- **`c.setTransform`** inside `ground` must count with `KIT.dpr()`, and be put back.
- **Your colour is also a sign's colour.** The page draws jams in orange and red, improved roads in gold, blocked in red. In a world of that colour they drown. Step back there: `q.jam` and `q.better` tell where (Foundry lets its metal go dark in a jam, and pours it narrower between golden edges).
- **Too much of it.** The world is behind the map, never over it. When in doubt, half as bright and half as fast.
