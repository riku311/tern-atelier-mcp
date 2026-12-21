import { createPose } from "./pose.js";
import { pick } from "./picking.js";
import * as T from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { VRMLoaderPlugin, VRMUtils } from "@pixiv/three-vrm";

const el = (id) => document.getElementById(id);
const scene = new T.Scene();
const camera = new T.PerspectiveCamera(36, 1, 0.001, 1000);
let model, orbit, renderer, meta, center, radius, format;
let refreshInk, pose;
const key = new T.DirectionalLight(0xfff4e8, 2.4);
const lighting = { angleDeg: 0, shadows: false, wireframe: false };
function updateLighting() {
  const angle = (lighting.angleDeg * Math.PI) / 180;
  key.position
    .set(3, 6, 4)
    .applyAxisAngle(new T.Vector3(0, 1, 0), angle)
    .multiplyScalar(radius)
    .add(center);
  key.target.position.copy(center);
  key.castShadow = renderer.shadowMap.enabled = lighting.shadows;
  Object.assign(key.shadow.camera, {
    left: -radius * 1.4,
    right: radius * 1.4,
    top: radius * 1.4,
    bottom: -radius * 1.4,
    near: radius,
    far: radius * 12,
  });
  key.shadow.camera.updateProjectionMatrix();
  key.shadow.normalBias = radius * 0.003;
  draw();
}
function updateSurface() {
  model.traverse((obj) => {
    if (!obj.isMesh) return;
    obj.castShadow = obj.receiveShadow = true;
    for (const mat of [obj.material].flat()) mat.wireframe = lighting.wireframe;
  });
  draw();
}
function lens(mm) {
  // 35mm equivalent, 24 mm vertical gate independent of pane width.
  const fov = 2 * Math.atan(12 / mm);
  const ratio =
    Math.tan(T.MathUtils.degToRad(camera.fov) / 2) / Math.tan(fov / 2);
  const position = camera.position
    .clone()
    .sub(orbit.target)
    .multiplyScalar(ratio)
    .add(orbit.target);
  setCamera({
    ...state().camera,
    position: position.toArray(),
    fovDeg: T.MathUtils.radToDeg(fov),
  });
}
function updateLens() {
  const node = el("lens");
  if (!node) return;
  const mm = 12 / Math.tan((camera.fov * Math.PI) / 360);
  node.value = [24, 35, 50, 85].find((v) => Math.abs(v - mm) < 1e-5) ?? "";
}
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
  updateLens();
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
    time: pose?.snapshot().animation?.time ?? null,
    ...pose?.state(),
    lighting: { ...lighting },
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
export async function replace(info) {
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
  const saved = pose?.snapshot();
  pose?.dispose();
  meta = info;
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
  updateLighting();
  updateSurface();
  pose = createPose(model, gltf.animations, vrm?.expressionManager, draw);
  pose.restore(saved);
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
  scene.add(key, key.target);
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
  await replace(info);
  el("file").textContent = meta.paths[0].split("/").pop();
  refreshInk = overlay;
  return {
    state,
    seekPose(saved) {
      const animation = saved.animation
        ? { ...saved.animation, paused: true }
        : null;
      pose.restore({ animation, expression: saved.expression });
    },
    inspect(saved) {
      const light = saved.lighting;
      if (
        light.angleDeg !== lighting.angleDeg ||
        light.shadows !== lighting.shadows
      ) {
        lighting.angleDeg = light.angleDeg;
        lighting.shadows = light.shadows;
        updateLighting();
      }
      if (light.wireframe !== lighting.wireframe) {
        lighting.wireframe = light.wireframe;
        updateSurface();
      }
      this.seekPose(saved);
      setCamera(saved.camera);
    },
    setCamera,
    freeze() {
      pose.pause();
      return pose.snapshot();
    },
    restore(mark) {
      pose.restore(mark.pose);
      setCamera(mark.camera);
    },
    pick: (mark) => pick(model, camera, mark),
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
  const lenses = document.createElement("select");
  lenses.id = "lens";
  lenses.setAttribute("aria-label", tr("焦点距離"));
  lenses.add(new Option(tr("焦点距離"), ""));
  lenses.options[0].disabled = true;
  for (const mm of [24, 35, 50, 85]) lenses.add(new Option(mm + " mm", mm));
  lenses.onchange = () => lens(+lenses.value);
  el("controls").append(lenses);
  updateLens();
  const light = document.createElement("input");
  light.type = "range";
  light.min = -180;
  light.max = 180;
  light.value = lighting.angleDeg;
  light.setAttribute("aria-label", tr("ライト"));
  const caption = document.createElement("label");
  const angle = document.createElement("output");
  caption.append(tr("ライト"), light, angle);
  angle.textContent = lighting.angleDeg + "°";
  light.oninput = () => {
    lighting.angleDeg = +light.value;
    angle.textContent = light.value + "°";
    updateLighting();
  };
  el("controls").append(caption);
  for (const [k, label] of [
    ["wireframe", "ワイヤー"],
    ["shadows", "影"],
  ]) {
    const btn = document.createElement("button");
    btn.textContent = tr(label);
    const reflect = () => btn.setAttribute("aria-pressed", lighting[k]);
    btn.onclick = () => {
      lighting[k] = !lighting[k];
      reflect();
      if (k === "shadows") updateLighting();
      else updateSurface();
    };
    reflect();
    el("controls").append(btn);
  }
  el("motion").replaceChildren();
  pose.controls(el("motion"), tr);
  el("help").textContent = tr(
    "操作で回転・移動 · 注釈番号で描いた視点に戻る   /   Y-up",
  );
}
