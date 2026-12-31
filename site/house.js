// The landing page: the scroll story and two measured numbers.
import data from "./data.js";
import { $, calm, clamp, lightUp, make, mix, number, ramp, with3D } from "./util.js";

// --- the story: the picture depends only on p, how far the page is scrolled ---

const VIEWS = [   // camera position and what it looks at, one for each beat
  [[-6.6, 6.0, 17.2], [4.5, 1.2, 0]],
  [[4.4, 2.5, 8.2], [8.6, 1.35, 0.1]],
  [[-3.4, 4.2, 14.6], [4.9, 1.2, 0]],
  [[-5.4, 5.6, 16.4], [4.7, 1.2, 0]],
  [[-1.6, 4.8, 13.4], [5.9, 1.2, 0]],
];

const NARROW = [6.6, 8.6, 5.6, 7, 7.4];   // on a phone only part of the house fits, so look at the part that matters

function drawStory(world, p, tall) {
  const at = clamp(p) * VIEWS.length;            // 0 to 5
  const beat = Math.min(VIEWS.length - 1, Math.floor(at));
  const t = at - beat;
  const second = at >= 3;
  world.label(second ? [["home", "755"], ["team", "777"]] : [["home", "755"], ["riya", "700"]],
    second ? ["report", "600"] : ["notes", "666"], [true, second]);

  // The camera rests on each beat and moves on during its last third.
  const next = VIEWS[Math.min(beat + 1, VIEWS.length - 1)], move = ramp(t, 0.66, 1), back = tall ? 1.55 : Math.max(1, 1.5 / (innerWidth / innerHeight));
  const middle = i => (tall ? NARROW[i] : VIEWS[i][1][0]);
  const point = i => VIEWS[beat][i].map((v, k) => mix(v, next[i][k], move));
  const aim = point(1), away = point(0).map((v, k) => (v - aim[k]) * back);
  let x = mix(middle(beat), middle(Math.min(beat + 1, VIEWS.length - 1)), move);
  if (tall && beat === 2) x = mix(1, 5.6, ramp(t, 0.02, 0.62)) + (x - NARROW[2]);   // walk along with them
  const look = [x, aim[1], aim[2]], from = look.map((v, k) => v + away[k]);
  world.shift = tall ? [0, 0.12] : [0, 0.17];
  world.look(from, look);

  const state = { lamps: [1, 0.1, 0.16], doors: [0, 0], x: -1.3 };
  if (beat === 1) state.lamps = [mix(1, 0.2, ramp(t, 0, 0.3)), 0.1, ramp(t, 0, 0.35)];
  if (beat === 2) {
    const go = ramp(t, 0.02, 0.62);
    state.x = mix(-1.3, 5.75, go); state.walk = go > 0 && go < 1 ? 1 : 0;
    state.lamps = [1, ramp(t, 0.16, 0.34), mix(1, 0.03, ramp(t, 0, 0.12))];
    state.doors = [ramp(t, 0.1, 0.26), 0]; state.nod = ramp(t, 0.64, 0.8);
  }
  if (beat === 3) { state.lamps = [1, 0.25, 0.25]; state.doors = [0, ramp(t, 0.3, 0.8)]; }
  if (beat === 4) {
    const go = ramp(t, 0, 0.42), home = ramp(t, 0.56, 1);
    state.x = home > 0 ? mix(8.95, 3.6, home) : mix(-1.3, 8.95, go);
    state.back = home > 0; state.walk = (go > 0 && go < 1) || (home > 0 && home < 1) ? 1 : 0;
    state.reach = ramp(t, 0.42, 0.5); state.taken = ramp(t, 0.46, 0.56);
    state.lamps = [1, ramp(t, 0.06, 0.2), ramp(t, 0.2, 0.36)]; state.doors = [ramp(t, 0.03, 0.12), 1];
  }
  world.person("stranger");
  world.state(state);
  return beat;
}

function startStory(World) {
  const section = $("story"), beats = [...document.querySelectorAll(".beat")];
  const world = new World($("film"));
  let shown = -1, drawn = "", visible = true;
  const wanted = () => clamp(-section.getBoundingClientRect().top / (section.offsetHeight - innerHeight));
  shown = wanted();
  new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; if (visible) requestAnimationFrame(frame); }).observe(section);
  let last = performance.now();
  function frame(now) {
    if (!visible) return;
    const aim = wanted(), seconds = Math.min(0.05, (now - last) / 1000); last = now;
    shown = calm.matches || Math.abs(aim - shown) < 0.0002 ? aim : mix(shown, aim, 1 - Math.exp(-9 * seconds));
    const key = `${shown} ${innerWidth} ${innerHeight}`;
    if (key !== drawn) {   // nothing moved, nothing to draw
      drawn = key;
      const beat = drawStory(world, shown, innerWidth < 704 || innerWidth < innerHeight);
      beats.forEach((b, i) => b.classList.toggle("on", i === beat));
      world.render();
      $("hint").style.opacity = shown > 0.02 ? 0 : 1;
    }
    requestAnimationFrame(frame);
  }
}

// --- the numbers, straight from the saved results ---

function showNumbers() {
  const m = data.measured, real = Math.round(100 * m.really_yes / m.alone_yes);
  $("alarms-text").textContent = `Judged by the file alone, a stranger got ${number(m.alone_yes)} yeses in our random test folders. `
    + `About ${real} in 100 were true.`;
  $("hundred").setAttribute("aria-label", `100 doors. ${real} are lit: the yeses that were true.`);
  $("hundred").append(...Array.from({ length: 100 }, (_, i) => {
    const door = make("i", undefined, (i * 37 + 11) % 100 < real ? "real" : "");
    door.style.setProperty("--n", i);
    return door;
  }));
  $("score").textContent = `${number(m.answers)} answers checked against the Linux kernel. ${m.wrong === 0 ? "None" : number(m.wrong)} were wrong.`;
  lightUp($("hundred"));
}

showNumbers();
document.querySelector(".beat").classList.add("on");
const bar = document.querySelector(".bar");
const colour = () => bar.classList.toggle("on", $("story").getBoundingClientRect().bottom < 60);
addEventListener("scroll", colour, { passive: true });
colour();
await with3D(startStory);
