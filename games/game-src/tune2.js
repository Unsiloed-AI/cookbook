const E = require('./engines.js');
const { series } = require('./selfplay.js');
const pct = x => (100 * x).toFixed(0) + '%';
for (const [label, G] of [
  ['Lever 6x6 mixed', E.makeLever({ N: 6, noRepeat: true })],
  ['Lever 6x6 upright', E.makeLever({ N: 6, layout: 'upright', noRepeat: true })],
  ['Lever 5x5 mixed', E.makeLever({ N: 5, noRepeat: true })],
  ['Lever 5x5 upright', E.makeLever({ N: 5, layout: 'upright', noRepeat: true })],
  ['Trailblaze', E.makeTrailblaze()],
]) {
  const t = Date.now();
  const e = series(G, [3, 3], 400, 11, 2);
  const a = series(G, [4, 2], 60, 12, 2), b = series(G, [2, 4], 60, 13, 2);
  console.log(`${label.padEnd(20)} depth-3 both (400 games): P1 ${pct(e.p0)} P2 ${pct(e.p1)} draw ${pct(e.draw)} len ${e.len.toFixed(0)} | depth-4 vs depth-2: wins ${pct((a.p0 + b.p1) / 2)}  (${((Date.now() - t) / 1000).toFixed(0)}s)`);
}
