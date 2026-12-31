// The light map: every folder is a block, every file is a tile, lit by what one person can do with it.
import { DIR, REACH, RUN, UNSURE, power } from "./engine.js";

// nothing, read, change, delete or replace, not sure
export const COLOURS = ["#cfdae6", "#ffd02e", "#ff8a24", "#ee3560", "#8ea2bd"];
const PAD = 0.45, LABEL = 1.15, GAP = 0.55, TILE = 0.82;

/** Give every node a place. One tile is about one unit. Returns {x, y, w, h} arrays. */
export function layout(tree, aspect = 1.5) {
  const n = tree.nodes.length, x = new Float32Array(n), y = new Float32Array(n), w = new Float32Array(n), h = new Float32Array(n);
  const inside = new Array(n);
  for (let id = n - 1; id >= 0; id--) {   // children come after their parents, so go backwards
    const node = tree.nodes[id];
    if (node.kind !== DIR) { w[id] = h[id] = TILE; continue; }
    const files = node.children.filter(c => tree.nodes[c].kind !== DIR);
    const folders = node.children.filter(c => tree.nodes[c].kind === DIR).sort((a, b) => h[b] - h[a] || w[b] - w[a]);
    let best = null;
    const area = files.length + folders.reduce((sum, c) => sum + (w[c] + GAP) * (h[c] + GAP), 0);
    for (const stretch of [0.6, 0.72, 0.85, 0.95, 1, 1.05, 1.12, 1.2, 1.3, 1.45, 1.7]) {
      const tried = pack(files, folders, w, h, Math.max(2, Math.sqrt(area * aspect) * stretch));
      const cost = Math.max(tried.w / aspect, tried.h);
      if (!best || cost < best.cost) best = { ...tried, cost };
    }
    inside[id] = best.spots;
    w[id] = Math.max(best.w, 1.6) + 2 * PAD; h[id] = best.h + PAD + LABEL;
  }
  for (let id = 0; id < n; id++)
    for (const [child, cx, cy] of inside[id] ?? []) { x[child] = x[id] + PAD + cx; y[child] = y[id] + LABEL + cy; }
  return { x, y, w, h, width: w[0], height: h[0] };
}

/** Put the blocks down one by one, largest first, each where it ends highest up. */
function pack(files, folders, w, h, room) {
  const spots = [], blocks = folders.map(c => ({ w: w[c], h: h[c], put: (x, y) => spots.push([c, x, y]) }));
  if (files.length) {
    const columns = Math.min(files.length, Math.max(2, Math.min(Math.floor(room), Math.ceil(Math.sqrt(files.length * 1.6)))));
    blocks.push({ w: columns - (1 - TILE), h: Math.ceil(files.length / columns) - (1 - TILE),
      put: (x, y) => files.forEach((c, i) => spots.push([c, x + i % columns, y + Math.floor(i / columns)])) });
  }
  blocks.sort((a, b) => b.h * b.w - a.h * a.w);
  room = Math.max(room, ...blocks.slice(0, 1).map(b => b.w));
  let edge = [{ x: 0, y: 0 }], wide = 0, tall = 0;   // the lower edge of what is placed: from x on, free below y
  for (const b of blocks) {
    let best = null;
    for (let i = 0; i < edge.length; i++) {
      const x = edge[i].x;
      if (x > 0 && x + b.w > room + 0.01) break;
      let y = edge[i].y;
      for (let j = i + 1; j < edge.length && edge[j].x < x + b.w; j++) y = Math.max(y, edge[j].y);
      if (!best || y + b.h < best.y + b.h - 0.01) best = { x, y };
    }
    b.put(best.x, best.y);
    wide = Math.max(wide, best.x + b.w); tall = Math.max(tall, best.y + b.h);
    const end = best.x + b.w + GAP, under = edge.findLast(e => e.x <= end).y;
    edge = [...edge.filter(e => e.x < best.x), { x: best.x, y: best.y + b.h + GAP }, { x: end, y: under }, ...edge.filter(e => e.x > end)];
  }
  return { spots, w: wide, h: tall };
}

const rgb = hex => [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16));
const RGB = COLOURS.map(rgb), STEPS = 12;
// Every colour between two states, made once.
const BLEND = RGB.map(a => RGB.map(b => Array.from({ length: STEPS + 1 }, (_, s) =>
  `rgb(${a.map((v, i) => Math.round(v + (b[i] - v) * s / STEPS)).join(",")})`)));

export class LightMap {
  constructor(canvas, { pick, hover, still = false } = {}) {
    this.canvas = canvas; this.pen = canvas.getContext("2d");
    this.pick = pick; this.hover = hover; this.still = still;
    this.view = { k: 1, x: 0, y: 0 }; this.goal = null;
    this.selected = -1; this.over = -1; this.focus = null; this.trail = [];
    this.margin = { x: 0, top: 0, bottom: 0 };   // room for the boxes that lie on the map
    this.calm = matchMedia("(prefers-reduced-motion: reduce)");
    new ResizeObserver(() => this.resize()).observe(canvas);
    if (!still) this.listen();
  }

  setTree(tree, place) {
    this.resize();
    this.tree = tree; this.place = place ?? layout(tree, Math.max(0.7, this.canvas.clientWidth / Math.max(1, this.canvas.clientHeight - this.margin.top - this.margin.bottom)));
    const n = tree.nodes.length;
    this.from = new Uint8Array(n); this.to = new Uint8Array(n); this.codes = new Uint8Array(n);
    this.delay = Float32Array.from(tree.nodes, (_, i) => Math.hypot(this.place.x[i], this.place.y[i]) * 9);
    this.longest = this.delay.reduce((a, b) => Math.max(a, b), 1);
    this.selected = this.over = -1; this.focus = null; this.trail = []; this.started = -1e9;
    this.fit(0, true);
  }

  /** Show new answers. The light spreads from the top of the tree. */
  light(codes, wave = true) {
    this.from.set(this.to); this.codes = codes;
    for (let i = 0; i < codes.length; i++) this.to[i] = power(codes[i]);
    this.started = wave && !this.calm.matches && !this.still ? performance.now() : -1e9;
    this.draw();
  }

  resize() {
    const ratio = Math.min(2, devicePixelRatio || 1), { clientWidth: w, clientHeight: h } = this.canvas;
    if (!w || !h) return;
    if (!this.still) this.margin = w < 600 ? { x: 12, top: 112, bottom: 128 } : { x: 16, top: 98, bottom: 68 };
    this.canvas.width = w * ratio; this.canvas.height = h * ratio; this.ratio = ratio;
    if (this.tree) this.fit(this.fitted ?? 0, true);
  }

  /** Move the view so that one node fills it. */
  fit(id, now = false) {
    this.fitted = id;
    const p = this.place, { clientWidth: w, clientHeight: h } = this.canvas;
    const room = this.tree.nodes[id].kind === DIR ? 1 : 14, m = this.margin;
    const bw = Math.max(p.w[id], room), bh = Math.max(p.h[id], room);
    const k = Math.min((w - m.x * 2) / bw, (h - m.top - m.bottom) / bh, 58);
    const goal = { k, x: w / 2 - (p.x[id] + p.w[id] / 2) * k, y: (h + m.top - m.bottom) / 2 - (p.y[id] + p.h[id] / 2) * k };
    if (now || this.calm.matches) { this.view = goal; this.goal = null; } else this.goal = goal;
    this.draw();
  }

  zoom(by, cx = this.canvas.clientWidth / 2, cy = this.canvas.clientHeight / 2) {
    const v = this.view, k = Math.min(90, Math.max(2, v.k * by));
    this.goal = null; this.fitted = undefined;
    this.view = { k, x: cx - (cx - v.x) * k / v.k, y: cy - (cy - v.y) * k / v.k };
    this.draw();
  }

  at(px, py) {
    if (!this.tree) return -1;
    const p = this.place, x = (px - this.view.x) / this.view.k, y = (py - this.view.y) / this.view.k;
    const holds = id => x >= p.x[id] && y >= p.y[id] && x <= p.x[id] + p.w[id] && y <= p.y[id] + p.h[id];
    if (!holds(0)) return -1;
    let id = 0;
    for (let next = 0; next !== undefined;) { id = next; next = this.tree.nodes[id].children.find(holds); }
    return id;
  }

  listen() {
    const c = this.canvas, fingers = new Map();
    let moved = 0, spread = 0;
    const spot = e => { const r = c.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
    c.addEventListener("wheel", e => { e.preventDefault(); this.zoom(Math.exp(-e.deltaY * (e.ctrlKey ? 0.01 : 0.0015)), ...spot(e)); }, { passive: false });
    c.addEventListener("pointerdown", e => { c.setPointerCapture(e.pointerId); fingers.set(e.pointerId, spot(e)); if (fingers.size === 1) moved = 0; spread = 0; });
    c.addEventListener("pointermove", e => {
      const now = spot(e), before = fingers.get(e.pointerId);
      if (before) {
        const dx = now[0] - before[0], dy = now[1] - before[1];
        moved += Math.abs(dx) + Math.abs(dy); fingers.set(e.pointerId, now);
        if (fingers.size === 2) {
          const [a, b] = [...fingers.values()], wide = Math.hypot(a[0] - b[0], a[1] - b[1]);
          if (spread) this.zoom(wide / spread, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2);
          spread = wide;
        } else if (moved > 5) { this.goal = null; this.fitted = undefined; this.view.x += dx; this.view.y += dy; this.draw(); }
        return;
      }
      const id = this.at(...now);
      if (id !== this.over) { this.over = id; this.draw(); }
      this.hover?.(id, ...now);
    });
    const up = e => {
      if (fingers.delete(e.pointerId) && moved <= 5 && e.type === "pointerup") { const id = this.at(...spot(e)); if (id >= 0) this.pick?.(id); }
    };
    c.addEventListener("pointerup", up); c.addEventListener("pointercancel", up);
    c.addEventListener("pointerleave", () => { this.over = -1; this.hover?.(-1); this.draw(); });
    c.addEventListener("dblclick", e => { const id = this.at(...spot(e)); if (id >= 0) this.fit(this.tree.nodes[id].kind === DIR ? id : this.tree.nodes[id].parent); });
    c.addEventListener("keydown", e => {
      const move = { ArrowLeft: [60, 0], ArrowRight: [-60, 0], ArrowUp: [0, 60], ArrowDown: [0, -60] }[e.key];
      if (move) { this.goal = null; this.view.x += move[0]; this.view.y += move[1]; this.draw(); }
      else if (e.key === "+" || e.key === "=") this.zoom(1.3);
      else if (e.key === "-") this.zoom(1 / 1.3);
      else if (e.key === "0") this.fit(0);
      else return;
      e.preventDefault();
    });
  }

  draw() { if (!this.waiting) this.waiting = requestAnimationFrame(t => { this.waiting = 0; this.paint(t); }); }

  paint(now) {
    if (!this.tree || !this.ratio) return;
    if (this.goal) {
      const v = this.view, g = this.goal, s = 0.16;
      for (const key of ["k", "x", "y"]) v[key] += (g[key] - v[key]) * s;
      if (Math.abs(g.k - v.k) < 0.01 && Math.abs(g.x - v.x) + Math.abs(g.y - v.y) < 0.6) { this.view = { ...g }; this.goal = null; }
    }
    const { pen, place: p, view: v, tree } = this, { clientWidth: w, clientHeight: h } = this.canvas;
    pen.setTransform(this.ratio, 0, 0, this.ratio, 0, 0); pen.clearRect(0, 0, w, h);
    const k = v.k, soft = k > 7, time = now - this.started, busy = time < this.longest + 420;
    const seen = id => { const x = p.x[id] * k + v.x, y = p.y[id] * k + v.y; return x < w && y < h && x + p.w[id] * k > 0 && y + p.h[id] * k > 0; };
    const stack = [0];
    while (stack.length) {
      const id = stack.pop(), node = tree.nodes[id];
      if (!seen(id)) continue;
      this.folder(id, node, p.x[id] * k + v.x, p.y[id] * k + v.y, p.w[id] * k, p.h[id] * k, k);
      for (const c of node.children) {
        if (tree.nodes[c].kind === DIR) { stack.push(c); continue; }
        const x = p.x[c] * k + v.x, y = p.y[c] * k + v.y, s = TILE * k;
        if (x > w || y > h || x + s < 0 || y + s < 0) continue;
        const step = busy ? Math.max(0, Math.min(STEPS, Math.round((time - this.delay[c]) / 420 * STEPS))) : STEPS;
        pen.globalAlpha = this.focus && !this.focus.has(c) ? 0.22 : 1;
        pen.fillStyle = BLEND[this.from[c]][this.to[c]][step];
        if (soft) { pen.beginPath(); pen.roundRect(x, y, s, s, s * 0.2); pen.fill(); } else pen.fillRect(x, y, s, s);
        if (k > 15) this.mark(this.to[c], x, y, s);
        if (k > 76) this.name(tree.nodes[c].name, x, y, s);
      }
      pen.globalAlpha = 1;
    }
    if (this.trail.length) this.drawTrail(now);
    for (const [id, width] of [[this.over, 1.5], [this.selected, 3]]) if (id > 0) {
      pen.strokeStyle = "#13233a"; pen.lineWidth = width;
      pen.beginPath(); pen.roundRect(p.x[id] * k + v.x - 2, p.y[id] * k + v.y - 2, p.w[id] * k + 4, p.h[id] * k + 4, Math.min(8, k * 0.25)); pen.stroke();
    }
    if (this.goal || busy || this.trail.length && !this.calm.matches && !this.still) this.draw();
  }

  folder(id, node, x, y, w, h, k) {
    const { pen } = this, code = this.codes[id], shut = code & REACH && !(code & RUN) && !(code & UNSURE), dark = !(code & REACH);
    pen.beginPath(); pen.roundRect(x, y, w, h, Math.min(9, k * 0.45));
    pen.fillStyle = shut || dark ? "#dbe4ed" : node.depth % 2 ? "#f3f7fb" : "#ffffff"; pen.fill();
    pen.strokeStyle = shut ? "#13233a" : "#c4d1de"; pen.lineWidth = shut ? Math.max(1.5, Math.min(3, k * 0.13)) : 1; pen.stroke();
    const size = Math.min(15, k * 0.78);
    if (size < 7.5) return;
    let room = w - PAD * k * 2, left = x + PAD * k;
    if (shut) {   // a padlock, so that a closed folder is not shown by colour alone
      const s = size * 0.62, top = y + LABEL * k / 2 - s * 0.15;
      pen.fillStyle = pen.strokeStyle = "#13233a"; pen.lineWidth = s * 0.2;
      pen.fillRect(left, top, s, s * 0.72); pen.beginPath(); pen.arc(left + s / 2, top, s * 0.3, Math.PI, 0); pen.stroke();
      left += s * 1.5; room -= s * 1.5;
    }
    pen.font = `600 ${size}px "Funnel Sans", sans-serif`; pen.fillStyle = dark ? "#5b6d84" : "#13233a"; pen.textBaseline = "middle"; pen.textAlign = "left";
    pen.fillText(shorten(pen, node.name, room), left, y + LABEL * k / 2 + 0.5);
  }

  mark(kind, x, y, s) {
    const { pen } = this, c = s / 2;
    if (kind < 2) return;
    pen.fillStyle = pen.strokeStyle = kind === 3 ? "#ffffff" : "#13233a"; pen.lineWidth = Math.max(1.4, s * 0.08); pen.beginPath();
    if (kind === 2) { pen.arc(x + c, y + c, s * 0.12, 0, 7); pen.fill(); }
    else if (kind === 3) { const r = s * 0.15; pen.moveTo(x + c - r, y + c - r); pen.lineTo(x + c + r, y + c + r); pen.moveTo(x + c + r, y + c - r); pen.lineTo(x + c - r, y + c + r); pen.stroke(); }
    else { pen.moveTo(x + s * 0.3, y + c); pen.lineTo(x + s * 0.7, y + c); pen.stroke(); }
  }

  name(text, x, y, s) {
    const { pen } = this;
    pen.font = `500 11px "Funnel Sans", sans-serif`; pen.fillStyle = "#13233a"; pen.textAlign = "left"; pen.textBaseline = "alphabetic";
    pen.fillText(shorten(pen, text, s - 8), x + 4, y + s - 6);
  }

  middle(id) { const p = this.place, v = this.view; return [(p.x[id] + p.w[id] / 2) * v.k + v.x, (p.y[id] + p.h[id] / 2) * v.k + v.y]; }

  /** A numbered route between the files that hand over an account. */
  drawTrail(now) {
    const { pen } = this, dots = this.trail.map(id => this.middle(id));
    pen.strokeStyle = "#13233a"; pen.lineWidth = 3; pen.lineCap = "round";
    pen.setLineDash([2, 9]); pen.lineDashOffset = this.calm.matches ? 0 : -now / 40;
    for (let i = 1; i < dots.length; i++) {
      const [a, b] = [dots[i - 1], dots[i]], lift = Math.min(120, Math.hypot(a[0] - b[0], a[1] - b[1]) * 0.35);
      pen.beginPath(); pen.moveTo(...a); pen.quadraticCurveTo((a[0] + b[0]) / 2, Math.min(a[1], b[1]) - lift, ...b); pen.stroke();
    }
    pen.setLineDash([]);
    dots.forEach(([x, y], i) => {
      pen.fillStyle = "#13233a"; pen.beginPath(); pen.arc(x, y, 14, 0, 7); pen.fill();
      pen.fillStyle = "#ffffff"; pen.font = `700 14px "Funnel Sans", sans-serif`; pen.textAlign = "center"; pen.textBaseline = "middle"; pen.fillText(i + 1, x, y + 1);
    });
  }
}

function shorten(pen, text, room) {
  if (room < 8) return "";
  if (pen.measureText(text).width <= room) return text;
  let low = 0, high = text.length;
  while (low < high) { const mid = low + high + 1 >> 1; if (pen.measureText(text.slice(0, mid) + "…").width <= room) low = mid; else high = mid - 1; }
  return low > 1 ? text.slice(0, low) + "…" : "";
}
