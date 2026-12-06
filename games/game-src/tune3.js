const E = require('./engines.js');
const { series } = require('./selfplay.js');
const pct = x => (100 * x).toFixed(0).padStart(3) + '%';
const deep = process.argv[2] === 'deep';
const rows = [];
if (!deep) {
  rows.push(['3 dominoes, no sweep rule (current)', { K: 3, layout: 'mixed', sweep: 'none' }]);
  for (const sweep of ['none', 'block', 'push']) for (const layout of ['ends', 'pillars', 'inner']) for (const loseAt of [1, 2])
    rows.push([`4 ${layout} sweep=${sweep} lose@${loseAt}`, { K: 4, layout, sweep, loseAt }]);
} else for (const spec of process.argv.slice(3)) { const [layout, sweep, loseAt] = spec.split(','); rows.push([`4 ${layout} sweep=${sweep} lose@${loseAt}`, { K: 4, layout, sweep, loseAt: +loseAt }]); }
for (const [label, o] of rows) {
  const G = E.makeLever({ ...o, noRepeat: true }), t = Date.now();
  const d = deep ? 3 : 2, n = deep ? 300 : 100;
  const e = series(G, [d, d], n, 21, 2);
  const a = series(G, [d + 1, d - 1], 30, 22, 2), b = series(G, [d - 1, d + 1], 30, 23, 2);
  console.log(`${label.padEnd(38)} depth-${d} both (${n}): P1 ${pct(e.p0)} P2 ${pct(e.p1)} draw ${pct(e.draw)} len ${e.len.toFixed(0).padStart(3)} br ${e.branch.toFixed(1)} | depth-${d + 1} vs depth-${d - 1}: ${pct((a.p0 + b.p1) / 2)}  (${((Date.now() - t) / 1000).toFixed(0)}s)`);
}
