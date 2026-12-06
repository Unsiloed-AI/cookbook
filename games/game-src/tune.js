const E = require('./engines.js');
const { report } = require('./selfplay.js');
const n = { rand: 400, even: 120, deep: 60 };
for (const N of [6, 5])
  for (const layout of ['mixed', 'upright'])
    for (const loseAt of [1, 2])
      report(E.makeLever({ N, layout, loseAt, noRepeat: true }), `Lever ${N}x${N} ${layout} no-repeat lose@${loseAt}`, n);
