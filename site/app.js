// The Pathlight app. With a key in the address it talks to pathlight/app.py on this computer.
// Without one it shows the invented sample computer. Nothing here can change a file.
import { CHANGE, DELETE, DIR, FILE, READ, RUN, Tree, UNSURE, applied, breakIns, closeWay, command, count, difference, octal, power } from "./engine.js";
import { COLOURS, LightMap } from "./map.js";
import { $, list, make, number } from "./util.js";

const key = new URLSearchParams(location.hash.slice(1)).get("key");
const POWER_NAMES = ["Nothing", "Read", "Change", "Delete or replace", "Not sure"];
const LEVELS = ["Critical", "High", "Medium", "Low"];
// The same colours as on the map: what the problem lets someone do.
const RULE_COLOUR = { R1: COLOURS[2], R2: COLOURS[2], R3: COLOURS[3], R4: "#13233a", R5: COLOURS[1], R6: COLOURS[4], R7: COLOURS[1], R8: COLOURS[0] };

const state = { data: null, tree: null, person: 0, tab: "causes", selected: -1, plan: new Map(), findings: new Map(), cause: null, before: false };
const map = new LightMap($("map"), { pick: select, hover: showTip });
const button = (text, className, click) => { const b = make("button", text, className); b.type = "button"; b.onclick = click; return b; };
const code = text => make("code", text);
const who = (i = state.person) => state.tree.people[i];
const called = p => p.uid === -1 ? "A stranger" : p.name;

// --- where the data comes from ---

async function call(path, body) {
  let reply;
  try {
    reply = await fetch(path, { method: "POST", headers: { "X-Pathlight-Key": key, "Content-Type": "application/json" }, body: JSON.stringify(body) });
  } catch { throw new Error("Pathlight is no longer running. Start it again in your terminal."); }
  const data = await reply.json();
  if (!reply.ok) throw new Error(data.error);
  return data;
}

async function findingsFor(person) {
  const { data, findings } = state;
  if (!findings.has(person))
    findings.set(person, key ? call("/api/findings", { scan: data.scan, person }) : import("./sample_findings.js").then(m => m.default[person]));
  return findings.get(person);
}

async function load(folder) {
  $("busy").hidden = false;
  try {
    const old = state.tree, data = key ? await call("/api/scan", folder ? { folder } : {}) : (await import("./sample.js")).default;
    const same = state.data?.scanned === data.scanned;
    state.data = data; state.tree = new Tree(data);
    state.findings = new Map(); state.plan = new Map(); state.cause = null; state.selected = -1;
    if (!same) state.person = 0;
    state.person = Math.min(state.person, data.people.length - 1);
    map.setTree(state.tree);
    map.fit(data.start, true);
    $("place-name").textContent = key ? data.scanned : "Sample computer";
    $("again").hidden = !key;
    showAll();
    if (same && old) tellChanges(old, state.tree);
    else if (data.stopped) toast(`This folder is very big. Only the first ${number(data.nodes.length)} items are shown.`);
    return true;
  } finally { $("busy").hidden = true; }
}

function tellChanges(old, fresh) {
  let changed = 0, added = 0;
  for (const n of fresh.nodes) {
    const was = old.nodes[old.byPath.get(n.path)];
    if (!was) added++;
    else if (was.mode !== n.mode || was.uid !== n.uid || was.gid !== n.gid) changed++;
  }
  const gone = old.nodes.length + added - fresh.nodes.length;
  toast(changed + added + gone ? `Since the last scan: ${changed} with new permissions, ${added} new, ${gone} gone.` : "Nothing has changed since the last scan.");
}

// --- drawing everything ---

const activePlan = () => state.before ? undefined : state.plan;

function showAll(wave = true) {
  const { tree } = state;
  state.answers = tree.people.map(p => tree.answers(p, activePlan()));
  state.counts = state.answers.map(a => count(tree, a));
  map.light(state.answers[state.person], wave);
  showPeople(); showReach(); showPanel(); showDetail(); showPlan();
}

function showPeople() {
  const { tree, counts } = state, box = $("people"), focused = box.contains(document.activeElement);
  const rows = tree.people.map((p, i) => {
    const c = counts[i], b = button("", "person", () => choose(i));
    b.setAttribute("role", "radio"); b.setAttribute("aria-checked", i === state.person); b.tabIndex = i === state.person ? 0 : -1;
    b.title = p.text;
    const bar = make("i"), kinds = [0, 0, 0, 0, 0];
    for (const n of tree.nodes) if (n.kind === FILE) kinds[power(state.answers[i][n.id])]++;
    for (const k of [3, 2, 1, 4]) { const s = make("span"); s.style.width = `${100 * kinds[k] / Math.max(1, c.files)}%`; s.style.background = COLOURS[k]; bar.append(s); }
    b.append(make("b", called(p)), make("small", `${number(c.any)} files`), bar);
    return b;
  });
  box.replaceChildren(...rows);
  if (focused) rows[state.person].focus();
}

$("people").addEventListener("keydown", e => {
  const step = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[e.key];
  if (step) { e.preventDefault(); choose((state.person + step + state.tree.people.length) % state.tree.people.length); }
});

function choose(i) {
  state.person = i; state.cause = null; map.focus = null; map.trail = [];
  showAll();
}

function showReach() {
  const c = state.counts[state.person], p = who(), s = state.data.stats, box = $("reach");
  box.replaceChildren(`${called(p)} can reach ${number(c.any)} of ${number(c.files)} files`,
    make("small", `Can read ${number(c.read)}, change ${number(c.change)}, delete or replace ${number(c.delete)}.`
      + (s.unreadable ? ` ${number(s.unreadable)} folders could not be opened by you.` : "")));
  const kinds = [0, 0, 0, 0, 0];
  for (const n of state.tree.nodes) if (n.kind === FILE) kinds[power(state.answers[state.person][n.id])]++;
  $("legend").replaceChildren(...POWER_NAMES.map((name, k) => {
    if (k === 4 && !kinds[4]) return "";
    const row = make("span"), dot = make("i"); dot.style.setProperty("--c", COLOURS[k]); row.append(dot, `${name} ${number(kinds[k])}`); return row;
  }));
}

function showTip(id, x, y) {
  const tip = $("tip");
  tip.hidden = !(id > 0);
  if (tip.hidden) return;
  const n = state.tree.nodes[id], a = state.answers[state.person][id];
  tip.replaceChildren(make("b", n.name), summary(n, a));
  const room = map.canvas.clientWidth;
  tip.style.translate = `${Math.max(4, Math.min(x + 16, room - tip.offsetWidth - 8))}px ${y + 20 + tip.offsetHeight > map.canvas.clientHeight ? y - tip.offsetHeight - 12 : y + 20}px`;
}

function summary(n, a) {
  if (a & UNSURE) return "Not sure: an access list or a link is involved";
  const can = n.kind === DIR ? [[READ, "list"], [CHANGE, "add files"], [DELETE, "remove it"], [RUN, "pass through"]] : [[READ, "read"], [CHANGE, "change"], [DELETE, "delete"], [RUN, "run"]];
  const words = can.filter(([bit]) => a & bit).map(([, w]) => w);
  return words.length ? `Can ${list(words)}` : "Out of reach";
}

// --- problems, grouped by what causes them ---

const CAUSE = {
  R1: n => n === 1 ? "1 file can be changed" : `${n} files can be changed`,
  R2: () => "Open folder with no sticky bit",
  R3: n => n === 1 ? "1 file can be deleted or replaced" : `${n} files can be deleted or replaced`,
  R4: () => "Program lends out its owner's rights",
  R5: n => n === 1 ? "1 private file can be read" : `${n} private files can be read`,
  R6: n => n === 1 ? "1 file has no owner" : `${n} files have no owner`,
  R7: n => n === 1 ? "SSH file is too open" : `${n} SSH files are too open`,
  R8: n => n === 1 ? "1 risky file, shielded for now" : `${n} risky files, shielded for now`,
};

function group(findings) {
  const { tree } = state, groups = new Map();
  for (const f of findings) {
    const place = f.rule === "R3" ? f.change_node : ["R2", "R4"].includes(f.rule) ? f.node : tree.nodes[f.node].parent;
    const id = [f.level, f.rule, place, f.change].join(" ");
    if (!groups.has(id)) groups.set(id, { id, rule: f.rule, level: f.level, place, findings: [] });
    groups.get(id).findings.push(f);
  }
  return [...groups.values()].sort((a, b) => LEVELS.indexOf(a.level) - LEVELS.indexOf(b.level) || b.findings.length - a.findings.length);
}

const isDone = f => f.change && state.plan.has(f.change_node) && applied(state.plan.get(f.change_node), f.change) === state.plan.get(f.change_node);

async function showPanel() {
  const { tab, person, tree } = state, panel = $("panel");
  const ways = breakIns(tree, person, activePlan());
  $("ways-count").textContent = ways.size;
  for (const name of ["causes", "ways"]) { const t = $(`tab-${name}`); t.setAttribute("aria-selected", tab === name); t.tabIndex = tab === name ? 0 : -1; }
  panel.setAttribute("aria-labelledby", `tab-${tab}`);
  let findings;
  try { findings = await findingsFor(person); } catch (error) { panel.replaceChildren(make("p", error.message, "none")); return; }
  if (state.person !== person || state.tree !== tree || state.tab !== tab) return;   // something newer is on its way
  const groups = group(findings);
  $("causes-count").textContent = groups.length;
  const scroll = panel.scrollTop;
  if (tab === "causes") panel.replaceChildren(...groups.length ? groups.map(causeRow) : [make("p", `No problems found for ${called(who()).toLowerCase()}.`, "none")]);
  else panel.replaceChildren(...ways.size ? [...ways].map(([to, steps]) => wayCard(to, steps)) : [make("p", who().uid === 0 ? "Root already controls every account." : `${called(who())} cannot take over another account through the files in this scan.`, "none")]);
  panel.scrollTop = scroll;
}

function causeRow(g) {
  const first = g.findings[0], b = button("", "cause", () => openCause(g)), text = make("span");
  b.style.setProperty("--c", RULE_COLOUR[g.rule]);
  b.setAttribute("aria-pressed", state.cause === g.id);
  const done = g.findings.every(isDone);
  b.classList.toggle("done", done);
  const single = g.findings.length === 1 ? first.node : g.place;
  text.append(make("b", CAUSE[g.rule](g.findings.length)), code(state.tree.nodes[single]?.path ?? ""), make("small", done ? "Solved in your plan" : g.level, g.level === "Critical" && !done ? "critical" : ""));
  b.append(text);
  return b;
}

function openCause(g) {
  state.cause = g.id; map.trail = [];
  map.focus = new Set(g.findings.map(f => f.node));
  select(g.findings.length === 1 ? g.findings[0].node : g.place, g);
  showPanel();
}

function wayCard(to, steps) {
  const card = make("article", undefined, "way"), ol = make("ol"), { tree } = state;
  card.append(make("h3", `${called(who())} becomes ${tree.people[to].name}`));
  for (const s of steps) {
    const li = make("li");
    li.append(make("b", `${called(tree.people[s.from])} can ${s.how} `), code(tree.nodes[s.node].path), `. ${s.why}`);
    ol.append(li);
  }
  const row = make("div", undefined, "row"), fix = closeWay(tree, state.person, to, state.plan);
  row.append(button("Show on the map", "quiet", () => {
    const at = tree.nodes[steps[0].node]; state.cause = null;
    map.focus = null; map.trail = steps.map(s => s.node); map.fit(steps.length > 1 ? state.data.start : at.parent);
    if (innerWidth < 768) $("map").scrollIntoView({ block: "center" });
  }));
  if (fix && !state.before) row.append(button("Try to close it", "go", () => { map.trail = []; for (const [id, mode] of fix) tryMode(id, mode, false); showAll(); }));
  card.append(ol, row);
  return card;
}

for (const name of ["causes", "ways"]) {
  $(`tab-${name}`).onclick = () => { state.tab = name; showPanel(); };
  $(`tab-${name}`).onkeydown = e => { if (/^Arrow(Left|Right)$/.test(e.key)) { state.tab = name === "ways" ? "causes" : "ways"; showPanel(); $(`tab-${state.tab}`).focus(); } };
}

// --- one file or folder ---

function select(id, cause) {
  if (!cause) { state.cause = null; map.focus = null; }
  state.selected = id; state.group = cause; map.selected = id;
  const n = state.tree.nodes[id];
  map.fit(n.kind === DIR ? id : n.parent);
  showDetail(); if (!cause) showPanel();
  $("detail").scrollTop = 0;
}

function closeDetail() {
  state.selected = -1; state.cause = state.group = null; map.selected = -1; map.focus = null; map.trail = []; map.fit(state.data.start);
  showDetail(); showPanel();
}

async function showDetail() {
  const box = $("detail"), { tree, selected: id } = state;
  box.hidden = id < 0;
  if (id < 0) return;
  const n = tree.nodes[id], plan = activePlan(), mode = plan?.get(id) ?? n.mode, head = make("header"), shut = button("×", "close", closeDetail);
  shut.setAttribute("aria-label", "Close");
  head.append(make("h2", n.name), shut);
  const parts = [head, make("p", `${n.kind === DIR ? "Folder" : n.kind === FILE ? "File" : "Link or device"}, mode ${octal(mode)}. Owner ${tree.user(n.uid)}, group ${tree.group(n.gid)}.`)];
  const reasons = make("div"); parts.push(reasons);

  parts.push(make("h3", `The way in for ${called(who()).toLowerCase()}`));
  const route = make("ol", undefined, "route");
  for (const s of tree.walk(id, who(), plan)) {
    const li = make("li", undefined, s.state === "end" || s.state === "open" ? "open" : s.state === "shut" ? "shut" : "far"), b = button(s.node.name, "", () => select(s.node.id));
    li.append(make("i"), b, code(octal(s.mode)));
    if (s.state === "shut") b.append(" stops them"); if (s.state === "not reached") li.append(make("span", "not reached", "unseen"));
    route.append(li);
  }
  parts.push(route, make("h3", "Who can do what"), rights(n));
  if (n.kind !== 2) parts.push(make("h3", "Try other permissions"), switches(n, mode));
  box.replaceChildren(...parts);

  let findings = [];
  try { findings = state.group?.findings ?? (await findingsFor(state.person)).filter(f => f.node === id); } catch { /* the panel shows the reason */ }
  if (state.selected !== id || !reasons.isConnected) return;
  const shown = state.group && findings.length > 1 ? [findings[0]] : findings;
  reasons.replaceChildren(...shown.map(f => reason(f, state.group && findings.length > 1 ? findings : [f])));
}

function reason(f, all) {
  const box = make("div", undefined, "why"), row = make("div", undefined, "row"), { tree } = state;
  if (all.length > 1) box.append(make("p", `${number(all.length)} files share this cause. For example, ${tree.nodes[f.node].name}:`));
  box.append(make("p", f.sentence));
  if (f.reason) box.append(make("p", `Not fully checked: ${f.reason}.`));
  box.append(make("small", f.warning));
  const attempt = change => () => { for (const x of all) tryMode(x.change_node, applied(state.plan.get(x.change_node) ?? tree.nodes[x.change_node].mode, change), false); if (innerWidth < 768) closeDetail(); showAll(); };
  if (f.change && !state.before) {
    const done = all.every(isDone);
    const go = button(done ? "In your plan" : all.length > 1 && f.rule !== "R3" ? `Try the fix on ${all.length}` : "Try this fix", "go", attempt(f.change));
    go.disabled = done; row.append(go);
    if (f.other_fix) row.append(button("Keep it shared, add +t", "quiet", attempt("+t")));
  } else if (!f.change) box.append(make("small", "Pathlight cannot try this one here, because it changes the owner. The command is:"), code(f.fix));
  box.append(row);
  return box;
}

function rights(n) {
  const table = make("table"), head = make("tr"), body = make("tbody"), thead = make("thead");
  const names = n.kind === DIR ? [["List", READ, 1], ["Add", CHANGE, 2], ["Remove", DELETE, 3], ["Pass", RUN, 1]] : [["Read", READ, 1], ["Change", CHANGE, 2], ["Delete", DELETE, 3], ["Run", RUN, 1]];
  for (const text of ["", ...names.map(x => x[0])]) { const th = make("th", text); th.scope = "col"; head.append(th); }
  state.tree.people.forEach((p, i) => {
    const tr = make("tr", undefined, i === state.person ? "me" : ""), th = make("th", called(p)), a = state.answers[i][n.id]; th.scope = "row"; tr.append(th);
    for (const [, bit, colour] of names) {
      const td = make("td"), yes = a & bit, cell = make("span", a & UNSURE ? "?" : yes ? "yes" : "no", yes && !(a & UNSURE) ? "yes" : "");
      cell.style.setProperty("--c", COLOURS[colour]); td.append(cell); tr.append(td);
    }
    body.append(tr);
  });
  thead.append(head); table.append(thead, body);
  return table;
}

function switches(n, mode) {
  const table = make("table", undefined, "bits"), body = make("tbody");
  for (const [name, letter] of [["Owner", "u"], ["Group", "g"], ["Others", "o"]]) {
    const tr = make("tr"), th = make("th", name); th.scope = "row"; tr.append(th);
    for (const [bit, text] of [["r", "read"], ["w", "write"], ["x", n.kind === DIR ? "pass" : "run"]]) {
      const has = applied(mode, `${letter}+${bit}`) === mode, td = make("td"), b = button(text, "", () => tryMode(n.id, applied(mode, `${letter}${has ? "-" : "+"}${bit}`)));
      b.setAttribute("aria-pressed", has); b.disabled = state.before; b.setAttribute("aria-label", `${name} may ${text}`); td.append(b); tr.append(td);
    }
    body.append(tr);
  }
  table.append(body);
  return table;
}

// --- the plan: changes that are only tried, never made ---

function tryMode(id, mode, show = true) {
  if (mode === state.tree.nodes[id].mode) state.plan.delete(id); else state.plan.set(id, mode);
  if (show) showAll();
}

function commands() {
  const { tree, plan } = state;
  return [...plan].map(([id, mode]) => command(tree.nodes[id], mode) || `# ${tree.nodes[id].name} has a special name. Change it by hand: ${difference(tree.nodes[id].mode, mode)}`);
}

const script = () => ["#!/bin/sh", "# Made by Pathlight. Read every line before you run it.", "# Each line changes the permissions of one file or folder.", "", ...commands(), ""].join("\n");

function showPlan() {
  const box = $("plan"), { plan, tree } = state;
  box.hidden = !plan.size;
  if (!plan.size) { state.before = false; box.replaceChildren(); return; }
  const lost = tree.people.map((p, i) => {
    const before = tree.answers(p), after = tree.answers(p, plan);
    let less = 0, more = 0;
    for (const n of tree.nodes) if (n.kind === FILE) { const all = READ | CHANGE | DELETE | RUN; if (before[n.id] & all & ~after[n.id]) less++; if (after[n.id] & all & ~before[n.id]) more++; }
    return { name: called(p), less, more };
  }).filter(x => x.less || x.more);
  const words = lost.map(x => `${x.name}: ${[x.less && `loses rights on ${number(x.less)}`, x.more && `gains rights on ${number(x.more)}`].filter(Boolean).join(", ")}`);
  const about = make("div"), chips = make("ul"), row = make("div", undefined, "row");
  about.append(make("h2", `Trying ${plan.size} ${plan.size === 1 ? "change" : "changes"}`), make("p", words.length ? `${words.slice(0, 3).join(". ")}${words.length > 3 ? `. And ${words.length - 3} more people` : ""}.` : "Nobody's access changes."));
  for (const [id, mode] of [...plan].slice(0, 40)) {
    const li = make("li", `${difference(tree.nodes[id].mode, mode)} ${tree.nodes[id].name}`), x = button("×", "", () => { plan.delete(id); showAll(); });
    li.title = tree.nodes[id].path; x.setAttribute("aria-label", `Take back the change to ${tree.nodes[id].name}`); li.append(x); chips.append(li);
  }
  const flip = button(state.before ? "Show after" : "Show before", "quiet", () => { state.before = !state.before; showAll(); $("plan").querySelector("[data-flip]").focus(); });
  flip.dataset.flip = "";
  row.append(flip, button("Copy commands", "quiet", async () => { try { await navigator.clipboard.writeText(commands().join("\n")); toast("Copied. Read them before you run them."); } catch { toast("Copying is blocked here. Download the script instead."); } }),
    button("Download script", "go", () => { const a = make("a"); a.href = URL.createObjectURL(new Blob([script()], { type: "text/x-shellscript" })); a.download = "pathlight-fixes.sh"; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000); }),
    button("Clear", "quiet", () => { plan.clear(); showAll(); }));
  box.replaceChildren(about, chips, row);
}

// --- ask ---

const VERBS = { read: READ, open: READ, see: READ, change: CHANGE, edit: CHANGE, write: CHANGE, delete: DELETE, replace: DELETE, remove: DELETE, run: RUN };
const VERB = Object.keys(VERBS).join("|");

function find(text, most = 8) {
  const words = text.toLowerCase().replace(/["'?]/g, "").trim(), found = [];
  if (!words) return found;
  const score = n => { const name = n.name.toLowerCase(); return name === words || n.path.toLowerCase() === words ? 0 : name.startsWith(words) ? 1 : name.includes(words) ? 2 : words.includes("/") && n.path.toLowerCase().includes(words) ? 3 : 9; };
  for (const n of state.tree.nodes) { const s = score(n); if (s < 9) found.push([s, n]); }
  return found.sort((a, b) => a[0] - b[0] || a[1].depth - b[1].depth).slice(0, most).map(x => x[1]);
}

const personCalled = text => state.tree.people.findIndex(p => p.name.toLowerCase() === text.toLowerCase().replace(/^an? /, ""));

function answersTo(text) {
  const { tree, answers } = state, hits = [];
  const hit = (title, detail, act, mark) => hits.push({ title, detail, act, mark });
  let m = text.match(new RegExp(`^who can (${VERB})\\s+(.+)$`, "i"));
  if (m) {
    const bit = VERBS[m[1].toLowerCase()];
    for (const n of find(m[2], 6)) {
      const can = tree.people.filter((_, i) => answers[i][n.id] & bit && !(answers[i][n.id] & UNSURE)).map(p => p.uid === -1 ? "everyone" : p.name);
      const unsure = answers.some(a => a[n.id] & UNSURE);
      hit(can[0] === "everyone" ? "Everyone on this computer" : can.length ? list(can) : "Nobody", n.path, () => select(n.id), unsure ? "Not sure for some" : undefined);
    }
    return hits;
  }
  m = text.match(new RegExp(`^can (.+?) (${VERB})\\s+(.+)$`, "i"));
  if (m && personCalled(m[1]) >= 0) {
    const i = personCalled(m[1]), bit = VERBS[m[2].toLowerCase()];
    for (const n of find(m[3], 6)) {
      const a = answers[i][n.id], stop = tree.walk(n.id, tree.people[i], activePlan()).find(s => s.state === "shut");
      hit(a & UNSURE ? "Not sure, an access list or a link is involved" : a & bit ? "Yes" : stop ? `No, "${stop.node.name}" stops them` : "No", n.path, () => { if (state.person !== i) choose(i); select(n.id); });
    }
    return hits;
  }
  m = text.match(new RegExp(`^what can (.+?) (${VERB})\\??$`, "i"));
  if (m && personCalled(m[1]) >= 0) {
    const i = personCalled(m[1]), bit = VERBS[m[2].toLowerCase()], ids = tree.nodes.filter(n => n.kind === FILE && answers[i][n.id] & bit && !(answers[i][n.id] & UNSURE)).map(n => n.id);
    hit(`${number(ids.length)} files`, "Show them on the map", () => { choose(i); map.focus = new Set(ids); map.fit(state.data.start); });
    return hits;
  }
  const p = personCalled(text.replace(/^(see )?as /i, ""));
  if (p >= 0) hit(`See it as ${called(tree.people[p]).toLowerCase()}`, tree.people[p].text, () => choose(p));
  for (const n of find(text)) hit(n.name, n.path, () => select(n.id));
  return hits;
}

function examples() {
  const { tree } = state, names = tree.people.map(p => p.name), target = tree.nodes.findLast(n => n.kind === FILE && n.name.length < 18 && !/\d/.test(n.name)) ?? tree.nodes.at(-1);
  return key ? [`who can change ${target.name}`, `what can stranger read`, `can ${names[1] ?? "root"} delete ${target.name}`]
    : ["who can change backup", "what can meera delete", "can kabir read shop.key", "who can read .env"];
}

const asked = $("ask-text"); let hits = [], at = 0;
function openAsk(text = "") { asked.value = text; showHits(); $("ask-box").showModal(); asked.focus(); }
function showHits() {
  const text = asked.value.trim(), box = $("ask-list"); at = 0;
  if (!text) { hits = []; box.replaceChildren(make("p", "Ask in plain words, or type part of a file name."), ...examples().map(x => button(x, "hit", () => { asked.value = x; showHits(); asked.focus(); }))); return; }
  hits = answersTo(text);
  const rows = hits.map(h => { const b = button("", "hit", () => take(h)), t = make("b", h.title); b.append(t); if (h.mark) b.append(" ", make("em", h.mark)); b.append(code(h.detail)); return b; });
  box.replaceChildren(...rows.length ? rows : [make("p", "No file or person matches. Try part of a file name, or \"who can change\" and a name.")]);
  mark();
}
const mark = () => [...$("ask-list").querySelectorAll(".hit")].forEach((b, i) => b.classList.toggle("on", hits.length > 0 && i === at));
function take(h) { $("ask-box").close(); h.act(); }
asked.oninput = showHits;
asked.onkeydown = e => {
  if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); if (hits.length) { at = (at + (e.key === "ArrowDown" ? 1 : -1) + hits.length) % hits.length; mark(); } }
  if (e.key === "Enter") { e.preventDefault(); if (hits[at]) take(hits[at]); }
};
$("ask").onclick = () => openAsk();
addEventListener("keydown", e => {
  if (document.querySelector("dialog[open]") || /^(INPUT|TEXTAREA)$/.test(e.target.tagName)) return;
  if (e.key === "/" || (e.key === "k" && (e.ctrlKey || e.metaKey))) { e.preventDefault(); openAsk(); }
  if (e.key === "Escape" && state.selected >= 0) closeDetail();
});

// --- choosing a folder ---

$("place").onclick = () => {
  const box = $("place-box"), row = make("div", undefined, "row"), shut = button("Close", "quiet", () => box.close());
  const title = make("h2", key ? "Scan a folder" : "This is an invented computer"); title.id = "place-title";
  if (!key) {
    box.replaceChildren(title, make("p", "Its people and files are made up, so you can try everything. To see your own computer, run this in the project folder on Linux or WSL2:"),
      make("pre", "python3 -m pathlight.app ~"), make("p", "It prints an address that only your computer can open. Nothing is uploaded, and no file is ever changed."), row);
    row.append(shut);
  } else {
    const form = make("form"), input = make("input"), bad = make("p", "", "bad"), go = make("button", "Scan", "go");
    input.value = state.data?.scanned ?? "~"; input.spellcheck = false; input.setAttribute("aria-label", "Folder");
    bad.setAttribute("role", "alert");
    form.append(input, bad, row); row.append(go, ...["~", "/etc", "/srv", "/usr/local"].map(f => button(f, "quiet", () => { input.value = f; form.requestSubmit(); })), shut);
    form.onsubmit = async e => { e.preventDefault(); bad.textContent = ""; go.disabled = true; try { if (await load(input.value)) box.close(); } catch (error) { bad.textContent = error.message; } go.disabled = false; };
    box.replaceChildren(title, make("p", "Pathlight reads names and permissions. It never opens a file."), form);
  }
  box.showModal();
};
$("again").onclick = () => load(state.data.scanned).catch(error => toast(error.message));

let hiding;
function toast(text) { const t = $("toast"); t.textContent = text; t.hidden = false; clearTimeout(hiding); hiding = setTimeout(() => { t.hidden = true; }, 5000); }

$("in").onclick = () => map.zoom(1.5); $("out").onclick = () => map.zoom(1 / 1.5); $("all").onclick = () => map.fit(state.data.start);

await document.fonts.load('600 15px "Funnel Sans"').catch(() => {});
try { await load(); } catch (error) { $("busy").hidden = false; $("busy").replaceChildren(make("p", error.message)); }
