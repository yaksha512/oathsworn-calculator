const { test } = require("node:test");
const assert = require("node:assert/strict");
const html = require("node:fs").readFileSync(
  __dirname + "/../index.html",
  "utf8",
);
const source = html.split("<script>")[1].split("function syncAbility")[0];
const engine = () =>
  new Function(source + ";return {sim,configs,inject(fn){random=fn}}")();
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
  assert.equal(
    exact(empowered, { ...o, quill: "initial" }, [0, 0, 5, 4]).guess,
    0,
  );
  assert.equal(exact(empowered, o, [0, 0, 0]).animus, 5);
  assert.equal(exact(empowered, { ...o, quill: "all" }, [0, 0, 0]).animus, 4);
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
