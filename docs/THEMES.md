# Themes

A theme is one more way to see the same map. It takes from Streets, Nest or Lines where things stand, and draws them in its own way. Each has one idea that makes the work easier to understand; none is a mere change of colours.

| Theme | Stands on | The one idea |
|---|---|---|
| Code rain | Streets | The noise is the work: what falls behind the map are the real words. What is done stands still and shines white |
| Wizard's map | Streets | The plan is thin pencil, the work is ink: footprints stay on the roads, a reached place gets its seal, candle light falls where somebody is at work |
| Paper town | Streets | The time of day is how far everything is. Houses are put up floor by floor; when all is done it is evening, with light in every window |
| Night music | Lines | A place is a note, as long as its work. What is written one above the other sounds together: that is what is driven side by side |
| First light | Streets | Big work is a high hill, and day breaks over what is done |
| Foundry | Streets | What glows is new: work is poured into the empty mould of the plan, and it cools. White is now, orange a while ago, bronze long done |
| Deep sea | Nest | Depth is how far it is still to go, and light sinks with the work: what is done glows, and lights up what can be done next |

Two of them are inspired by films. Inspired means the feeling, the colours and the movement; everything is drawn here, and no name, logo, character, picture, letter shape or music was taken.

To make another one: the skill `skills/waze-theme`. To choose one: the button "Themes" in the bar; its tray shows the map of this moment in every theme.

## Files

- `agentwaze/page/themes.js`: the list `THEMES`, the kit (`makeTheme`, `KIT`), and the tray.
- `agentwaze/page/themes/ID.js`: one theme each. `themes.js` loads them; the page needs only one line.
- `agentwaze/page/themes/fonts/`: fonts with an open licence, each with its licence beside it. All hold Hebrew and Latin letters: Cousine, Frank Ruhl Libre, Fredoka (SIL Open Font License 1.1).

## How the page takes them in

1. `app.html`, right after `worlds.js`: `<script src="themes.js"></script>`
2. `world.js`: `FACE` is a `let`, with `FACE_` for the page's own letters, so that a theme can bring its own; `setWorld` in `app.js` sets `FACE = app.world.face || FACE_`.
3. `app.js`: whatever depends on where things stand asks for the look a theme stands on, `baseOf(w)` (in the moment: `S.base`), never for `w.id`. The keys of cameras and layouts keep `w.id`.
4. The button "Themes" and its tray come with `themes.js`; the bar itself shows the first three looks and the chosen theme.
5. Gates, questions, jams, upgrades, carpets and guides are drawn by the page itself (`road.js`), for all looks: a theme needs to do nothing for them, as long as its roads come from `S.roads` and its travellers from `S.drivers`, and the kit sees to both.

6. Where the signs stand beside a place, and how far, a theme says in its `anchor`. Without these lines in `road.js` they stand as in the look below it. Each line replaces what is there (tried on a copy with all seven themes):

```js
// in GROUND, at the end of nest: { … }
beside: false
// before roomAt; and roomAt itself
const groundOf = S => ({ beside: true, foot: 2, end: 1.38, grow: 1, ...GROUND[S.base], ...app.world.anchor });      // a theme says in its anchor what is different
const roomAt = (S, id) => { const g = groundOf(S), k = g.beside ? clamp(.5 / S.cam.k, 1, g.grow) : Math.max(1, labelSize(S.cam.k, 13, 21) / 17), end = S.ends.has(id) ? g.end : 1; return { rx: g.rx * k * end, ry: g.ry * k * end }; };
const sizeOf = S => groundOf(S).pace * clamp(.85 / S.cam.k, .85, 1.9);
// in plant, instead of   wide = GROUND[S.base].wide;
{ wide, beside, foot } = groundOf(S);
// in plant, the place of the question post (put('post', id, …)) and of the star (put('star', id, …))
at.x + (beside ? n.rx + 15 * q : n.rx * .74), at.y + (beside ? foot : -n.ry * .35)
at.x - n.rx * (beside ? .95 : .82), at.y - n.ry * (beside ? .95 : .7) + 8 * q
// in roadside, instead of   { wide } = GROUND[S.base]
{ wide } = groundOf(S)
```

### A chosen waypoint and a neglected waypoint

The page draws both for every look, and a theme may draw them itself. For that the moment carries two maps, set before the look draws: `S.chosen` (place → its number, from 1) and `S.dust` (place → how long nobody cared, 0 to 1). Without them nothing changes. What the kit does with them:

- every place knows them: `q.chosen`, `q.dust`;
- the name of a chosen place stands 9 further out, so that a ring fits between the place and its name;
- `chosen(c, q, S)` and `neglected(c, q, S)` are called over the place, if the theme has them. For example, in Foundry, rust that grows:

```js
neglected(c, q) { c.globalAlpha *= q.dust; c.strokeStyle = '#8a4b2a'; c.lineWidth = 5; c.setLineDash([3, 7]); c.beginPath(); c.arc(q.x, q.y, q.R, 0, 7); c.stroke(); },
```

What the page does: it draws its own sign only where the look has none, `if (!app.world.chosen) …` and `if (!app.world.neglected) …`, with `roomAt(S, id)` for the size: a ring of `Math.max(rx, ry) + 4` lies outside the place in every theme. The ring of the place under the pointer (`ring`) is another thing and stays.
Both must be told apart from each other, and from *picked* and *free to start*, without colours too: a number for the chosen one, something uneven and lying on top for the neglected one. Neglect is not an error: it is never red.

A theme that throws is replaced by the look it stands on, once and for all until the page is loaded again; the console says why. The map never stops.

## What a theme can say

`makeTheme({ … })`. Only `id` and `name` are needed; everything else has a plain answer already.

| | |
|---|---|
| `id`, `name`, `says` | `says`: the idea in one short sentence, for the tray |
| `base` | `'streets'` (left to right), `'nest'` (top to bottom), `'lines'` (along time; places have `from` and `x`) |
| `driver` | who travels when nobody chose otherwise: `'genie'`, `'ant'`, `'light'`. Without it, that of the ground it stands on: ants in Nest, light in Lines |
| `colors` | `ground area road edge dream reached blocked place mark pick start`. `ground` is also the colour behind the page |
| `names` | `size [far, near]`, `weight`, `width`, `color`, one colour for each state (`reached driving blocked waiting`), `soft` (names of ways), `title` (names of areas), `halo` |
| `css` | the panels: `panel ink soft line key key-ink lift said meant aside open tray hot` |
| `rules` | a few more rules; `&` is the page while this theme is on |
| `font` | `{ family, files: [[file, weights]] }` from `themes/fonts/` |
| `look` | the travellers: `shade eye core ant load`, and `tiers` |
| `size` | how large a place and a destination are, `[21, 32]`; `reach`: how much of that keeps names away; `grow`: how much larger they may get when seen from far (1.4) |
| `room` | what an area keeps free around its places: left, top, right, bottom |
| `anchor` | how the page's signs stand: `rx`, `ry` how far a place reaches sideways and up; `wide` the width of a road; `foot` how far below the middle of a place the ground is; `end` how much larger the destination is; `beside: false` when names stand inside the places, as in Nest. What is left out is taken from the look below |
| `body(q)` | the box a place fills, `[left, top, right, bottom]`, if it is not round: names of areas keep clear of it |
| `pace`, `stop` | size of the travellers; `stop.stop`: how far before a place they halt |

What is drawn, in this order. `c` is the canvas, `S` the moment. Each is called between `save` and `restore`, so nothing leaks into the next.

| | |
|---|---|
| `background(c, S)` | on the screen, before anything (`S.w`, `S.h`) |
| `ground(c, S)` | on the map, under everything |
| `area(c, a, S)` | `a.x a.y a.w a.h`, `a.order` for a colour, `a.places`, `a.done` |
| `roads: [ (c, r, S) => …, … ]` | layers. All roads are painted with the first, then all with the second: so crossings melt into each other. `r.line`, how far it is there (`r.birth`), imagined (`r.dream`) and driven (`r.drive`), 0 to 1; `r.way` another way, `r.shut` closed, `r.bad` going wrong, `r.q` the place it leads to |
| `title(c, a, x, y, size, S)` | the name of an area, drawn over all places. The kit looks for a free spot at its edge; `titles.pad` says how much more than its letters it fills, in letter sizes |
| `start(c, at, S)`, `line(c, x, S)` | where a map begins; the moment on a map along time |
| `place(c, q, S)` | `q.x q.y q.R`, `q.grow` (scale your drawing by it: birth and far view are in it), `q.state` (`waiting driving reached blocked`), `q.ready` (nothing holds it), `q.drive`, `q.dream`, `q.since` (seconds since it was reached), `q.age` (since it was drawn), `q.end`, `q.size` 1 to 5, `q.kind` (`think find write build act check join`), `q.jam` (its driver stands still over a question: the page draws an orange and red jam on the road), `q.better` (how often it was improved: the page draws golden edges), `q.seed`, `q.now` |
| `ring(c, q, S)` | picked, or under the pointer |
| `text(q, S)`, `spot(q)` | what its name says at this moment; where the name belongs, if not at the place: `{ x, y, r, wide }` |
| `after(c, S, roads)`, `over(c, S)` | on the map, under the travellers; on the screen, over everything (sparingly) |

`S` also knows: `S.see` (all places as `q`), `S.part` (how much is reached, 0 to 1, moving softly), `S.fresh` (seconds since something new was said), `S.minute` (how long a minute of work is on this clock), `S.now` (seconds, for movement), `S.cam.k` (zoom), `S.free(x, y, r)` (false when something already lies nearer than `r`, up to 16; for letters, footprints or stones on roads that share a stretch).

`KIT`: `stroke(c, line, color, width, { from, to, dash, off, cap, alpha })`, `along(line, step, (point, k, i) => …, { from, to })`, `glow(c, x, y, r, '#rrggbb', alpha)`, `once(key, make)` (worked out once), `steadily(name, key, function* () { … yield … return … }, S.hurry)` (long work in small steps of every frame; gives what was there before until it is done, and nothing the first time), `sheet(w, h, paint)` (painted once), `near(line)` (a key for a road), `poly`, `rgba('#rrggbb', a)`, `smooth(v, a, b)`, `dpr()`, `TAU`. On `nest` the line y = 0 is where the words live: `Nest.blade(S, n)` says where along it phrase `n` stands, `S.cover.get(n)` what became of it (`how`, `places`), `S.hot.has(n)` whether it is lit up. A theme on `nest` shows them there.

From the page itself: `say`, `box`, `tick`, `cross`, `seeded`, `clamp`, `mix`, `ease`, `bezier`, `Road`, `labelSize`, `RTL`, `FACE`.
