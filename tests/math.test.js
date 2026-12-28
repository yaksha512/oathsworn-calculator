const { test } = require("node:test");
const assert = require("node:assert/strict");
const html = require("node:fs").readFileSync(
  __dirname + "/../index.html",
  "utf8",
);
const source = html.split("<script>")[1].split("function syncAbility")[0];
const engine = () =>
  new Function(
    source +
      ";return {intercession,sim,configs,directCombat,rankPools,inject(fn){random=fn}}",
  )();
const options = {
  mode: "combat",
  def: 1,
  hp: 3,
  mod: 0,
  rr: 0,
  emp: 2,
  extra: 0,
  w: 2,
  y: 0,
  r: 0,
  b: 0,
  goal: "hit",
};
const white = { pool: [1, 0, 0, 0], t: 0 };
const empowered = { pool: [1, 0, 0, 1], t: 1 };
function exact(c, o, faces) {
  const e = engine();
  e.inject(() => {
    assert.ok(faces.length, "unexpected roll");
    return (faces.shift() + 0.5) / 6;
  });
  const result = e.sim(c, { ...options, ...o }, 1);
  assert.equal(faces.length, 0);
  return result;
}
function near(a, b, t = 0.006) {
  assert.ok(Math.abs(a - b) < t, a + " vs " + b);
}
test("white die explodes recursively, expected sum = 1/(1-1/6)", () => {
  const r = engine().sim(white, options, 100000);
  near(r.raw, 1.2, 0.015);
  near(r.hit, 2 / 3);
  near(r.hist[0], 1 / 3);
  near(r.hist[1], 1 / 3);
  assert.equal(r.miss, 0);
  assert.equal(exact(white, {}, [5, 5, 2]).raw, 5);
  assert.equal(exact(white, { mode: "check", def: 5 }, [5, 5, 2]).hit, 1);
});
test("two blanks miss, one redraw reduces 1/9 to 1/27", () => {
  for (const rr of [0, 1]) {
    const r = engine().sim(empowered, { ...options, rr }, 80000);
    near(r.miss, 1 / (9 * 3 ** rr));
    near(r.emp, 1 - r.miss);
  }
});
test("full token blocks and optional budgets", () => {
  const e = engine();
  const pools = e.configs(options);
  assert.deepEqual([...new Set(pools.map((c) => c.t))].sort(), [0, 1, 2]);
  for (const c of pools) assert.equal(c.cost, 3 * c.t);
  assert.equal(e.configs({ ...options, spend: "max", w: 1 }).length, 0);
  const rear = e.configs({ ...options, w: 3, extra: 5 });
  assert.ok(rear.some((c) => c.cost === 8 && c.t === 1));
  for (const c of rear) assert.ok(c.cost >= 3 * c.t && c.cost <= 3 * c.t + 5);
});
test("Prescient hit before Defense, even with zero HP and no refund", () => {
  const r = exact(
    { ...empowered, pred: "hit" },
    { ability: "ps", def: 6, mod: 1 },
    [0, 2],
  );
  assert.deepEqual([r.correct, r.raw, r.avg, r.miss, r.emp], [1, 6, 1, 0, 1]);
  const zero = exact(
    { ...empowered, pred: "hit" },
    { ability: "ps", def: 7 },
    [0, 2],
  );
  assert.deepEqual([zero.hit, zero.miss, zero.emp], [0, 0, 1]);
});
test("miss prediction spends free redraw first, then paid, refunds only final miss", () => {
  const c = { ...empowered, pred: "miss" },
    o = { ability: "ps", rr: 1 };
  for (const [faces, expected] of [
    [
      [0, 0, 2],
      [1, 0, 1, 0],
    ],
    [
      [0, 0, 0, 2],
      [1, 1, 1, 0],
    ],
    [
      [0, 0, 0, 0],
      [1, 0, 0, 1],
    ],
  ]) {
    const r = exact(c, o, faces);
    assert.deepEqual([r.freeUsed, r.net, r.emp, r.miss], expected);
  }
  const rescued = exact({ ...c, pred: "hit" }, o, [0, 0, 2]);
  assert.deepEqual([rescued.correct, rescued.raw, rescued.net], [0, 3, 1]);
});
test("Quill optimal inclusive five-value window covers white sums 0..4 except 4+critical continuations above 4", () => {
  // Above 4 requires two criticals followed by a nonblank.
  const r = engine().sim(white, { ...options, ability: "qt", mod: 12 }, 100000);
  assert.equal(r.guess, 2);
  near(r.guessChance, 1 - 1 / 54);
  near(r.animus, 4 + 1 / 54);
});
test("Quill timing, misses, redraw and Empower interaction", () => {
  const o = { ability: "qt", rr: 1, mod: 10, def: 20, hp: 1 };
  const r = exact(empowered, o, [0, 0, 5, 4]);
  assert.deepEqual([r.guess, r.raw, r.animus, r.net, r.emp], [7, 19, 4, 1, 1]);
  assert.equal(exact(empowered, o, [0, 0, 0]).animus, 5);
});

test("story round stops at Defense and counts repeated rerolls even on failure", () => {
  const round = { mode: "round", goal: "avg", def: 3, rr: 2 };
  const pass = exact(empowered, round, [0, 0, 0, 2]);
  assert.deepEqual([pass.hit, pass.net, pass.hist], [1, 2, [0, 1]]);
  const fail = exact(empowered, round, [0, 0, 0, 0]);
  assert.deepEqual(
    [fail.miss, fail.net, fail.emp, fail.hist],
    [1, 2, 1, [1, 0]],
  );
  assert.equal(exact(empowered, round, [0, 2]).net, 0);
});
test("check counts difficulty multiples and ignores blanks from criticals", () => {
  const pool = { pool: [2, 0, 0, 0], t: 0 };
  const result = exact(pool, { mode: "check", def: 2 }, [0, 5, 5, 0]);
  assert.deepEqual([result.hit, result.avg, result.miss], [1, 2, 0]);
});
test("Defense 2 and 6 HP favors three whites plus yellow over four", () => {
  const { directCombat, rankPools } = engine();
  const o = { ...options, def: 2, hp: 6, goal: "avg" };
  const rows = Array.from({ length: 11 }, (_, w) =>
    directCombat({ pool: [w, 1, 0, 0], t: 0 }, o),
  );
  near(rows[3].avg, 1.83567, 0.00001);
  near(rows[4].avg, 1.80364, 0.00001);
  near(rows[3].hit, 16 / 27, 1e-12);
  for (const r of rows)
    near(
      r.hist.reduce((a, b) => a + b),
      1,
      1e-12,
    );
  rankPools(rows, o);
  assert.equal(rows[0].pool[0], 3);
  rankPools(rows, { ...o, goal: "hit" });
  assert.equal(rows[0].pool[0], 2);
});
test("3% window is inclusive, global and combat-only", () => {
  const { rankPools } = engine();
  const rows = [
    { avg: 1, hit: 0.5 },
    { avg: 0.97, hit: 0.6 },
    { avg: 0.969, hit: 0.9 },
  ];
  const o = { ...options, goal: "avg" };
  assert.equal(rankPools(rows, o).avg, 1);
  assert.equal(rows[0].avg, 0.97);
  rankPools(rows, { ...o, mode: "check" });
  assert.equal(rows[0].hit, 0.9);
});
test("break stops redraws, caps usable damage and preserves Quill rolls", () => {
  const o = { ability: "qt", def: 2, hp: 1, rr: 2, goal: "avg" };
  const r = exact(white, o, [5, 5, 2]);
  assert.deepEqual(
    [r.guess, r.effective, r.avg, r.net, r.kill, r.hist],
    [3, 2, 1, 0, 1, [0, 1]],
  );
  const ps = exact({ ...white, pred: "hit" }, { ...o, ability: "ps" }, [0]);
  assert.equal(ps.avg, 1);
  assert.equal(ps.net, 0);
});
test("one HP makes average loss equal to damage probability", () => {
  const e = engine();
  const o = { ...options, hp: 1, goal: "avg" };
  for (const r of [
    e.directCombat(white, o),
    e.sim(white, { ...o, rr: 1 }, 10000),
  ]) {
    near(r.avg, r.hit, 1e-12);
    near(r.avg, r.kill, 1e-12);
  }
});

test("global reliability window covers mixed colors and all Empower budgets", () => {
  const { configs, directCombat, rankPools } = engine();
  for (const extra of [0, 5]) {
    const o = {
      ...options,
      goal: "avg",
      y: 2,
      r: 1,
      b: 1,
      w: 6,
      extra,
      def: 4,
      hp: 5,
    };
    const rows = configs(o).map((c) => directCombat(c, o));
    assert.ok(rows.length > 40);
    assert.ok(rows.some((c) => c.pool.every((n) => n > 0)));
    assert.deepEqual([...new Set(rows.map((c) => c.t))].sort(), [0, 1, 2]);
    const floor = 0.97 * Math.max(...rows.map((c) => c.avg));
    const bestHit = Math.max(
      ...rows.filter((c) => c.avg >= floor).map((c) => c.hit),
    );
    rankPools(rows, o);
    assert.ok(rows[0].avg >= floor);
    assert.equal(rows[0].hit, bestHit);
  }
});

test("pre-armor total includes exploding dice and zeroes misses regardless of HP cap", () => {
  const e = engine();
  const c = { pool: [3, 1, 0, 0], t: 0 };
  for (const hp of [1, 6]) {
    const o = { ...options, def: 2, hp };
    near(e.directCombat(c, o).raw, 4, 1e-12);
    near(e.sim(c, o, 100000).raw, 4, 0.05);
  }
  near(e.directCombat({ pool: [0, 0, 1, 1], t: 0 }, options).raw, 5.4, 1e-12);
});
test("combat success ties favor capped damage before Empower and reroll costs", () => {
  const { rankPools } = engine();
  const rows = [
    { hit: 0.99, avg: 3, t: 0, net: 0 },
    { hit: 1, avg: 1, t: 0, net: 0 },
    { hit: 1, avg: 2, t: 2, net: 0 },
    { hit: 1, avg: 2, t: 1, net: 1 },
    { hit: 1, avg: 2, t: 1, net: 0.5 },
  ];
  const expected = [...rows].reverse();
  rankPools(rows, options);
  assert.deepEqual(rows, expected);
  rankPools(rows, { ...options, mode: "round" });
  assert.equal(rows[0].avg, 1);
});
test("added damage applies before armor, respects the HP cap and cannot rescue a miss", () => {
  const { directCombat } = engine();
  const o = { ...options, mod: 2, def: 2, hp: 1 };
  const pool = { pool: [2, 0, 0, 0], t: 0 };
  const result = directCombat(pool, o);
  near(result.avg, 8 / 9, 1e-12);
  near(result.hit, 8 / 9, 1e-12);
  assert.equal(exact(pool, o, [0, 0]).raw, 0);
  assert.equal(exact(white, o, [0]).avg, 1);
  assert.equal(exact(white, { ...o, rr: 1 }, [0]).net, 0);
});

test("rear Leap with two falcons keeps four free upgrades separate from a full token", () => {
  const pools = engine().configs({ ...options, w: 3, emp: 1, extra: 4 });
  assert.ok(pools.some(c => c.cost === 4 && c.t === 0));
  assert.ok(pools.some(c => c.cost === 7 && c.t === 1));
  for (const c of pools) {
    const upgrades = c.pool[1] + 2 * c.pool[2] + 3 * c.pool[3];
    assert.equal(upgrades, c.cost);
    assert.equal(c.t, upgrades > 4 ? 1 : 0);
    assert.ok(upgrades - 3 * c.t <= 4);
  }
});

test("Intercession uses one free redraw and at most one paid redraw", () => {
  const { intercession } = engine();
  for (const tokens of [0, 1]) {
    const pools = intercession(0, 1, tokens);
    assert.equal(pools.length, 10);
    const one = pools.find(c => c.n === 1);
    near(one.hit, tokens ? 19 / 27 : 5 / 9, 1e-10);
    near(one.paid, tokens ? 4 / 9 : 0, 1e-10);
    const three = pools.find(c => c.n === 3);
    near(three.hit, tokens ? 232 / 243 : 8 / 9, 1e-10);
    for (const c of pools) near(c.avg, c.hit, 1e-10);
  }
});

test("Intercession counts critical bonus dice and caps multiple successes", () => {
  const { intercession } = engine();
  const one = intercession(0, 2, 0).find(c => c.n === 1);
  near(one.avg, 5 / 9 + (1 / 6) * (5 / 9) + (2 / 3) * (1 / 18), 1e-10);
  const pools = intercession(2, 6, 0);
  assert.equal(pools[0].n, 6);
  for (const c of pools) {
    assert.ok(c.avg <= pools[0].avg && c.avg <= 4 * c.hit + 1e-10);
  }
});
