// The light map as a real object: a board of keys that rise and light up as far as someone can reach.
import * as THREE from "./vendor/three.js";
import { DIR, power } from "./engine.js";
import { COLOURS, layout } from "./map.js";

const HEIGHT = [0.22, 0.6, 1.0, 1.5, 0.4], WAVE = 60, RISE = 0.7;   // units, units per second, seconds
const SHADES = ["#dce6f0", ...COLOURS.slice(1)].map(c => new THREE.Color(c));

export class Board {
  constructor(canvas, tree) {
    this.canvas = canvas; this.tree = tree;
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: "high-performance" });
    this.renderer.shadowMap.enabled = true; this.renderer.shadowMap.type = THREE.PCFShadowMap;
    this.renderer.toneMapping = THREE.NoToneMapping;
    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(20, 1, 5, 1500);
    this.lights();
    this.build();
    this.shift = [0, 0]; this.pointer = null; this.focus = [];
    this.position = new THREE.Vector3(); this.target = new THREE.Vector3();
  }

  lights() {
    this.scene.add(new THREE.HemisphereLight("#ffffff", "#9dbbd9", 1.75));
    const sun = new THREE.DirectionalLight("#fff2d8", 2.2), s = sun.shadow;
    sun.position.set(-26, 42, 14); sun.castShadow = true;
    s.mapSize.set(2048, 2048); s.camera.left = -46; s.camera.right = 46; s.camera.top = 40; s.camera.bottom = -40; s.camera.far = 140;
    s.bias = -0.0006; s.normalBias = 0.05; s.radius = 3;
    this.scene.add(sun, sun.target);
  }

  build() {
    const { tree } = this, p = this.place = layout(tree, 1.75), cx = p.width / 2, cy = p.height / 2;
    this.files = tree.nodes.filter(n => n.kind !== DIR);
    const folders = tree.nodes.filter(n => n.kind === DIR);
    this.spot = id => [p.x[id] + p.w[id] / 2 - cx, p.y[id] + p.h[id] / 2 - cy];
    const box = new THREE.RoundedBoxGeometry(1, 1, 1, 1, 0.11);
    const plate = new THREE.BoxGeometry(1, 1, 1);
    const paint = new THREE.MeshStandardMaterial({ roughness: 0.9 });
    this.plates = new THREE.InstancedMesh(plate, paint, folders.length);
    this.keys = new THREE.InstancedMesh(box, new THREE.MeshStandardMaterial({ roughness: 0.42 }), this.files.length);
    this.matrix = new THREE.Matrix4();
    folders.forEach((n, i) => {
      const [x, z] = this.spot(n.id), top = 0.34 * (n.depth + 1), thick = n.depth ? 0.34 : 0.9;
      this.matrix.makeScale(p.w[n.id], thick, p.h[n.id]).setPosition(x, top - thick / 2, z);
      this.plates.setMatrixAt(i, this.matrix);
      this.plates.setColorAt(i, new THREE.Color(["#13233a", "#7fb2e2", "#e4eff9", "#bcd6ee"][n.depth && 1 + (n.depth - 1) % 3]));
    });
    const count = this.files.length;
    this.x = new Float32Array(count); this.z = new Float32Array(count); this.base = new Float32Array(count);
    this.height = new Float32Array(count).fill(HEIGHT[0]); this.first = new Float32Array(count).fill(HEIGHT[0]);
    this.old = new Uint8Array(count); this.now = new Uint8Array(count); this.delay = new Float32Array(count);
    this.index = new Map();
    this.files.forEach((n, i) => {
      [this.x[i], this.z[i]] = this.spot(n.id); this.base[i] = 0.34 * n.depth; this.index.set(n.id, i);
      this.keys.setColorAt(i, SHADES[0]);
    });
    this.keys.castShadow = this.keys.receiveShadow = this.plates.castShadow = this.plates.receiveShadow = true;
    this.keys.frustumCulled = this.plates.frustumCulled = false;
    this.group = new THREE.Group(); this.group.add(this.plates, this.keys);
    this.scene.add(this.group);
    this.started = -1e3; this.busy = true;
  }

  /** Light the board for one set of answers. The wave starts at one node, or at the top corner. */
  light(codes, time, from) {
    const [sx, sz] = from === undefined ? [-this.place.width / 2, -this.place.height / 2] : this.spot(from);
    this.first.set(this.height); this.old.set(this.now);
    this.files.forEach((n, i) => {
      this.now[i] = power(codes[n.id]);
      this.delay[i] = Math.hypot(this.x[i] - sx, this.z[i] - sz) / WAVE;
    });
    this.started = time; this.busy = true;
  }

  size(width, height) {
    const ratio = Math.min(devicePixelRatio || 1, width < 700 ? 1.6 : 1.75);
    this.renderer.setPixelRatio(ratio); this.renderer.setSize(width, height, false);
    this.width = width; this.height2 = height; this.camera.aspect = width / height;
  }

  look(from, at) { this.position.set(...from); this.target.set(...at); }

  /** Where on the flat board a screen position points. */
  point(px, py) {
    const ray = new THREE.Raycaster();
    ray.setFromCamera(new THREE.Vector2(px * 2 - 1, 1 - py * 2), this.camera);
    const { origin: o, direction: d } = ray.ray, t = (0.8 - o.y) / d.y;
    this.pointer = t > 0 ? [o.x + d.x * t, o.z + d.z * t] : null;
  }

  /** Where a node is on the screen, in CSS pixels. */
  screen(id) {
    const [x, z] = this.spot(id), i = this.index.get(id);
    const v = new THREE.Vector3(x, i === undefined ? 1 : this.base[i] + this.height[i], z).project(this.camera);
    return [(v.x + 1) / 2 * this.width, (1 - v.y) / 2 * this.height2];
  }

  render(time) {
    this.camera.position.copy(this.position); this.camera.lookAt(this.target);
    const [sx, sy] = this.shift;
    this.camera.setViewOffset(this.width, this.height2, -sx * this.width, -sy * this.height2, this.width, this.height2);
    this.camera.updateMatrixWorld();
    const colour = new THREE.Color(), age = time - this.started, m = this.matrix;
    // The keys only need work while light spreads, the pointer is near or the focus has changed.
    const state = `${this.pointer} ${this.focus}`;
    if (this.busy || state !== this.state) {
      this.state = state;
      this.busy = false;
      for (let i = 0; i < this.files.length; i++) {
        const t = Math.min(1, Math.max(0, (age - this.delay[i]) / RISE));
        if (t < 1) this.busy = true;
        const push = 1 - (1 - t) ** 3, over = Math.sin(t * Math.PI) * 0.35 * (this.now[i] !== this.old[i]);
        let h = this.first[i] + (HEIGHT[this.now[i]] - this.first[i]) * push;
        this.height[i] = h; h += over;
        if (this.pointer) {
          const d = (this.x[i] - this.pointer[0]) ** 2 + (this.z[i] - this.pointer[1]) ** 2;
          if (d < 30) h += Math.exp(-d / 5) * 0.9;
        }
        if (this.focus.includes(this.files[i].id)) h += 1.6 * push;
        m.makeScale(0.82, h, 0.82).setPosition(this.x[i], this.base[i] + h / 2, this.z[i]);
        this.keys.setMatrixAt(i, m);
        this.keys.setColorAt(i, colour.copy(SHADES[this.old[i]]).lerp(SHADES[this.now[i]], push));
      }
      this.keys.instanceMatrix.needsUpdate = true; this.keys.instanceColor.needsUpdate = true;
    }
    this.renderer.render(this.scene, this.camera);
  }
}
