// The 3D house. Each room is a folder, each door is that folder's permission.
// Nothing here decides who may pass: the caller says which doors open.
import * as THREE from "./vendor/three.js";

const ROOM = 4.4, HIGH = 2.9, DEEP = 3.6, DOOR = 1.25, DOOR_HIGH = 2.15;
export const DOORS_AT = [ROOM / 2, ROOM * 1.5];
export const FILE_AT = ROOM * 2 + 0.75;
const COATS = { stranger: "#e0a02c", member: "#2f8a6b", owner: "#3f6fa8" };

const seeded = seed => () => (seed = (seed * 16807) % 2147483647) / 2147483647;

function canvas(width, height, draw) {
  const c = document.createElement("canvas");
  c.width = width; c.height = height;
  draw(c.getContext("2d"), width, height);
  const texture = new THREE.CanvasTexture(c);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.anisotropy = 8;
  return texture;
}

// Wooden boards: each has its own tone, grain and gap, so the floor is not one flat colour.
function boards(tones, gap) {
  const random = seeded(11);
  const texture = canvas(1024, 1024, (g, w, h) => {
    const rows = 8;
    for (let r = 0; r < rows; r++) {
      let x = -random() * 400;
      while (x < w) {
        const long = 340 + random() * 300;
        g.fillStyle = tones[Math.floor(random() * tones.length)];
        g.fillRect(x, r * h / rows, long, h / rows);
        for (let i = 0; i < 26; i++) {
          g.fillStyle = `rgba(20,10,0,${random() * 0.09})`;
          g.fillRect(x, r * h / rows + random() * h / rows, long, 1 + random() * 2);
        }
        g.fillStyle = gap;
        g.fillRect(x, r * h / rows, 3, h / rows);
        x += long;
      }
      g.fillStyle = gap;
      g.fillRect(0, r * h / rows, w, 3);
    }
  });
  texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
  return texture;
}

function plaster() {
  const random = seeded(5);
  const texture = canvas(512, 512, (g, w, h) => {
    g.fillStyle = "#808080"; g.fillRect(0, 0, w, h);
    for (let i = 0; i < 5200; i++) {
      const light = random() > 0.5 ? 255 : 0;
      g.fillStyle = `rgba(${light},${light},${light},${random() * 0.07})`;
      g.beginPath(); g.ellipse(random() * w, random() * h, 2 + random() * 16, 1 + random() * 5, random() * 3, 0, 7); g.fill();
    }
  });
  texture.colorSpace = THREE.NoColorSpace;
  texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
  return texture;
}

function signTexture(name, mode, shut) {
  return canvas(768, 256, (g, w, h) => {
    g.fillStyle = shut ? "#a52a1a" : "#12614c"; g.fillRect(0, 0, w, h);
    g.strokeStyle = "#fff"; g.lineWidth = 10;
    g.beginPath(); g.roundRect(16, 16, w - 32, h - 32, 26); g.stroke();
    g.fillStyle = "#fff"; g.textBaseline = "middle";
    g.font = "700 104px Overpass, sans-serif"; g.fillText(name, 54, h / 2 + 8);
    g.textAlign = "right"; g.font = "800 112px Overpass, sans-serif"; g.fillText(mode, w - 54, h / 2 + 8);
  });
}

function paperTexture(name, mode) {
  return canvas(512, 680, (g, w, h) => {
    g.fillStyle = "#fffdf6"; g.fillRect(0, 0, w, h);
    g.fillStyle = "#17303a"; g.textAlign = "center";
    g.font = "700 74px Overpass, sans-serif"; g.fillText(name, w / 2, 130);
    g.font = "800 190px Overpass, sans-serif"; g.fillText(mode, w / 2, 340);
    g.fillStyle = "#b9c4c2";
    for (let i = 0; i < 6; i++) g.fillRect(70, 420 + i * 36, i === 5 ? 210 : 372, 12);
  });
}

function box(w, h, d, material, x = 0, y = 0, z = 0) {
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), material);
  mesh.position.set(x, y, z);
  mesh.castShadow = mesh.receiveShadow = true;
  return mesh;
}

function round(w, h, d, radius, material) {
  const mesh = new THREE.Mesh(new THREE.RoundedBoxGeometry(w, h, d, 3, radius), material);
  mesh.castShadow = mesh.receiveShadow = true;
  return mesh;
}

function person() {
  const group = new THREE.Group();
  const coat = new THREE.MeshStandardMaterial({ roughness: 0.75 });
  const skin = new THREE.MeshStandardMaterial({ color: "#a8714c", roughness: 0.6 });
  const dark = new THREE.MeshStandardMaterial({ color: "#1f2d38", roughness: 0.8 });
  const part = (geometry, material, x, y, z, parent = group) => {
    const mesh = new THREE.Mesh(geometry, material);
    mesh.position.set(x, y, z); mesh.castShadow = true; parent.add(mesh);
    return mesh;
  };
  const body = new THREE.Mesh(new THREE.LatheGeometry(
    [[0, 0.52], [0.27, 0.52], [0.25, 0.75], [0.2, 1.05], [0.15, 1.2], [0.06, 1.27], [0, 1.27]].map(p => new THREE.Vector2(...p)), 24), coat);
  body.castShadow = true; group.add(body);
  part(new THREE.SphereGeometry(0.155, 24, 18), skin, 0, 1.45, 0);
  part(new THREE.SphereGeometry(0.165, 24, 12, 0, 7, 0, 1.45), dark, -0.012, 1.47, 0);
  const limb = (z, y, long, thick, material, end) => {
    const joint = new THREE.Group(); joint.position.set(0, y, z); group.add(joint);
    part(new THREE.CapsuleGeometry(thick, long, 4, 10), material, 0, -long / 2, 0, joint);
    part(new THREE.SphereGeometry(thick * 1.15, 12, 10), end, thick === 0.05 ? 0 : 0.04, -long - 0.04, 0, joint);
    return joint;
  };
  const legs = [limb(0.1, 0.6, 0.46, 0.07, dark, dark), limb(-0.1, 0.6, 0.46, 0.07, dark, dark)];
  const arms = [limb(0.24, 1.14, 0.4, 0.05, coat, skin), limb(-0.24, 1.14, 0.4, 0.05, coat, skin)];
  return { group, coat, legs, arms };
}

export class World {
  constructor(element) {
    this.renderer = new THREE.WebGLRenderer({ canvas: element, antialias: true, powerPreference: "high-performance" });
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.15;
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFShadowMap;
    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color("#28505c");
    this.scene.fog = new THREE.Fog("#28505c", 17, 34);
    this.camera = new THREE.PerspectiveCamera(32, 1, 0.1, 80);
    this.target = new THREE.Vector3();
    this.shift = [0, 0];
    this.sky();
    this.house();
    this.furniture();
    this.walker = person();
    this.scene.add(this.walker.group);
    this.label([["home", "755"], ["riya", "700"]], ["notes.txt", "666"], [true, false]);
    this.person("stranger");
    this.state({});
  }

  sky() {
    // Evening light from the sky. It also gives metal and varnish something to reflect.
    const room = new THREE.Scene();
    const dome = new THREE.Mesh(new THREE.SphereGeometry(10, 32, 16), new THREE.MeshBasicMaterial({
      side: THREE.BackSide,
      map: canvas(8, 256, (g, w, h) => {
        const fade = g.createLinearGradient(0, 0, 0, h);
        [[0, "#1c4656"], [0.42, "#5f8a90"], [0.5, "#e9b887"], [0.54, "#54707a"], [1, "#16303a"]].forEach(s => fade.addColorStop(...s));
        g.fillStyle = fade; g.fillRect(0, 0, w, h);
      }),
    }));
    room.add(dome);
    const maker = new THREE.PMREMGenerator(this.renderer);
    this.scene.environment = maker.fromScene(room, 0.03).texture;
    this.scene.environmentIntensity = 0.42;
    maker.dispose();
    const moon = new THREE.DirectionalLight("#9cc7dc", 0.75);
    moon.position.set(-7, 10, 9); moon.target.position.set(4, 0, 0);
    moon.castShadow = true; moon.shadow.mapSize.set(2048, 2048);
    Object.assign(moon.shadow.camera, { left: -13, right: 13, top: 10, bottom: -8, near: 1, far: 34 });
    moon.shadow.bias = -0.0004; moon.shadow.normalBias = 0.03;
    this.scene.add(moon, moon.target);
    const ground = new THREE.Mesh(new THREE.PlaneGeometry(120, 80), new THREE.MeshStandardMaterial({ color: "#5b929a", roughness: 0.95 }));
    ground.rotation.x = -Math.PI / 2; ground.position.y = -0.3; ground.receiveShadow = true;
    this.scene.add(ground);
  }

  house() {
    const grain = plaster();
    const wall = color => new THREE.MeshStandardMaterial({ color, roughness: 0.92, bumpMap: grain, bumpScale: 0.9 });
    const colours = ["#c9d5cf", "#d9c9a8", "#cfaf9a"];
    const cap = new THREE.MeshStandardMaterial({ color: "#f1f3ee", roughness: 0.7 });
    const floor = boards(["#a77a4e", "#9c6f45", "#b1865a", "#936842"], "#4a3220");
    floor.repeat.set(3.2, 0.9);
    const long = ROOM * 3;
    this.scene.add(box(long + 0.5, 0.3, DEEP + 0.5, cap, ROOM, -0.16, 0));
    const top = box(long, 0.06, DEEP, new THREE.MeshStandardMaterial({ map: floor, roughness: 0.48 }), ROOM, 0, 0);
    this.scene.add(top);
    const back = -DEEP / 2;
    this.lamps = [];
    colours.forEach((colour, i) => {
      const x = i * ROOM;
      this.scene.add(box(ROOM, HIGH, 0.14, wall(colour), x, HIGH / 2, back));
      this.scene.add(box(ROOM, 0.16, 0.05, cap, x, 0.11, back + 0.09));
      this.lamps.push(this.lamp(x));
    });
    this.scene.add(box(long + 0.14, 0.09, 0.24, cap, ROOM, HIGH + 0.04, back));
    this.scene.add(box(0.14, HIGH, DEEP, wall(colours[2]), long - ROOM / 2, HIGH / 2, 0));
    this.scene.add(box(0.24, 0.09, DEEP + 0.1, cap, long - ROOM / 2, HIGH + 0.04, 0));
    this.doors = DOORS_AT.map((x, i) => this.door(x, wall(colours[i]), cap));
  }

  lamp(x) {
    const shade = new THREE.Mesh(new THREE.ConeGeometry(0.34, 0.26, 32, 1, true),
      new THREE.MeshStandardMaterial({ color: "#17303a", roughness: 0.4, metalness: 0.3, side: THREE.DoubleSide }));
    shade.position.set(x, 2.62, 0.1);
    const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.1, 16, 12),
      new THREE.MeshStandardMaterial({ color: "#fff2d0", emissive: "#ffbf5e", emissiveIntensity: 0 }));
    bulb.position.set(x, 2.52, 0.1);
    const cord = new THREE.Mesh(new THREE.CylinderGeometry(0.012, 0.012, 0.5), shade.material);
    cord.position.set(x, 2.98, 0.1);
    const bar = box(0.06, 0.06, 1.9, shade.material, x, 3.2, -0.85);
    bar.castShadow = false;
    const spot = new THREE.SpotLight("#ffc874", 0, 9, 1.15, 0.65, 1.4);
    spot.position.set(x, 2.5, 0.1); spot.target.position.set(x, 0, 0.1);
    spot.castShadow = true; spot.shadow.mapSize.set(1024, 1024);
    spot.shadow.camera.near = 0.3; spot.shadow.bias = -0.0006; spot.shadow.normalBias = 0.02;
    const glow = new THREE.PointLight("#ffcf8a", 0, 5.2, 1.6);
    glow.position.set(x, 1.9, 0.5);
    this.scene.add(shade, bulb, cord, bar, spot, spot.target, glow);
    return { bulb, spot, glow };
  }

  door(x, wall, cap) {
    const front = 1.35, z = 0.25;   // the wall is shorter at the front, so we can look past it
    const from = -DEEP / 2, a = z - DOOR / 2, b = z + DOOR / 2;
    this.scene.add(box(0.14, HIGH, a - from, wall, x, HIGH / 2, (a + from) / 2));
    this.scene.add(box(0.14, HIGH, front - b, wall, x, HIGH / 2, (b + front) / 2));
    this.scene.add(box(0.14, HIGH - DOOR_HIGH, DOOR, wall, x, (HIGH + DOOR_HIGH) / 2, z));
    this.scene.add(box(0.24, 0.09, front - from + 0.06, cap, x, HIGH + 0.04, (front + from) / 2));
    for (const side of [a - 0.03, b + 0.03]) this.scene.add(box(0.22, DOOR_HIGH + 0.06, 0.08, cap, x, DOOR_HIGH / 2, side));
    this.scene.add(box(0.22, 0.09, DOOR + 0.14, cap, x, DOOR_HIGH + 0.05, z));
    const hinge = new THREE.Group(); hinge.position.set(x, 0.04, a);
    const paint = new THREE.MeshStandardMaterial({ color: "#1c7259", roughness: 0.38 });
    const brass = new THREE.MeshStandardMaterial({ color: "#d9a441", metalness: 0.9, roughness: 0.28 });
    const leaf = round(0.07, DOOR_HIGH - 0.06, DOOR - 0.03, 0.02, paint); leaf.position.set(0, DOOR_HIGH / 2, DOOR / 2); hinge.add(leaf);
    for (const [y, h] of [[0.6, 0.72], [1.52, 0.82]]) {
      const panel = round(0.1, h, DOOR - 0.36, 0.02, paint); panel.position.set(0, y, DOOR / 2); hinge.add(panel);
    }
    const knob = new THREE.Mesh(new THREE.SphereGeometry(0.055, 16, 12), brass);
    knob.scale.x = 2.6; knob.position.set(0, 1.03, DOOR - 0.13); knob.castShadow = true; hinge.add(knob);
    // A shut door also gets a bar across it, so it does not depend on colour.
    const bar = round(0.09, 0.2, DOOR + 0.3, 0.03, new THREE.MeshStandardMaterial({ color: "#c43a24", roughness: 0.45 }));
    bar.position.set(x - 0.12, 1.32, z);
    const sign = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.42, 1.26), new THREE.MeshStandardMaterial({ roughness: 0.45 }));
    sign.position.set(x - 0.1, 2.53, z); sign.castShadow = true;
    this.scene.add(hinge, bar, sign);
    return { hinge, paint, bar, sign };
  }

  furniture() {
    const metal = new THREE.MeshStandardMaterial({ color: "#5d7f86", roughness: 0.42, metalness: 0.35 });
    const dark = new THREE.MeshStandardMaterial({ color: "#17303a", roughness: 0.6 });
    const wood = new THREE.MeshStandardMaterial({ color: "#8a5a36", roughness: 0.55 });
    const back = -DEEP / 2 + 0.42;
    const cabinet = (x, drawers) => {
      const high = drawers * 0.42;
      const body = round(0.62, high, 0.55, 0.02, metal); body.position.set(x, high / 2 + 0.05, back); this.scene.add(body);
      for (let i = 0; i < drawers; i++) {
        const face = round(0.55, 0.36, 0.04, 0.015, metal); face.position.set(x, 0.26 + i * 0.42, back + 0.29);
        const handle = box(0.2, 0.03, 0.04, dark, x, 0.33 + i * 0.42, back + 0.33);
        this.scene.add(face, handle);
      }
    };
    cabinet(3.3, 4); cabinet(3.95, 4); cabinet(4.6, 3); cabinet(7.6, 3); cabinet(8.25, 3);
    // Entrance: a bench and a plant.
    const seat = round(1.5, 0.09, 0.42, 0.03, wood); seat.position.set(-0.4, 0.5, back); this.scene.add(seat);
    for (const x of [-1.02, 0.22]) this.scene.add(box(0.07, 0.46, 0.34, dark, x, 0.25, back));
    this.plant(1.35, back + 0.05); this.plant(5.5, back);
    const books = ["#c43a24", "#e0a02c", "#1c7259", "#e9eee8", "#3f6fa8", "#c9893c"];
    this.scene.add(box(1.5, 0.05, 0.28, wood, 9.6, 1.62, -DEEP / 2 + 0.2));
    for (let i = 0; i < 13; i++) {
      const high = 0.27 + (i * 7 % 5) * 0.03;
      this.scene.add(box(0.075, high, 0.2, new THREE.MeshStandardMaterial({ color: books[i % 6], roughness: 0.7 }), 9.0 + i * 0.092, 1.645 + high / 2, -DEEP / 2 + 0.2));
    }
    // The file stands on a small table in the last room.
    const table = new THREE.Mesh(new THREE.CylinderGeometry(0.42, 0.42, 0.06, 40), wood);
    table.position.set(FILE_AT, 0.86, 0.35); table.castShadow = table.receiveShadow = true;
    const leg = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.22, 0.82, 24), dark);
    leg.position.set(FILE_AT, 0.44, 0.35); leg.castShadow = true;
    this.paper = new THREE.Mesh(new THREE.BoxGeometry(0.5, 0.67, 0.02), new THREE.MeshStandardMaterial({ roughness: 0.8, emissive: "#ffffff", emissiveIntensity: 0.12 }));
    this.paper.castShadow = true;
    this.scene.add(table, leg, this.paper);
  }

  plant(x, z) {
    const pot = new THREE.Mesh(new THREE.CylinderGeometry(0.2, 0.14, 0.34, 24), new THREE.MeshStandardMaterial({ color: "#c9785a", roughness: 0.85 }));
    pot.position.set(x, 0.21, z); pot.castShadow = true; this.scene.add(pot);
    const green = new THREE.MeshStandardMaterial({ color: "#3b7d57", roughness: 0.65, side: THREE.DoubleSide });
    const leaf = new THREE.SphereGeometry(0.5, 10, 8); leaf.scale(0.16, 1, 0.035); leaf.translate(0, 0.5, 0);
    for (let i = 0; i < 11; i++) {
      const mesh = new THREE.Mesh(leaf, green);
      mesh.position.set(x, 0.32, z); mesh.rotation.set(0, i * 2.4, 0.16 + (i % 4) * 0.16, "YXZ");
      mesh.scale.setScalar(0.62 + (i % 3) * 0.16); mesh.castShadow = true; this.scene.add(mesh);
    }
  }

  // --- what the page may change ---

  label(folders, file, open) {
    const key = JSON.stringify([folders, file, open]);
    if (key === this.labels) return;
    this.labels = key;
    this.doors.forEach((door, i) => {
      door.sign.material.map?.dispose();
      const side = signTexture(...folders[i], !open[i]);
      // The texture faces -x, towards someone who walks in.
      door.sign.material.map = side; door.sign.material.needsUpdate = true;
      door.bar.visible = !open[i];
      door.paint.color.set(open[i] ? "#1c7259" : "#7d2f26");
    });
    this.paper.material.map?.dispose();
    this.paper.material.map = this.paper.material.emissiveMap = paperTexture(...file);
    this.paper.material.needsUpdate = true;
  }

  person(kind) { this.walker.coat.color.set(COATS[kind]); }

  // doors: 0 shut to 1 open. lamps: 0 to 1. x: where the walker is. back: walking home.
  state({ doors = [0, 0], lamps = [0, 0, 0], x = -1.5, back = false, reach = 0, taken = 0, nod = 0, walk = 0 }) {
    this.doors.forEach((door, i) => { door.hinge.rotation.y = doors[i] * 1.75; });
    this.lamps.forEach((lamp, i) => {
      lamp.spot.intensity = lamps[i] * 46; lamp.glow.intensity = lamps[i] * 5; lamp.bulb.material.emissiveIntensity = lamps[i] * 5;
    });
    const { group, legs, arms } = this.walker;
    group.position.set(x, 0.03 + Math.abs(Math.sin(x * 4.2)) * 0.025 * walk, 0.25);
    group.rotation.y = (back ? Math.PI : 0) + Math.sin(nod * 20) * 0.35 * (nod > 0 && nod < 1 ? 1 : 0);
    const swing = Math.sin(x * 4.2) * 0.62 * walk;
    legs[0].rotation.z = swing; legs[1].rotation.z = -swing;
    arms[0].rotation.z = Math.max(-swing * 0.8, reach * 1.45); arms[1].rotation.z = Math.max(swing * 0.8, reach * 1.45);
    if (taken > 0) {
      const ahead = back ? -0.42 : 0.42;
      this.paper.position.set(THREE.MathUtils.lerp(FILE_AT, x + ahead, taken), THREE.MathUtils.lerp(1.24, 1.12, taken), THREE.MathUtils.lerp(0.35, 0.5, taken));
      this.paper.rotation.set(0, -0.45, 0);
    } else {
      this.paper.position.set(FILE_AT, 1.24, 0.35); this.paper.rotation.set(-0.08, -0.45, 0);
    }
  }

  look(from, at) {
    this.camera.position.set(...from); this.target.set(...at);
    // The fog starts behind the house, however far back a narrow screen puts the camera.
    const far = this.camera.position.distanceTo(this.target);
    this.scene.fog.near = far + 1; this.scene.fog.far = far + 17;
  }

  size() {
    const { clientWidth: w, clientHeight: h } = this.renderer.domElement;
    if (!w || !h) return false;
    const ratio = Math.min(devicePixelRatio, w < 700 ? 1.5 : 2);
    if (this.shown !== `${w} ${h} ${ratio}`) {
      this.shown = `${w} ${h} ${ratio}`;
      this.renderer.setPixelRatio(ratio); this.renderer.setSize(w, h, false);
      this.camera.aspect = w / h;
    }
    // Slide the picture away from the words instead of printing words over it.
    this.camera.setViewOffset(w, h, -this.shift[0] * w, -this.shift[1] * h, w, h);
    return true;
  }

  render() {
    if (!this.size()) return;
    this.camera.lookAt(this.target);
    this.renderer.render(this.scene, this.camera);
  }
}
