// Who can do what, worked out in the browser so that a fix can be tried before it is real.
// The access rules copy pathlight/access.py. tests/engine.test.mjs checks that both agree.

export const DIR = 0, FILE = 1, LINK = 2;
export const READ = 1, CHANGE = 2, DELETE = 4, RUN = 8, REACH = 16, UNSURE = 32;
const STICKY = 0o1000;

export class Tree {
  constructor(data) {
    this.people = data.people;
    this.users = data.users ?? {}; this.groups = data.groups ?? {};
    this.start = data.start ?? 0;
    this.nodes = data.nodes.map(([parent, name, kind, mode, uid, gid, acl], id) =>
      ({ id, parent, name, kind, mode, uid, gid, acl, children: [] }));
    for (const n of this.nodes) if (n.parent >= 0) this.nodes[n.parent].children.push(n.id);
    for (const n of this.nodes) {
      const up = this.nodes[n.parent];
      n.path = up ? (up.path === "/" ? "/" : up.path + "/") + n.name : n.name;
      n.depth = up ? up.depth + 1 : 0;
    }
    this.byPath = new Map(this.nodes.map(n => [n.path, n.id]));
  }

  /** What each person can do with every node. `plan` maps a node to the mode it would get. */
  answers(who, plan) {
    const { nodes } = this, out = new Uint8Array(nodes.length);
    // For each folder: can they pass through it and everything above, and is an ACL on the way?
    const open = new Uint8Array(nodes.length), doubt = new Uint8Array(nodes.length);
    for (const n of nodes) {
      const mode = plan?.get(n.id) ?? n.mode, up = nodes[n.parent];
      const reach = up ? open[up.id] === 1 : true;
      const unsureAbove = up ? doubt[up.id] === 1 : false;
      let code = 0;
      if (reach) {
        code |= REACH;
        if (n.kind !== LINK) {
          if (allows(n, mode, who, 4)) code |= READ;
          if (allows(n, mode, who, 2)) code |= CHANGE;
          if (allows(n, mode, who, 1)) code |= RUN;
        }
        if (up && mayRemove(up, plan?.get(up.id) ?? up.mode, n, who)) code |= DELETE;
        if (unsureAbove || n.acl || n.kind === LINK) code |= UNSURE;
      } else if (unsureAbove) code |= UNSURE;
      out[n.id] = code;
      open[n.id] = reach && allows(n, mode, who, 1) ? 1 : 0;
      // Past a folder that surely blocks, a later ACL changes nothing.
      doubt[n.id] = unsureAbove || (reach && n.acl) ? 1 : 0;
    }
    return out;
  }

  route(id) {
    const steps = [];
    for (let n = this.nodes[id]; n; n = this.nodes[n.parent]) steps.unshift(n);
    return steps;
  }

  /** Folders and files on the way, and where this person stops. */
  walk(id, who, plan) {
    let stopped = false;
    return this.route(id).map(n => {
      const mode = plan?.get(n.id) ?? n.mode, last = n.id === id;
      const passes = !stopped && (last || allows(n, mode, who, 1));
      const step = { node: n, mode, state: stopped ? "not reached" : last ? "end" : passes ? "open" : "shut" };
      if (!passes) stopped = true;
      return step;
    });
  }

  user(uid) { return this.users[uid] ?? `user ${uid}`; }
  group(gid) { return this.groups[gid] ?? `group ${gid}`; }
}

function allows(node, mode, who, bit) {
  if (who.uid === 0) return bit !== 1 || node.kind === DIR || (mode & 0o111) !== 0;
  if (who.uid === node.uid) return (mode >> 6 & bit) !== 0;
  if (who.gids.includes(node.gid)) return (mode >> 3 & bit) !== 0;
  return (mode & bit) !== 0;
}

function mayRemove(folder, mode, target, who) {
  if (!allows(folder, mode, who, 2) || !allows(folder, mode, who, 1)) return false;
  return !(mode & STICKY) || who.uid === 0 || who.uid === target.uid || who.uid === folder.uid;
}

/** 0 nothing, 1 can read, 2 can change, 3 can delete or replace, 4 not sure. The strongest one counts. */
export function power(code) {
  if (code & UNSURE) return 4;
  return code & DELETE ? 3 : code & CHANGE ? 2 : code & READ ? 1 : 0;
}

export function count(tree, answers) {
  const total = { files: 0, read: 0, change: 0, delete: 0, any: 0, unsure: 0 };
  for (const n of tree.nodes) {
    if (n.kind !== FILE) continue;
    const code = answers[n.id];
    total.files++;
    if (code & UNSURE) { total.unsure++; continue; }
    total.read += code & READ ? 1 : 0; total.change += code & CHANGE ? 1 : 0; total.delete += code & DELETE ? 1 : 0;
    total.any += code & (READ | CHANGE | DELETE) ? 1 : 0;
  }
  return total;
}

// --- break-in paths ---

const SHELL = new Set([".bashrc", ".profile", ".bash_profile", ".bash_login", ".zshrc", ".zshenv", ".zprofile"]);
const LOGIN = /^\/etc\/(profile|bash\.bashrc|profile\.d\/[^/]+\.sh)$/;
const JOB = /^\/etc\/(cron\.(hourly|daily|weekly|monthly)\/[^/.]+|systemd\/system\/[^/]+\.service)$/;

/** Files that hand over another account to whoever controls them. */
export function doorways(tree) {
  const found = [], root = tree.people.findIndex(p => p.uid === 0);
  tree.people.forEach((person, to) => {
    if (person.uid <= 0 || !person.home) return;
    for (const n of tree.nodes) {
      if (n.kind !== FILE) continue;
      const folder = tree.nodes[n.parent]?.path;
      if (folder === person.home && SHELL.has(n.name))
        found.push({ node: n.id, to, needs: CHANGE | DELETE, why: `It runs each time ${person.name} opens a shell.` });
      if (folder === `${person.home}/.ssh` && /^id_/.test(n.name) && !n.name.endsWith(".pub"))
        found.push({ node: n.id, to, needs: READ, why: `It is ${person.name}'s private login key. It works wherever the key is still accepted.` });
    }
  });
  if (root < 0) return found;
  for (const n of tree.nodes) {
    if (n.kind !== FILE) continue;
    const needs = CHANGE | DELETE, to = root;
    if (JOB.test(n.path)) found.push({ node: n.id, to, needs, why: "Root runs it on a schedule or at start-up." });
    else if (LOGIN.test(n.path)) found.push({ node: n.id, to, needs, why: "It runs when root logs in." });
    else if (n.path === "/etc/passwd" || n.path === "/etc/shadow")
      found.push({ node: n.id, to, needs, why: "It decides who may log in, and as whom." });
  }
  return found;
}

/** The shortest chain of accounts from one person to every other person they could become. */
export function breakIns(tree, from, plan, doors = doorways(tree), cache = new Map()) {
  const came = new Map([[from, null]]), queue = [from];
  while (queue.length) {
    const at = queue.shift();
    if (tree.people[at].uid === 0) continue;   // root has everything already
    if (!cache.has(at)) cache.set(at, tree.answers(tree.people[at], plan));
    const can = cache.get(at);
    for (const door of doors) {
      const code = can[door.node];
      if (came.has(door.to) || code & UNSURE || !(code & door.needs)) continue;
      const how = door.needs === READ ? "read" : code & CHANGE ? "change" : "replace";
      came.set(door.to, { from: at, how, ...door });
      queue.push(door.to);
    }
  }
  const chains = new Map();
  for (const end of came.keys()) {
    if (end === from) continue;
    const steps = [];
    for (let at = end; came.get(at); at = came.get(at).from) steps.unshift(came.get(at));
    chains.set(end, steps);
  }
  return chains;
}

// --- trying a change ---

const BITS = { r: 4, w: 2, x: 1 }, SHIFT = { u: 6, g: 3, o: 0 };

/** The mode after a chmod change such as "o-w", "go-rwx", "ug-s" or "+t". */
export function applied(mode, change) {
  for (const part of change.split(",")) {
    const [, who, sign, what] = part.match(/^([ugo]*)([+-])([rwxst]+)$/) ?? [];
    if (!sign) return mode;
    let bits = 0;
    for (const letter of what) {
      if (letter === "t") bits |= STICKY;
      else if (letter === "s") bits |= (who.includes("u") ? 0o4000 : 0) | (who.includes("g") ? 0o2000 : 0);
      else for (const w of who || "ugo") bits |= BITS[letter] << SHIFT[w];
    }
    mode = sign === "+" ? mode | bits : mode & ~bits;
  }
  return mode;
}

/** The chmod change that turns one mode into another, touching nothing else. */
export function difference(before, after) {
  const parts = [];
  for (const w of "ugo") {
    for (const [sign, bits] of [["-", before & ~after], ["+", after & ~before]]) {
      let letters = "";
      for (const l of "rwx") if (bits & BITS[l] << SHIFT[w]) letters += l;
      if (w === "u" && bits & 0o4000 || w === "g" && bits & 0o2000) letters += "s";
      if (letters) parts.push(w + sign + letters);
    }
  }
  if ((before ^ after) & STICKY) parts.push(after & STICKY ? "+t" : "-t");
  return parts.join(",");
}

/** The command for one planned change, or "" if the name cannot be written safely here. */
export function command(node, mode) {
  const change = difference(node.mode, mode);
  // Python shows hidden characters as \n or \x07, so a backslash means the real name differs.
  if (!change || /[\\\p{C}]|[^\P{Z} ]/u.test(node.path)) return "";
  const path = /^[\w@%+=:,./-]+$/.test(node.path) ? node.path : `'${node.path.replaceAll("'", `'"'"'`)}'`;
  return `chmod ${change} -- ${path}`;
}

export const octal = mode => mode.toString(8).padStart(3, "0");

/** Changes that stop one break-in: Map of node to new mode, or null if permissions alone cannot. */
export function closeWay(tree, from, to, plan = new Map()) {
  const doors = doorways(tree), next = new Map(plan), made = new Map();
  for (let round = 0; round < 12; round++) {
    const steps = breakIns(tree, from, next, doors).get(to);
    if (!steps) return made;
    const fixed = steps.some(s => {
      const target = tree.nodes[s.how === "replace" ? tree.nodes[s.node].parent : s.node], who = tree.people[s.from];
      if (target.uid === who.uid) return false;   // owners can always give themselves the right back
      const bit = s.how === "read" ? "r" : "w", mode = next.get(target.id) ?? target.mode;
      const closed = applied(mode, `${who.gids.includes(target.gid) ? "go" : "o"}-${bit}`);
      if (closed === mode) return false;
      next.set(target.id, closed); made.set(target.id, closed);
      return true;
    });
    if (!fixed) return null;
  }
  return null;
}
