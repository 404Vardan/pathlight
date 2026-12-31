// The demo page: the house you can try, the mode reader and the broken-rule chart.
// Permission answers come from data.js, which Pathlight itself wrote.
import data from "./data.js";
import { $, calm, clamp, lightUp, list, make, number, ramp, with3D } from "./util.js";

// --- the house you can try ---

const NAMES = { person: { stranger: "A stranger", member: "Someone in the group", owner: "Riya, the owner" } };
const choice = { person: "stranger", first: "755", second: "700", file: "666" };
const CASES = [
  ["An open file behind a private door", { person: "stranger", first: "755", second: "700", file: "666" }],
  ["A locked file that can still be taken", { person: "stranger", first: "755", second: "777", file: "600" }],
  ["The sticky bit saves it", { person: "stranger", first: "755", second: "1777", file: "600" }],
  ["604: the group gets less than strangers", { person: "member", first: "755", second: "755", file: "604" }],
];

function situation() { return data.situations[`${choice.person} ${choice.first} ${choice.second} ${choice.file}`]; }

function showAnswer() {
  const now = situation(), who = { stranger: "A stranger", member: "A group member", owner: "Riya" }[choice.person];
  const verbs = ["read", "change", "delete"].filter((_, i) => now.can[i]);
  $("verdict").textContent = now.stop !== null ? `${who} is stopped at “${["shared", "team"][now.stop]}”`
    : verbs.length ? `${who} can ${list(verbs)} the file` : `${who} gets there, but can do nothing`;
  $("can").replaceChildren(...["Read", "Change", "Delete"].map((name, i) => {
    const row = make("div", undefined, now.can[i] ? "yes" : "no");
    row.append(make("dt", name), make("dd", now.can[i] ? "yes" : "no"));
    return row;
  }));
  $("why").replaceChildren(...now.why.map(text => make("p", text)));
  const alone = ["read", "change"].filter((_, i) => now.alone[i]);
  const falseAlarm = now.alone.some((yes, i) => yes && !now.can[i]), missed = now.can[2] && !now.alone[1];
  $("alone").textContent = falseAlarm ? `Looking at the file alone, you would think they can ${list(alone)} it. A false alarm.`
    : missed ? "Looking at the file alone, you would never see that it can be deleted." : "";
  document.querySelectorAll("#cases button").forEach((button, i) =>
    button.setAttribute("aria-pressed", Object.entries(CASES[i][1]).every(([k, v]) => choice[k] === v)));
}

function buildControls(changed) {
  const options = { person: Object.keys(NAMES.person), ...data.options };
  for (const field of document.querySelectorAll("#controls fieldset")) {
    const name = field.dataset.name;
    for (const value of options[name]) {
      const label = make("label"), input = make("input");
      Object.assign(input, { type: "radio", name, value, checked: choice[name] === value });
      label.append(input, make("span", NAMES[name]?.[value] ?? value));
      field.append(label);
    }
  }
  $("controls").addEventListener("change", e => { choice[e.target.name] = e.target.value; changed(); });
  $("controls").addEventListener("submit", e => e.preventDefault());
  $("cases").append(...CASES.map(([text, picked]) => {
    const button = make("button", text); button.type = "button";
    button.addEventListener("click", () => {
      Object.assign(choice, picked);
      for (const [name, value] of Object.entries(picked)) document.querySelector(`#controls input[name=${name}][value="${value}"]`).checked = true;
      changed();
    });
    return button;
  }));
}

const STOPS = [1.35, 5.75];   // where someone stands in front of a shut door
const SPEED = 2.6;

function startHouse(World) {
  const world = new World($("house"));
  let began = performance.now(), visible = false, busy = false;
  const now = () => (calm.matches ? 99 : (performance.now() - began) / 1000);

  function draw() {
    const { stop, can } = situation(), t = now();
    const wide = $("house").clientWidth > 560, far = wide ? 0.95 : 1.5;
    const middle = [4.4, 0.75, 0];
    world.look([-6.4, 4.6, 14.2].map((v, i) => middle[i] + (v - middle[i]) * far), middle);
    world.person(choice.person);
    world.label([["shared", choice.first], ["team", choice.second]], ["notes", choice.file], [stop !== 0, stop === null]);
    // A door behind a shut one is never tried, so we do not claim that it is open.
    const start = -1.4, end = stop === null ? 8.95 : STOPS[stop];
    const walked = clamp(start + t * SPEED, start, end), after = t - (end - start) / SPEED;
    const passed = at => ramp(walked, at - 1.1, at - 0.3);
    const taken = can[2] ? ramp(after, 0.5, 1) : 0;
    world.state({
      x: walked, walk: walked < end ? 1 : 0,
      doors: [stop === 0 ? 0 : passed(2.2), stop === null ? passed(6.6) : 0],
      lamps: [1, stop === 0 ? 0.04 : ramp(walked, 1.6, 2.8), stop === null ? ramp(walked, 6, 7.2) : 0.04],
      nod: stop !== null || !can.some(Boolean) ? clamp(after / 1.1) : 0,
      reach: stop === null && can.some(Boolean) ? ramp(after, 0, 0.45) : 0, taken,
    });
    world.render();
    return after < 1.6 && !calm.matches;
  }
  function loop() {
    busy = visible && draw();
    if (busy) requestAnimationFrame(loop);
  }
  const wake = () => { if (!busy && visible) { busy = true; requestAnimationFrame(loop); } };
  const again = () => { began = performance.now(); wake(); };
  new IntersectionObserver(([entry]) => {
    const first = entry.isIntersecting && !visible;
    visible = entry.isIntersecting;
    if (first) again();
  }, { threshold: 0.25 }).observe($("house"));
  addEventListener("resize", wake);
  $("again").addEventListener("click", again);
  return again;
}

// --- the broken rules ---

const BREAKS = {
  "nothing broken": "Nothing broken", "path": "Ignore the folders on the way", "first class": "Mix the owner, group and others digits",
  "group before owner": "Check the group before the owner", "sticky": "Ignore the sticky bit",
  "sticky folder owner": "Forget the folder's owner",
};

function showBreaks() {
  const m = data.measured;
  const most = Math.max(...Object.values(m.broken));
  $("bars").append(...Object.entries(m.broken).sort((a, b) => a[1] - b[1]).map(([name, wrong]) => {
    const row = make("div"), text = make("p"), track = make("i"), bar = make("i", undefined, wrong ? "" : "none");
    bar.style.width = `${100 * wrong / most}%`;
    text.append(make("span", BREAKS[name] ?? name), make("b", `${number(wrong)} wrong`));
    track.append(bar); row.append(text, track);
    return row;
  }));
  lightUp($("bars"));
}

// --- small tools ---

function modeReader() {
  const bits = [6, 4, 0], names = ["Owner", "Group", "Others"], words = [[4, "read"], [2, "write"], [1, "run"]];
  const update = () => {
    $("digits").textContent = bits.join("");
    const say = bits.map((digit, i) => {
      const can = words.filter(([bit]) => digit & bit).map(([, word]) => word);
      return `${["the owner", "the group", "everyone else"][i]} can ${can.length ? list(can) : "do nothing"}`;
    });
    $("mode-note").textContent = `${say.join("; ")}.`.replace(/^t/, "T");
  };
  names.forEach((name, i) => {
    const row = make("div"); row.append(make("span", name));
    for (const [bit, word] of words) {
      const button = make("button", `${word} ${bit}`); button.type = "button";
      button.setAttribute("aria-label", `${name}: ${word}`);
      button.setAttribute("aria-pressed", Boolean(bits[i] & bit));
      button.addEventListener("click", () => { bits[i] ^= bit; button.setAttribute("aria-pressed", Boolean(bits[i] & bit)); update(); });
      row.append(button);
    }
    $("switches").append(row);
  });
  update();
}

function commands() {
  for (const [text, command] of [
    ["Make a demo folder with known problems", "python3 -m lab.demo_tree"],
    ["Check it as a stranger and save a page", "python3 -m pathlight tmp-lab-demo/tree --assume-reachable --html demo.html"],
    ["Check your own folder", "python3 -m pathlight ~/Documents"]]) {
    const box = make("div"), button = make("button", "Copy"); button.type = "button";
    button.addEventListener("click", async () => {
      try { await navigator.clipboard.writeText(command); button.textContent = "Copied"; }
      catch { button.textContent = "Select the text and copy it"; }
      setTimeout(() => { button.textContent = "Copy"; }, 1600);
    });
    box.append(make("span", text), make("pre", command), button);
    $("commands").append(box);
  }
}

let walk = () => {};
buildControls(() => { showAnswer(); walk(); });
showAnswer();
showBreaks();
modeReader();
commands();
walk = await with3D(startHouse) ?? walk;
