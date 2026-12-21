// צופה תלת-ממדי. הגיאומטריה והתנועה מגיעות מ-Python; כאן רק מציירים ומנפישים.
// מערכת הצירים של הארון (x רוחב, y עומק, z גובה) ממופה ל-Three כך: (x, z, -y), בס"מ -> מטרים.
import * as THREE from "three";
import { OrbitControls } from "./vendor/OrbitControls.js";
import { RoomEnvironment } from "./vendor/RoomEnvironment.js";

const M = 0.01;
const view = document.getElementById("view");
const playButton = document.getElementById("play");

const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
view.prepend(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color("#e9e6e1");
scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.04).texture;
scene.environmentIntensity = 0.45;

const camera = new THREE.PerspectiveCamera(35, 1, 0.05, 200);
const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.maxPolarAngle = Math.PI * 0.495;

scene.add(new THREE.HemisphereLight("#fffaf2", "#8b8178", 0.9));
const sun = new THREE.DirectionalLight("#fff2e0", 1.8);
sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
sun.shadow.bias = -0.0004;
sun.shadow.normalBias = 0.02;
scene.add(sun, sun.target);

// ---------- טקסטורות (מצוירות בקוד) ----------
const FINISHES = {
  oak: { base: "#c89b68", grain: "#8d6238" },
  walnut: { base: "#76503a", grain: "#3d2417" },
  ash: { base: "#d9c6a5", grain: "#a58d68" },
  painted: { base: "#efece6", grain: null },
};
const textures = {};

function random(seed) {
  return () => (seed = (seed * 16807) % 2147483647) / 2147483647;
}

function woodTexture(name) {
  if (textures[name]) return textures[name];
  const { base, grain } = FINISHES[name] || FINISHES.oak;
  const size = 1024, rnd = random(7);
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = size;
  const g = canvas.getContext("2d");
  g.fillStyle = base;
  g.fillRect(0, 0, size, size);
  if (grain) {
    g.strokeStyle = grain;
    for (let i = 0; i < 420; i++) {
      const x = rnd() * size, amp = 2 + rnd() * 9, phase = rnd() * 6.3, waves = 1 + Math.floor(rnd() * 2);
      g.globalAlpha = 0.05 + rnd() * 0.3;
      g.lineWidth = 0.6 + rnd() * 2.6;
      for (const shift of [-size, 0, size]) {
        g.beginPath();
        for (let y = 0; y <= size; y += 16) {
          const px = x + shift + amp * Math.sin((y / size) * 6.283 * waves + phase);
          y ? g.lineTo(px, y) : g.moveTo(px, y);
        }
        g.stroke();
      }
    }
  }
  g.globalAlpha = 0.06;
  for (let i = 0; i < 9000; i++) {
    g.fillStyle = rnd() > 0.5 ? "#000" : "#fff";
    g.fillRect(rnd() * size, rnd() * size, 1.5, grain ? 5 : 1.5);
  }
  const texture = new THREE.CanvasTexture(canvas);
  texture.wrapS = texture.wrapT = THREE.RepeatWrapping;
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.anisotropy = renderer.capabilities.getMaxAnisotropy();
  return (textures[name] = texture);
}

function materials(finish) {
  const tint = new THREE.Color(finish.color);
  const wood = (shade, roughness = 0.62) => new THREE.MeshStandardMaterial({
    map: woodTexture(finish.name), color: tint.clone().multiplyScalar(shade), roughness });
  const front = wood(1, finish.name === "painted" ? 0.4 : 0.55);
  const body = wood(0.92);
  return {
    door: front, drawer_front: front, trim: wood(1.06, 0.5), side: body, top: body, bottom: body,
    shelf: body, filler: body, back: wood(0.72), plinth: wood(0.42),
    drawer_part: new THREE.MeshStandardMaterial({ map: woodTexture("ash"), roughness: 0.7 }),
    countertop: new THREE.MeshStandardMaterial({ color: "#3d3b39", roughness: 0.32, metalness: 0.1 }),
    handle: new THREE.MeshStandardMaterial({ color: "#c9ccd0", metalness: 0.95, roughness: 0.28,
                                             envMapIntensity: 2 }),
    grip: new THREE.MeshStandardMaterial({ color: "#1d1a18", roughness: 0.8 }),
    mirror: new THREE.MeshStandardMaterial({ color: "#e4ecf0", metalness: 1, roughness: 0.04,
                                             envMapIntensity: 2.4 }),
  };
}

// UV לפי מידות אמיתיות, כשהסיבים לאורך הצלע הארוכה של הלוח
function boxGeometry(size, center) {
  const geometry = new THREE.BoxGeometry(...size);
  const { position, normal, uv } = geometry.attributes;
  const long = size.indexOf(Math.max(...size));
  for (let i = 0; i < position.count; i++) {
    const p = [position.getX(i), position.getY(i), position.getZ(i)];
    const n = [normal.getX(i), normal.getY(i), normal.getZ(i)].findIndex((v) => Math.abs(v) > 0.5);
    let [u, v] = [0, 1, 2].filter((a) => a !== n);
    if (u === long) [u, v] = [v, u];
    uv.setXY(i, p[u] + center[u], p[v] + center[v]);
  }
  return geometry;
}

// ---------- בניית הסצנה ----------
let cabinet = new THREE.Group(), room = new THREE.Group();
let movers = [], walls = [], home = null, data = null, lastJson = "", lastBounds = "", playing = null;
scene.add(cabinet, room);
const edgeMaterial = new THREE.LineBasicMaterial({ color: "#2b1d12", transparent: true, opacity: 0.22 });

function clear(group) {
  group.traverse((o) => o.geometry?.dispose());
  group.clear();
}

function buildCabinet() {
  clear(cabinet);
  movers = [];
  const mats = materials(data.finish), pivots = new Map();
  for (const part of data.parts) {
    const [x, y, z, dx, dy, dz] = part.box.map((v) => v * M);
    const size = [dx, dz, dy], center = [x + dx / 2, z + dz / 2, -(y + dy / 2)];
    const mesh = new THREE.Mesh(boxGeometry(size, center), mats[part.kind] || mats.side);
    mesh.position.set(...center);
    mesh.castShadow = mesh.receiveShadow = true;
    mesh.add(new THREE.LineSegments(new THREE.EdgesGeometry(mesh.geometry), edgeMaterial));
    const motion = part.motion;
    if (!motion) {
      cabinet.add(mesh);
      continue;
    }
    const key = JSON.stringify(motion);
    let node = pivots.get(key);
    if (!node) {
      node = new THREE.Group();
      if (motion.type === "hinge") node.position.set(motion.pivot[0] * M, 0, -motion.pivot[1] * M);
      pivots.set(key, node);
      movers.push({ node, motion });
      cabinet.add(node);
    }
    mesh.position.sub(node.position);
    node.add(mesh);
  }
}

function buildRoom() {
  clear(room);
  walls = [];
  const r = data.room, width = r.width * M, back = r.back * M;
  const height = Math.max(r.height * M + 0.6, 2.7), depth = back - r.front * M + 3;
  const floorMap = woodTexture("ash").clone();
  floorMap.repeat.set(0.7, 0.7);
  floorMap.needsUpdate = true;
  const floor = new THREE.Mesh(boxGeometry([width + 8, 0.04, depth + 3], [0, 0, 0]),
    new THREE.MeshStandardMaterial({ map: floorMap, color: "#b9aa97", roughness: 0.75 }));
  floor.position.set(width / 2, -0.021, -back + (depth + 3) / 2 - 0.05);
  floor.receiveShadow = true;
  room.add(floor);

  const paint = new THREE.MeshStandardMaterial({ color: "#ded8cf", roughness: 0.95 });
  const wall = (size, position, visible) => {
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(...size), paint);
    mesh.position.set(...position);
    mesh.receiveShadow = true;
    room.add(mesh);
    walls.push({ mesh, visible });
  };
  const backZ = -back - 0.035;
  wall([width + (r.left ? 0.1 : 4) / 2 + (r.right ? 0.1 : 4) / 2, height, 0.05],
       [width / 2 + ((r.right ? 0.1 : 4) - (r.left ? 0.1 : 4)) / 4, height / 2, backZ],
       (c) => c.z > backZ);
  const sideZ = -back + depth / 2 - 0.05;
  if (r.left) wall([0.05, height, depth], [-0.035, height / 2, sideZ], (c) => c.x > -0.01);
  if (r.right) wall([0.05, height, depth], [width + 0.035, height / 2, sideZ], (c) => c.x < width + 0.01);
}

function frameCamera() {
  const box = new THREE.Box3().setFromObject(cabinet);
  if (box.isEmpty()) return;
  const center = box.getCenter(new THREE.Vector3()), size = box.getSize(new THREE.Vector3());
  const tan = Math.tan((camera.fov * Math.PI) / 360);
  const distance = 1.3 * Math.max(size.y / 2 / tan, size.x / 2 / tan / camera.aspect) + size.z;
  const corner = data.room.left;
  const direction = new THREE.Vector3(data.room.right ? 0.02 : 0.34, corner ? 0.42 : 0.2, 0.92).normalize();
  home = { target: center, position: center.clone().addScaledVector(direction, distance) };
  controls.minDistance = 0.4;
  controls.maxDistance = distance * 3;
  resetView();

  const radius = size.length() / 2 + 0.5;
  sun.position.copy(center).add(new THREE.Vector3(0.45, 0.85, 1).normalize().multiplyScalar(radius * 2));
  sun.target.position.copy(center);
  Object.assign(sun.shadow.camera, { left: -radius, right: radius, top: radius, bottom: -radius,
                                     near: 0.1, far: radius * 4 });
  sun.shadow.camera.updateProjectionMatrix();
}

function resetView() {
  if (!home) return;
  camera.position.copy(home.position);
  controls.target.copy(home.target);
  controls.update();
}

// ---------- הנפשה ----------
function pose(doors, drawers) {
  for (const { node, motion } of movers) {
    if (motion.type === "hinge") node.rotation.y = THREE.MathUtils.degToRad(motion.angle) * doors;
    else node.position.set(motion.vector[0] * M * drawers, 0, -motion.vector[1] * M * drawers);
  }
}

const ease = (t) => (1 - Math.cos(Math.PI * Math.min(Math.max(t, 0), 1))) / 2;
const DURATION = 14.5; // דלתות 1.6, מגירות 1.4, סיבוב 9, סגירה 1.2+1.3

function animate(seconds) {
  const doors = seconds < 13.2 ? ease(seconds / 1.6) : 1 - ease((seconds - 13.2) / 1.3);
  const drawers = seconds < 12 ? ease((seconds - 1.6) / 1.4) : 1 - ease((seconds - 12) / 1.2);
  pose(doors, drawers);
  const offset = playing.start.position.clone().sub(playing.start.target);
  offset.applyAxisAngle(new THREE.Vector3(0, 1, 0), 2 * Math.PI * ease((seconds - 3) / 9));
  camera.position.copy(playing.start.target).add(offset);
  camera.lookAt(playing.start.target);
}

function play() {
  playing = { began: performance.now(),
              start: { position: camera.position.clone(), target: controls.target.clone() } };
  controls.enabled = false;
  playButton.textContent = "■ עצור";
}

function stop() {
  if (playing) {
    camera.position.copy(playing.start.position);
    controls.target.copy(playing.start.target);
  }
  playing = null;
  controls.enabled = true;
  playButton.textContent = "▶ נגן";
  pose(0, 0);
}

playButton.onclick = () => (playing ? stop() : play());
document.getElementById("reset").onclick = () => { stop(); resetView(); };

renderer.setAnimationLoop(() => {
  if (playing) {
    const seconds = (performance.now() - playing.began) / 1000;
    if (seconds >= DURATION) stop();
    else animate(seconds);
  }
  if (!playing) controls.update();
  for (const wall of walls) wall.mesh.visible = wall.visible(camera.position);
  renderer.render(scene, camera);
});

// ---------- תקשורת עם Streamlit ----------
const send = (type, extra = {}) =>
  window.parent.postMessage({ isStreamlitMessage: true, type, ...extra }, "*");

let height = 720;
function resize() {
  const width = view.clientWidth || window.innerWidth;
  if (!width) return;
  renderer.setSize(width, height);
  camera.aspect = width / height;
  camera.updateProjectionMatrix();
}
window.addEventListener("resize", resize);

window.addEventListener("message", (event) => {
  if (event.source !== window.parent || event.data?.type !== "streamlit:render") return;
  const args = event.data.args;
  height = args.height || 720;
  resize();
  send("streamlit:setFrameHeight", { height });
  const json = JSON.stringify(args.scene);
  if (json === lastJson) return;
  lastJson = json;
  stop();
  data = args.scene;
  buildCabinet();
  buildRoom();
  // שומרים את זווית המבט כשמשנים רק גימור או אפשרויות, וממקמים מחדש כשהמידות משתנות
  const bounds = JSON.stringify(data.room);
  if (bounds !== lastBounds) frameCamera();
  lastBounds = bounds;
});
send("streamlit:componentReady", { apiVersion: 1 });
