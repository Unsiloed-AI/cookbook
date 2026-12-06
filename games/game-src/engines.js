// Rules engines for the three furthest invented games. Works in Node and in the browser.
// Common interface: init() -> state, moves(s) -> [move], play(s, move) -> new state,
// winner(s) -> null | 0 | 1 (checked for the player to move), score(s, player) -> number.
// Players: 0 moves first. Cells are r * N + c, with r = 0 the first player's home row.
(function (root) {
  const DIRS4 = [[1, 0], [-1, 0], [0, 1], [0, -1]];
  const DIRS8 = [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [1, -1], [-1, 1], [-1, -1]];
  const rc = (N, cell) => [Math.floor(cell / N), cell % N];
  const inb = (N, r, c) => r >= 0 && c >= 0 && r < N && c < N;

  // ---------- Lever: pivoting dominoes that shove each other off the board ----------
  // opts: N board size, K dominoes each, loseAt (lose when this many are left), layout,
  //       noRepeat (a move may not recreate an earlier position),
  //       sweep: 'none'  - the swinging end passes over anything
  //              'block' - the end may swing either way round the pin, but every square it
  //                        passes before landing must be empty (squares off the board are empty)
  function makeLever(opts) {
    const o = Object.assign({ N: 6, K: 3, loseAt: 1, layout: 'mixed', noRepeat: false, sweep: 'none' }, opts);
    const N = o.N, L = N - 1, K = o.K;
    const owner = i => (i < K ? 0 : 1);
    const RING = [[1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0], [-1, -1], [0, -1], [1, -1]];
    const V = c => [[0, c], [1, c]], H = c => [[0, c], [0, c + 1]];
    const LAYOUTS = {
      mixed: () => [V(0), H(Math.floor(N / 2) - 1), V(L)],
      upright: () => [V(1), V(Math.floor(N / 2) - 1), V(L - 1)],
      ends: () => [V(0), H(1), H(3), V(L)],
      pillars: () => [V(0), V(2), V(3), V(L)],
      inner: () => [V(1), V(2), V(3), V(4)],
    };
    function init() {
      const w = LAYOUTS[o.layout]();
      const b = w.map(d => d.map(([r, c]) => [L - r, c]));
      const s = { dom: w.concat(b).map(d => d.map(([r, c]) => r * N + c)), turn: 0 };
      if (o.noRepeat) s.hist = new Set([key(s)]);
      return s;
    }
    function grid(s) {
      const g = new Int8Array(N * N).fill(-1);
      s.dom.forEach((d, i) => { if (d) { g[d[0]] = i; g[d[1]] = i; } });
      return g;
    }
    function moves(s) {
      const all = rawMoves(s);
      return s.hist ? all.filter(m => !s.hist.has(key(apply(s, m)))) : all;
    }
    function rawMoves(s) {
      const g = grid(s), out = [];
      const at = (r, c) => (inb(N, r, c) ? g[r * N + c] : -1);   // off the board counts as empty
      for (let i = 0; i < 2 * K; i++) {
        const d = s.dom[i];
        if (!d || owner(i) !== s.turn) continue;
        for (let k = 0; k < 2; k++) {
          const pivot = d[k], other = d[1 - k], [pr, pc] = rc(N, pivot), [or, oc] = rc(N, other);
          const vr = or - pr, vc = oc - pc;
          for (const [wr, wc] of DIRS4) {
            const r = pr + wr, c = pc + wc;
            if (!inb(N, r, c)) continue;
            const dest = r * N + c;
            if (dest === other) continue;
            // The free end travels round the pin through the ring of 8 squares, either way.
            // With the block rule, every square it passes before landing must be empty.
            const from = RING.findIndex(([x, y]) => x === vr && y === vc), to = RING.findIndex(([x, y]) => x === wr && y === wc);
            const ways = [1, -1].map(dir => {
              const steps = ((to - from) * dir + 8) % 8;
              let clear = true;
              for (let k = 1; k < steps; k++) { const [x, y] = RING[(from + dir * k + 8) % 8]; if (at(pr + x, pc + y) !== -1) clear = false; }
              return { dir, steps, clear };
            }).sort((x, y) => x.steps - y.steps);
            const way = o.sweep === 'none' ? ways[0] : ways.find(x => x.clear);
            if (!way) continue;
            const turn = way.dir * way.steps;   // eighths of a full turn; positive is clockwise on screen
            const hit = [dest];
            const js = [...new Set(hit.map(cell => g[cell]).filter(j => j !== -1))];
            if (js.some(j => owner(j) === s.turn)) continue;
            const shoves = [];
            let ok = true;
            for (const j of js) {
              const moved = s.dom[j].map(cell => { const [a, b] = rc(N, cell); return [a + wr, b + wc]; });
              if (moved.some(([a, b]) => !inb(N, a, b))) { shoves.push({ j, off: true }); continue; }
              if (!moved.every(([a, b]) => { const x = g[a * N + b]; return x === -1 || js.includes(x); })) { ok = false; break; }
              shoves.push({ j, off: false, to: moved.map(([a, b]) => a * N + b) });
            }
            if (ok) out.push({ i, pivot, dest, shoves, turn });
          }
        }
      }
      return out;
    }
    function apply(s, m) {
      const dom = s.dom.slice();
      m.shoves.forEach(h => { dom[h.j] = h.off ? null : h.to; });
      dom[m.i] = [m.pivot, m.dest];
      return { dom, turn: 1 - s.turn };
    }
    function play(s, m) {
      const n = apply(s, m);
      if (s.hist) { n.hist = new Set(s.hist); n.hist.add(key(n)); }
      return n;
    }
    const count = (s, p) => s.dom.filter((d, i) => d && owner(i) === p).length;
    function winner(s) {
      if (count(s, s.turn) <= o.loseAt) return 1 - s.turn;
      if (count(s, 1 - s.turn) <= o.loseAt) return s.turn;
      return moves(s).length ? null : 1 - s.turn;
    }
    function score(s, p) {
      // material, then how many of each side's squares sit on an edge they can be shoved off
      let v = 100 * (count(s, p) - count(s, 1 - p));
      s.dom.forEach((d, i) => {
        if (!d) return;
        let edge = 0;
        d.forEach(cell => { const [r, c] = rc(N, cell); if (r === 0 || r === L || c === 0 || c === L) edge++; });
        v += (owner(i) === p ? -1 : 1) * 3 * edge;
      });
      return v;
    }
    function key(s) { return s.turn + '|' + s.dom.map(d => (d ? Math.min(d[0], d[1]) + '.' + Math.max(d[0], d[1]) : 'x')).join(','); }
    return { name: 'Lever', N, K, init, moves, rawMoves, play, winner, score, key, owner, count, opts: o };
  }

  // ---------- Trailblaze: pivoting dominoes that leave permanent markers ----------
  function makeTrailblaze() {
    const N = 7, L = N - 1;
    const owner = i => (i < 3 ? 0 : 1);
    function init() {
      const dom = [];
      for (const c of [1, 3, 5]) dom.push([c, N + c]);
      for (const c of [1, 3, 5]) dom.push([L * N + c, (L - 1) * N + c]);
      return { dom, mark: new Int8Array(N * N), turn: 0 };
    }
    function moves(s) {
      const g = new Int8Array(N * N).fill(-1), out = [];
      s.dom.forEach((d, i) => { g[d[0]] = i; g[d[1]] = i; });
      for (let i = 0; i < 6; i++) {
        if (owner(i) !== s.turn) continue;
        const d = s.dom[i];
        for (let k = 0; k < 2; k++) {
          const pivot = d[k], other = d[1 - k], [pr, pc] = rc(N, pivot), [or, oc] = rc(N, other);
          const vr = or - pr, vc = oc - pc;
          for (const [qr, qc] of [[vc, vr], [-vc, -vr]]) {
            const dr = pr + qr, dc = pc + qc, cr = or + qr, cc = oc + qc;
            if (!inb(N, dr, dc) || !inb(N, cr, cc)) continue;
            const dest = dr * N + dc, corner = cr * N + cc;
            if (g[corner] !== -1 || s.mark[corner]) continue;
            if (g[dest] !== -1 || s.mark[dest] === 2 - s.turn) continue;
            out.push({ i, pivot, dest, corner });
          }
        }
      }
      return out;
    }
    function play(s, m) {
      const dom = s.dom.slice(), mark = s.mark.slice();
      dom[m.i] = [m.pivot, m.dest];
      mark[m.corner] = s.turn + 1;
      return { dom, mark, turn: 1 - s.turn };
    }
    const home = (s, p) => s.dom.some((d, i) => owner(i) === p && d.every(cell => Math.floor(cell / N) === (p === 0 ? L : 0)));
    function winner(s) {
      if (home(s, 1 - s.turn)) return 1 - s.turn;
      if (home(s, s.turn)) return s.turn;
      return moves(s).length ? null : 1 - s.turn;
    }
    function score(s, p) {
      const adv = q => Math.max(...s.dom.map((d, i) => (owner(i) !== q ? -1 : d.reduce((t, cell) => t + (q === 0 ? Math.floor(cell / N) : L - Math.floor(cell / N)), 0))));
      return 10 * (adv(p) - adv(1 - p));
    }
    const key = s => s.turn + '|' + s.dom.map(d => d.join('.')).join(',') + '|' + s.mark.join('');
    return { name: 'Trailblaze', N, init, moves, play, winner, score, key, owner };
  }

  // ---------- Cascade: one shared baton making chains of ever-longer capturing hops ----------
  function makeCascade() {
    const N = 8;
    function init() {
      const g = new Int8Array(N * N);
      for (let r = 0; r < N; r++) for (let c = 0; c < N; c++) g[r * N + c] = (r + c) % 2 === 0 ? 1 : 2;
      const baton = 3 * N + 3;
      g[baton] = 0;
      return { g, baton, limit: 1, turn: 0 };
    }
    function hop(g, pos, dir, enemy) {
      let [r, c] = rc(N, pos), len = 0;
      for (;;) {
        r += dir[0]; c += dir[1]; len++;
        if (!inb(N, r, c)) return null;
        if (g[r * N + c] === enemy) return { cell: r * N + c, len };
      }
    }
    function chains(g, pos, enemy, maxLen, minLen, path, out) {
      for (const dir of DIRS8) {
        const h = hop(g, pos, dir, enemy);
        if (!h || h.len > maxLen || h.len < minLen) continue;
        const next = path.concat([h.cell]);
        out.push({ path: next, last: h.len });
        if (h.len < N - 1) {
          g[h.cell] = 0;
          chains(g, h.cell, enemy, N, h.len + 1, next, out);
          g[h.cell] = enemy;
        }
      }
    }
    function moves(s) {
      const out = [];
      chains(s.g.slice(), s.baton, 2 - s.turn, s.limit, 1, [], out);
      return out;
    }
    function play(s, m) {
      const g = s.g.slice();
      m.path.forEach(cell => { g[cell] = 0; });
      return { g, baton: m.path[m.path.length - 1], limit: m.last, turn: 1 - s.turn };
    }
    const winner = s => (moves(s).length ? null : 1 - s.turn);
    function score(s, p) {
      const firstHops = q => DIRS8.filter(d => hop(s.g, s.baton, d, 2 - q)).length;
      return firstHops(p) - firstHops(1 - p);
    }
    const key = s => s.turn + '|' + s.baton + '|' + s.limit + '|' + s.g.join('');
    return { name: 'Cascade', N, init, moves, play, winner, score, key };
  }

  // ---------- generic alpha-beta player ----------
  function shuffle(a, rnd) {
    for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; }
    return a;
  }
  function search(G, s, depth, alpha, beta, rnd) {
    const w = G.winner(s);
    if (w !== null) return w === s.turn ? 10000 + depth : -10000 - depth;
    if (depth === 0) return G.score(s, s.turn);
    let best = -Infinity;
    for (const m of shuffle(G.moves(s), rnd)) {
      const v = -search(G, G.play(s, m), depth - 1, -beta, -alpha, rnd);
      if (v > best) best = v;
      if (v > alpha) alpha = v;
      if (alpha >= beta) break;
    }
    return best;
  }
  function choose(G, s, depth, rnd) {
    const ms = shuffle(G.moves(s), rnd || Math.random);
    if (depth === 0) return ms[0];
    let best = null, bv = -Infinity;
    for (const m of ms) {
      const v = -search(G, G.play(s, m), depth - 1, -Infinity, -bv, rnd || Math.random);
      if (v > bv) { bv = v; best = m; }
    }
    return best;
  }

  const api = { makeLever, makeTrailblaze, makeCascade, choose, rc, inb };
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  else root.Engines = api;
})(typeof globalThis !== 'undefined' ? globalThis : this);
