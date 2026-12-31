// node --test tests/engine.test.mjs
// Checks the browser engine against answers that pathlight/access.py wrote.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { Tree, applied, breakIns, closeWay, command, count, difference, octal, power } from "../site/engine.js";
import sample from "../site/sample.js";
import findings from "../site/sample_findings.js";

const cases = JSON.parse(readFileSync(new URL("./engine_cases.json", import.meta.url)));
const person = name => sample.people.findIndex(p => p.name === name);
const at = (tree, path) => tree.byPath.get(path);

test("gives the same answers as Python for every person and file", () => {
  let checked = 0;
  for (const c of cases) {
    const tree = new Tree(c);
    c.people.forEach((who, i) => {
      assert.deepEqual([...tree.answers(who)], c.answers[i], who.name);
      checked += c.answers[i].length;
    });
  }
  assert.ok(checked > 40_000);
});

test("a planned mode counts as if it were real", () => {
  for (const c of cases.slice(1)) {
    const real = new Tree(c), plan = new Map(), rows = c.nodes.map(r => [...r]);
    for (let i = 0; i < rows.length; i += 7) { rows[i][3] ^= 0o1053; plan.set(i, rows[i][3]); }
    const changed = new Tree({ ...c, nodes: rows });
    for (const who of c.people) assert.deepEqual(real.answers(who, plan), changed.answers(who));
  }
});

test("chmod changes can be applied and written back", () => {
  assert.equal(applied(0o666, "o-w"), 0o664);
  assert.equal(applied(0o777, "+t"), 0o1777);
  assert.equal(applied(0o6755, "ug-s"), 0o755);
  assert.equal(applied(0o644, "go-rwx"), 0o600);
  assert.equal(applied(0o644, ""), 0o644);
  for (let before = 0; before < 0o10000; before += 37)
    for (let after = 0; after < 0o10000; after += 101) {
      const change = difference(before, after);
      assert.equal(change ? applied(before, change) : before, after, `${octal(before)} ${octal(after)} ${change}`);
    }
});

test("commands quote names, and strange names get no command", () => {
  const c = (path, mode = 0o664) => command({ path, mode: 0o666 }, mode);
  assert.equal(c("/srv/a.txt"), "chmod o-w -- /srv/a.txt");
  assert.equal(c("/srv/it's $(x)"), `chmod o-w -- '/srv/it'"'"'s $(x)'`);
  assert.equal(c("/srv/a\\nb"), "");
  assert.equal(c("/srv/a\u202eb"), "");
  assert.equal(c("/srv/a", 0o666), "");
});

test("a stranger becomes arjun, then root, until the home folder is closed", () => {
  const tree = new Tree(sample), chain = breakIns(tree, 0).get(person("root"));
  assert.deepEqual(chain.map(s => [sample.people[s.to].name, s.how, tree.nodes[s.node].path]),
    [["arjun", "replace", "/home/arjun/.bashrc"], ["root", "change", "/etc/cron.daily/backup"]]);
  const plan = new Map([[at(tree, "/home/arjun"), 0o755]]);
  assert.equal(breakIns(tree, 0, plan).size, 0);
  assert.ok(breakIns(tree, person("arjun"), plan).has(person("root")));
});

test("break-ins agree with the answers of each account on the way", () => {
  const tree = new Tree(sample);
  sample.people.forEach((_, from) => {
    for (const steps of breakIns(tree, from).values()) {
      assert.equal(steps[0].from, from);
      for (const s of steps) assert.ok(tree.answers(tree.people[s.from])[s.node] & s.needs);
    }
  });
  assert.equal(breakIns(tree, person("root")).size, 0);
});

test("every fix in the sample removes the access it is about", () => {
  const tree = new Tree(sample);
  for (const f of findings[0]) {
    if (!["R1", "R3", "R5"].includes(f.rule)) continue;
    const plan = new Map([[f.change_node, applied(tree.nodes[f.change_node].mode, f.change)]]);
    const before = tree.answers(sample.people[0])[f.node], after = tree.answers(sample.people[0], plan)[f.node];
    const bit = { R1: 2, R3: 4, R5: 1 }[f.rule];
    assert.ok(before & bit && !(after & bit), f.sentence);
    assert.equal(command(tree.nodes[f.change_node], plan.get(f.change_node)), f.fix);
  }
});

test("counts and colours", () => {
  const tree = new Tree(sample), total = count(tree, tree.answers(sample.people[0]));
  assert.equal(total.files, sample.stats.files);
  assert.ok(total.any >= total.read && total.any < total.files);
  assert.deepEqual([0, 16, 17, 19, 23, 20, 49].map(power), [0, 0, 1, 2, 3, 3, 4]);
});

test("the offered change closes every break-in that permissions can close", () => {
  const tree = new Tree(sample);
  let closed = 0;
  sample.people.forEach((_, from) => {
    for (const to of breakIns(tree, from).keys()) {
      const fix = closeWay(tree, from, to);
      assert.ok(fix?.size, `${from} to ${to}`);
      assert.ok(!breakIns(tree, from, fix).has(to)); closed++;
    }
  });
  assert.ok(closed >= 4);
  assert.equal(closeWay(tree, 0, person("root")).get(at(tree, "/home/arjun")), 0o775);
});
