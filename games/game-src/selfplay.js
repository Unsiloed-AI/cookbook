// Self-play report: is each game fair (first player near 50%), decisive (few draws),
// and deep (a player that looks further ahead beats one that does not)?
const E = require('./engines.js');

function rng(seed) {
  return () => { seed |= 0; seed = (seed + 0x6d2b79f5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}

// depths = [depth for player 0, depth for player 1]; 0 = random mover
function playGame(G, depths, rnd, randomOpening = 0, cap = 300) {
  let s = G.init(), plies = 0, branch = 0;
  const seen = new Map();
  for (;;) {
    const w = G.winner(s);
    if (w !== null) return { w, plies, branch: branch / Math.max(1, plies) };
    const k = G.key(s), n = (seen.get(k) || 0) + 1;
    seen.set(k, n);
    if (n >= 3 || plies >= cap) return { w: -1, plies, branch: branch / Math.max(1, plies) };
    branch += G.moves(s).length;
    s = G.play(s, E.choose(G, s, plies < randomOpening ? 0 : depths[s.turn], rnd));
    plies++;
  }
}

function series(G, depths, n, seed, opening = 0) {
  const rnd = rng(seed);
  let p0 = 0, p1 = 0, dr = 0, len = 0, br = 0;
  for (let i = 0; i < n; i++) {
    const r = playGame(G, depths, rnd, opening);
    if (r.w === 0) p0++; else if (r.w === 1) p1++; else dr++;
    len += r.plies; br += r.branch;
  }
  return { p0: p0 / n, p1: p1 / n, draw: dr / n, len: len / n, branch: br / n };
}

const pct = x => (100 * x).toFixed(0).padStart(3) + '%';
function report(G, label, n = { rand: 1000, even: 200, deep: 100 }, depths = { even: 2, deep: 3 }) {
  const t0 = Date.now();
  const r = series(G, [0, 0], n.rand, 1);
  const e = series(G, [depths.even, depths.even], n.even, 2, 2);
  const a = series(G, [depths.deep, 1], n.deep / 2, 3, 2), b = series(G, [1, depths.deep], n.deep / 2, 4, 2);
  const deepWin = (a.p0 + b.p1) / 2, deepDraw = (a.draw + b.draw) / 2;
  console.log(`${label.padEnd(34)} random: P1 ${pct(r.p0)} draw ${pct(r.draw)} len ${r.len.toFixed(0).padStart(3)} br ${r.branch.toFixed(1).padStart(4)} | ` +
    `depth-${depths.even} both: P1 ${pct(e.p0)} P2 ${pct(e.p1)} draw ${pct(e.draw)} len ${e.len.toFixed(0).padStart(3)} | ` +
    `depth-${depths.deep} vs depth-1: wins ${pct(deepWin)} draw ${pct(deepDraw)}  (${((Date.now() - t0) / 1000).toFixed(0)}s)`);
  return { r, e, deepWin, deepDraw };
}

module.exports = { series, report, playGame, rng };

if (require.main === module) {
  report(E.makeLever(), 'Lever (as invented)');
  report(E.makeTrailblaze(), 'Trailblaze (as invented)');
  report(E.makeCascade(), 'Cascade (as invented)');
}
