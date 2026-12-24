/* NAME. The one idea: …
   (Say it in a sentence a child understands: what does one look at this map tell that Streets does not?) */
'use strict';
{
  const { TAU, rgba, smooth, sheet, once, stroke, along, glow } = KIT;
  const GROUND = '#1c2430', LIGHT = '#e9eef6', DONE = '#ffd36b', RED = '#ff5a5f';

  makeTheme({
    id: 'my-theme', name: 'My theme', says: 'The idea, in one short sentence.', base: 'streets',
    // font: { family: 'Fredoka', files: [['Fredoka.ttf', '300 700']] },          // only one that holds Hebrew too, with its licence beside it
    colors: { ground: GROUND, pick: '#ffffff', start: DONE, reached: DONE, blocked: RED },
    names: { size: [13.5, 25], weight: 600, color: LIGHT, reached: '#ffe6ac', blocked: '#ffb9bb', soft: '#b9c4d4', title: '#ffffff', halo: 'rgba(28,36,48,.94)' },      // the halo has the colour of the ground
    css: { panel: '#263040', ink: '#eef3fb', soft: '#adb9cb', line: '#3c4a5e', key: '#ffd36b', 'key-ink': '#2a1d00', lift: '0 10px 30px rgba(0,0,0,.45)', said: '#2f6547', meant: '#655a22', aside: '#8b9ab0', open: '#8a3440', tray: '#303c4e', hot: '#8c6a00' },
    size: [18, 27], stop: { stop: 24, orbit: [38, 30] },

    background(c, S) { c.fillStyle = GROUND; c.fillRect(0, 0, S.w, S.h); },
    ground(c, S) { /* the land the map lies in. What takes long to draw: once(key, …) or sheet(…) */ },
    area(c, a) { c.strokeStyle = rgba(LIGHT, .3); c.lineWidth = 2; box(c, a.x, a.y, a.w, a.h, 30); c.stroke(); },

    /* layer by layer. The plan must look empty, the work must look full: by form and brightness first, by colour second */
    roads: [
      (c, r) => stroke(c, r.line, '#3a4759', r.way ? 11 : 20, { to: r.birth, dash: r.way ? [6, 7] : null, cap: r.way ? 'butt' : 'round' }),
      (c, r) => stroke(c, r.line, '#141b25', r.way ? 8 : 16, { to: r.birth }),
      (c, r) => stroke(c, r.line, '#8fe0b0', 4, { to: r.dream, dash: [3, 9] }),
      (c, r) => stroke(c, r.line, r.bad ? RED : DONE, 14, { to: r.drive }),
      (c, r) => { if (r.shut) { const p = r.line.point(.62); cross(c, p.x, p.y, 15, RED); } },
    ],

    /* five things that must never be mistaken for one another: waiting, free to start, on the road, reached, blocked */
    place(c, q, S) {
      const r = q.end ? 27 : 18, done = q.state === 'reached', bad = q.state === 'blocked', pop = done && q.since < .5 ? 1 + Math.sin(q.since / .5 * Math.PI) * .25 : 1; if (q.grow <= 0) return;
      c.translate(q.x, q.y); c.scale(q.grow * pop, q.grow * pop); const form = () => { c.beginPath(); c.arc(0, 0, r, 0, 7); };
      if (done) glow(c, 0, 0, r * 2.4, DONE, .5); form(); c.fillStyle = done ? DONE : bad ? '#4a1a20' : '#141b25'; c.fill();
      if (q.state === 'driving') { c.save(); c.clip(); c.fillStyle = DONE; c.fillRect(-r, r - q.drive * r * 2, r * 2, r * 2); c.restore(); form(); }
      c.strokeStyle = bad ? RED : q.ready ? '#ffffff' : '#7d8da3'; c.lineWidth = q.ready ? 4 + Math.sin(q.now * 3 + q.seed) : 2.5; c.stroke();
      if (done) tick(c, 0, 0, r * .75, '#2a1d00'); if (bad) cross(c, 0, 0, r * .8, RED);
    },
  });
}
