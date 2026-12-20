import * as T from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { VRMLoaderPlugin, VRMUtils } from "@pixiv/three-vrm";

const el = (id) => document.getElementById(id);
const scene = new T.Scene();
const camera = new T.PerspectiveCamera(36, 1, 0.001, 1000);
let model, orbit, renderer, meta, center, radius, format;
let refreshInk;
function draw() {
  renderer.render(scene, camera);
  refreshInk?.();
}
function fit(direction) {
  const dist =
    (radius * 1.12) /
    Math.sin(
      Math.atan(
        Math.tan((camera.fov * Math.PI) / 360) * Math.min(camera.aspect, 1),
      ),
    );
  orbit.target.copy(center);
  camera.position
    .copy(center)
    .addScaledVector(new T.Vector3(...direction).normalize(), dist);
  orbit.update();
  draw();
}
function setCamera(c) {
  const valid = (p) =>
    Array.isArray(p) && p.length === 3 && p.every(Number.isFinite);
  if (
    c.space !== "gltf" ||
    String(c.up) !== "0,1,0" ||
    !valid(c.position) ||
    !valid(c.target) ||
    !Number.isFinite(c.fovDeg) ||
    c.fovDeg < 5 ||
    c.fovDeg > 120 ||
    new T.Vector3(...c.position).distanceTo(new T.Vector3(...c.target)) < 1e-7
  )
    throw Error("Expected gltf Y-up camera");
  camera.position.fromArray(c.position);
  orbit.target.fromArray(c.target);
  camera.fov = c.fovDeg;
  camera.updateProjectionMatrix();
  orbit.update();
  draw();
  return true;
}
function state() {
  return {
    ...meta,
    version: 1,
    path: meta.paths[0],
    format,
    time: null,
    selection: null,
    compare: null,
    annotations: [],
    camera: {
      space: "gltf",
      up: camera.up.toArray(),
      position: camera.position.toArray(),
      target: orbit.target.toArray(),
      fovDeg: camera.fov,
    },
    error: el("msg").textContent,
  };
}
export async function replace() {
  const manager = new T.LoadingManager();
  manager.setURLModifier((url) => {
    if (!/^(blob:|data:)/.test(url))
      throw Error("外部参照を含まない GLB / VRM を使用してください");
    return url;
  });
  const loader = new GLTFLoader(manager);
  loader.register((parser) => new VRMLoaderPlugin(parser));
  const response = await fetch("0?v=" + Date.now());
  if (!response.ok) throw Error("Model HTTP " + response.status);
  const gltf = await loader.parseAsync(await response.arrayBuffer(), "");
  const vrm = gltf.userData.vrm;
  if (vrm) VRMUtils.rotateVRM0(vrm);
  const next = vrm?.scene ?? gltf.scene;
  next.updateMatrixWorld(true);
  const bounds = new T.Box3()
    .setFromObject(next, true)
    .getBoundingSphere(new T.Sphere());
  if (!Number.isFinite(bounds.radius) || bounds.radius <= 0)
    throw Error("モデルの範囲を取得できません");
  const initial = !model;
  if (model) {
    scene.remove(model);
    VRMUtils.deepDispose(model);
  }
  model = next;
  scene.add(model);
  radius = bounds.radius;
  center = bounds.center;
  format = vrm ? "VRM " + vrm.meta.metaVersion : "GLB";
  camera.near = radius / 1000;
  camera.far = Math.max(
    radius * 5000,
    camera.position.distanceTo(center) + radius * 2,
  );
  camera.updateProjectionMatrix();
  if (initial) fit([0.65, 0.32, 1]);
  el("kind").textContent = format;
  draw();
}
export async function init(info, ink, overlay) {
  meta = info;
  const area = document.querySelector("main");
  renderer = new T.WebGLRenderer({ antialias: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  area.replaceChildren(renderer.domElement, ink);
  scene.background = new T.Color(0x19212c);
  scene.add(new T.HemisphereLight(0xf6faff, 0xb8a3a3, 1.75));
  const key = new T.DirectionalLight(0xfff4e8, 2.4);
  key.position.set(3, 6, 4);
  scene.add(key);
  const rim = new T.DirectionalLight(0xaacfff, 1.8);
  rim.position.set(-2, 2, -4);
  scene.add(rim);
  orbit = new OrbitControls(camera, renderer.domElement);
  orbit.addEventListener("change", draw);
  function resize() {
    const w = Math.max(1, area.clientWidth),
      h = Math.max(1, area.clientHeight);
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    draw();
  }
  resize();
  new ResizeObserver(resize).observe(area);
  await replace();
  el("file").textContent = meta.paths[0].split("/").pop();
  refreshInk = overlay;
  window.__ternReview = {
    state,
    setCamera,
    capture(layer) {
      draw();
      const src = renderer.domElement;
      const dest = document.createElement("canvas");
      dest.width = src.width;
      dest.height = src.height;
      const c = dest.getContext("2d");
      c.drawImage(src, 0, 0);
      if (layer !== "raw") c.drawImage(ink, 0, 0, dest.width, dest.height);
      return dest.toDataURL("image/png").split(",")[1];
    },
  };
}
export function views(tr) {
  function button(label, action) {
    let b = document.createElement("button");
    b.textContent = tr(label);
    b.onclick = action;
    el("controls").append(b);
  }
  for (const [label, dir] of Object.entries({
    全体: [0.65, 0.32, 1],
    正面: [0, 0, 1],
    右: [1, 0, 0],
    背面: [0, 0, -1],
    上: [0, 1, 0.0001],
  }))
    button(label, () => fit(dir));
  el("help").textContent = tr(
    "操作で回転・移動 · 注釈番号で描いた視点に戻る   /   Y-up",
  );
}
