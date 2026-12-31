// The landing page. Every number and answer on it is worked out from the sample computer
// by the same engine as the app, or comes from the saved test results.
import data from "./data.js";
import { CHANGE, FILE, READ, Tree, applied, breakIns, closeWay, command, count } from "./engine.js";
import { LightMap, layout } from "./map.js";
import sample from "./sample.js";
import { $, calm, clamp, list, make, number, ramp } from "./util.js";

const tree = new Tree(sample), person = name => tree.people.findIndex(p => p.name === name), id = path => tree.byPath.get(path);
const STRANGER = 0, ARJUN = person("arjun"), ROOT = person("root");
const answers = tree.people.map(p => tree.answers(p));
const way = breakIns(tree, STRANGER).get(ROOT), closed = closeWay(tree, STRANGER, ROOT);

// --- words and numbers ---

const [shutId, shutMode] = [...closed][0];
$("close-command").textContent = command(tree.nodes[shutId], shutMode);
document.querySelector("[data-n=stranger]").textContent = number(count(tree, answers[STRANGER]).any);
$("many").textContent = number(sample.warnings.many); $("few").textContent = number(sample.warnings.causes);

function whoCan(bit, path) {
  const names = tree.people.filter((_, i) => answers[i][id(path)] & bit).map(p => p.uid === -1 ? "everyone" : p.name);
  return names[0] === "everyone" ? "Everyone on this computer" : list(names);
}
const stops = (name, path) => tree.walk(id(path), tree.people[person(name)]).find(s => s.state === "shut");
const wall = stops("kabir", "/etc/ssl/private/shop.key");
for (const [question, answer, detail] of [
  ["who can change backup", whoCan(CHANGE, "/etc/cron.daily/backup"), "/etc/cron.daily/backup, a job that root runs"],
  ["can kabir read shop.key", wall ? "No" : "Yes", wall && `The folder "${wall.node.name}" stops him first, whatever the file says.`.replace(" him", " the intern")],
  ["who can read .env", whoCan(READ, "/srv/shop/.env"), "/srv/shop/.env, where the passwords are"],
]) {
  const row = make("div"), dd = make("dd", answer);
  dd.append(make("small", detail)); row.append(make("dt", question), dd); $("asks").append(row);
}

const m = data.measured;
$("score").textContent = `Pathlight predicted what three people can do with ${number(m.files)} random files. Then a program became each person and tried it. Of ${number(m.answers)} answers, ${m.wrong === 0 ? "none were" : `${number(m.wrong)} were`} wrong.`;
const RULES = { "path": "Ignore the folders on the way", "first class": "Mix up owner, group and others", "group before owner": "Check the group before the owner",
  "sticky": "Ignore the sticky bit", "sticky folder owner": "Forget the folder's owner", "nothing broken": "Nothing switched off" };
const most = Math.max(...Object.values(m.broken));
$("bars").append(...Object.entries(m.broken).sort((a, b) => b[1] - a[1]).map(([name, wrong]) => {
  const row = make("div"), text = make("p"), track = make("i"), bar = make("i");
  bar.style.width = `${100 * wrong / most}%`; text.append(make("span", RULES[name] ?? name), make("span", `${number(wrong)} wrong`)); track.append(bar); row.append(text, track); return row;
}));

for (const box of document.querySelectorAll(".cmd")) {
  const b = box.querySelector("button");
  b.onclick = async () => {
    try { await navigator.clipboard.writeText(box.querySelector("code").textContent); b.textContent = "Copied"; }
    catch { getSelection().selectAllChildren(box.querySelector("code")); b.textContent = "Selected"; }
    setTimeout(() => { b.textContent = "Copy"; }, 1600);
  };
}

/** Run once, when the element first comes into view. */
function seen(element, run) {
  new IntersectionObserver((entries, watch) => { if (entries.some(e => e.isIntersecting)) { watch.disconnect(); run(); } }, { rootMargin: "120px" }).observe(element);
}

// --- one square for every 1,000 checked answers ---

seen($("squares"), () => {
  const canvas = $("squares"), pen = canvas.getContext("2d"), total = Math.round(m.answers / 1000), columns = 30, rows = Math.ceil(total / columns);
  const start = performance.now();
  const draw = now => {
    const ratio = Math.min(2, devicePixelRatio), w = canvas.clientWidth, s = w / columns, done = calm.matches ? total : clamp((now - start) / 1500) * total;
    canvas.style.aspectRatio = `${columns} / ${rows}`; canvas.width = w * ratio; canvas.height = s * rows * ratio; pen.scale(ratio, ratio);
    for (let i = 0; i < total; i++) { pen.fillStyle = i < done ? "#ffd02e" : "#cfdae6"; pen.beginPath(); pen.roundRect(i % columns * s + s * .1, Math.floor(i / columns) * s + s * .1, s * .8, s * .8, s * .18); pen.fill(); }
    if (done < total) requestAnimationFrame(draw);
  };
  requestAnimationFrame(draw); new ResizeObserver(() => draw(1e12)).observe(canvas.parentElement);
});

// --- before and after three fixes ---

seen($("slide"), async () => {
  await document.fonts.load('600 15px "Funnel Sans"').catch(() => {});
  const plan = new Map(["/home/arjun", "/home/meera", "/srv/shop"].map(p => [id(p), applied(tree.nodes[id(p)].mode, "o-rwx")]));
  const after = tree.answers(tree.people[STRANGER], plan);
  const place = layout(tree, innerWidth < 832 ? 1.05 : 1.75); $("slide").style.aspectRatio = place.width / place.height;
  for (const [name, codes] of [["before", answers[STRANGER]], ["after", after]]) { const view = new LightMap($(name), { still: true }); view.setTree(tree, place); view.light(codes, false); }
  $("side-before").textContent = `Before: a stranger reaches ${number(count(tree, answers[STRANGER]).any)} files`;
  $("side-after").textContent = `After: ${number(count(tree, after).any)}`;
  $("three").textContent = [...plan].map(([n, mode]) => command(tree.nodes[n], mode)).join("\n");
});
const slide = () => $("slide").style.setProperty("--at", `${$("range").value}%`);
$("range").addEventListener("input", slide); slide();

// --- the story ---

const story = $("story"), bar = $("top"), beats = [...document.querySelectorAll(".beat")];
const colour = () => bar.classList.toggle("on", story.getBoundingClientRect().bottom < 70);
addEventListener("scroll", colour, { passive: true }); colour();

async function tell() {
  const { Board } = await import("./board.js");
  const board = new Board($("board"), tree), W = board.place.width, far = (x, y, z) => [x * W, y * W, z * W];
  const near = node => { const [x, z] = board.spot(node); return [x / W, 0, z / W]; };
  const home = near(way[0].node), job = near(way[1].node);
  // Where the camera is and what it looks at, in board widths. `shift` moves the picture beside the words.
  const VIEWS = [
    { from: [-0.56, 0.78, 1.5], at: [0.02, 0, 0.02], codes: answers[STRANGER] },
    { from: [-0.45, 1.75, 1.7], at: [0, 0, 0], codes: answers[STRANGER] },
    { from: [home[0] - 0.12, 0.36, home[2] + 0.55], at: [home[0], 0, home[2]], codes: answers[STRANGER], pin: way[0].node, focus: true },
    { from: [job[0] - 0.12, 0.36, job[2] + 0.55], at: [job[0], 0, job[2]], codes: answers[ARJUN], wave: way[0].node, pin: way[1].node, focus: true },
    { from: [0.5, 1.5, 1.95], at: [0, 0, 0], codes: answers[ROOT], wave: way[1].node },
    { from: [-0.45, 1.75, 1.7], at: [0, 0, 0], codes: tree.answers(tree.people[STRANGER], closed), wave: way[0].node, pin: shutId },
  ];
  let wanted = 0, at = 0, beat = -1, width = 0, height = 0, visible = true, last = 0, waiting = 0, settle = 0;
  const pin = $("pin");
  const size = () => { width = board.canvas.clientWidth; height = board.canvas.clientHeight; if (width && height) { board.size(width, height); wake(); } };
  const read = () => { const r = story.getBoundingClientRect(); wanted = clamp(-r.top / (r.height - innerHeight)) * (VIEWS.length - 0.001); wake(); };
  const wake = () => { settle = 3; if (!waiting && visible) waiting = requestAnimationFrame(frame); };

  function frame(ms) {
    waiting = 0;
    const time = ms / 1000, step = Math.min(0.05, time - last); last = time;
    at = calm.matches ? Math.floor(wanted) : at + (wanted - at) * (1 - Math.exp(-step * 7));
    if (Math.abs(wanted - at) < 0.0005) at = wanted;
    const i = Math.min(VIEWS.length - 1, Math.floor(at)), next = Math.min(VIEWS.length - 1, i + 1), t = calm.matches ? 0 : ramp(at - i, 0.62, 1);
    const now = t > 0.5 ? next : i, view = VIEWS[now];
    if (now !== beat) {
      if (beat < 0 || VIEWS[beat].codes !== view.codes) board.light(view.codes, calm.matches ? -1e3 : time, view.wave);
      board.focus = view.focus ? [view.pin] : [];
      beats.forEach((b, k) => b.classList.toggle("on", k === now));
      if (view.pin !== undefined) pin.textContent = tree.nodes[view.pin].path;
      beat = now;
    }
    const tall = width < 832, blend = key => far(...VIEWS[i][key].map((v, k) => v + (VIEWS[next][key][k] - v) * t));
    const aim = blend("at"), from = blend("from"), back = tall ? Math.max(1, 1.05 / (width / height)) * (view.focus ? 0.8 : 1.12) : Math.max(1, 1.62 / (width / height));
    board.look(from.map((v, k) => aim[k] + (v - aim[k]) * back), aim);
    const open = clamp(1 - at / 0.9);
    board.shift = tall ? [0, 0.17] : [0.17 - 0.03 * ramp(open, 0, 1), 0.02 + 0.17 * ramp(open, 0, 1)];
    board.render(time);
    const show = view.pin !== undefined && Math.abs(at - now) < 0.75 && (t < 0.05 || t > 0.95);
    pin.classList.toggle("on", show);
    if (view.pin !== undefined) { const [x, y] = board.screen(view.pin); pin.style.translate = `calc(${Math.round(clamp(x, 90, width - 90))}px - 50%) calc(${Math.round(y)}px - 100% - 2.6rem)`; }
    if (at !== wanted || board.busy || settle-- > 0) waiting = requestAnimationFrame(frame);
  }

  new ResizeObserver(size).observe(board.canvas);
  new IntersectionObserver(([e]) => { visible = e.isIntersecting; if (visible) wake(); }).observe(story);
  addEventListener("scroll", read, { passive: true });
  if (matchMedia("(hover: hover)").matches && !calm.matches) {
    const stage = board.canvas.parentElement;
    stage.addEventListener("pointermove", e => { board.point(e.clientX / width, e.clientY / height); wake(); });
    stage.addEventListener("pointerleave", () => { board.pointer = null; wake(); });
  }
  board.canvas.addEventListener("webglcontextlost", () => document.body.classList.add("flat"));
  size(); read();
}

tell().catch(error => { console.warn("3D is off:", error.message); document.body.classList.add("flat"); });
