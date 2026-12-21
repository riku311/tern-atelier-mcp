// Original self-contained review fixtures for GLB animation and VRM expressions.
import * as T from "three";
import { GLTFExporter } from "three/addons/exporters/GLTFExporter.js";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";
import { writeFileSync, mkdirSync } from "node:fs";
globalThis.FileReader = class {
  async readAsArrayBuffer(blob) {
    this.result = await blob.arrayBuffer();
    this.onloadend();
  }
  async readAsDataURL(blob) {
    this.result =
      "data:application/octet-stream;base64," +
      Buffer.from(await blob.arrayBuffer()).toString("base64");
    this.onloadend();
  }
};
const scene = new T.Scene();
const materials = new Map();
function mesh(geo, color, x, y, z) {
  if (!materials.has(color))
    materials.set(
      color,
      new T.MeshStandardMaterial({ color, metalness: 0.14, roughness: 0.54 }),
    );
  const obj = new T.Mesh(geo, materials.get(color));
  obj.name = "RoverPart_" + scene.children.length;
  obj.material.name = "Paint_" + obj.material.color.getHexString();
  obj.position.set(x, y, z);
  scene.add(obj);
  return obj;
}
const box = (w, h, d, r, ...rest) =>
  mesh(new RoundedBoxGeometry(w, h, d, 3, r), ...rest);
const ball = (r, ...args) => mesh(new T.SphereGeometry(r, 24, 16), ...args);
const ivory = 0xf1ece1,
  navy = 0x172336,
  teal = 0x13b6b3,
  gold = 0xff9a34;
box(1.58, 1.12, 1.03, 0.28, ivory, 0, 2.15, 0);
box(1.37, 0.83, 0.28, 0.14, navy, 0, 2.15, 0.43);
for (let sign of [-1, 1]) {
  const eye = box(0.115, 0.27, 0.08, 0.05, 0x58ffef, 0.31 * sign, 2.2, 0.57);
  eye.name = sign < 0 ? "LeftEye" : "RightEye";
  const closed = eye.geometry.attributes.position.clone();
  for (let i = 0; i < closed.count; i++) closed.setY(i, closed.getY(i) * 0.1);
  eye.geometry.morphAttributes.position = [closed];
  eye.updateMorphTargets();
  ball(0.2, teal, sign * 0.78, 2.1, 0);
  box(0.34, 0.57, 0.39, 0.15, teal, sign * 0.69, 1.17, 0).rotation.z =
    sign * 0.28;
  ball(0.19, navy, sign * 0.79, 0.84, 0);
  box(0.36, 0.55, 0.37, 0.12, navy, sign * 0.27, 0.49, 0);
  box(0.48, 0.31, 0.67, 0.12, ivory, sign * 0.29, 0.21, 0.09);
}
box(0.25, 0.05, 0.045, 0.02, gold, 0, 1.99, 0.573);
box(0.13, 0.45, 0.12, 0.04, navy, 0, 2.8, 0);
ball(0.145, gold, 0, 3.02, 0).name = "Beacon";
box(1.03, 0.83, 0.74, 0.2, ivory, 0, 1.16, 0);
box(0.68, 0.37, 0.08, 0.04, navy, 0, 1.17, 0.368);
for (let i = 0; i < 4; i++)
  box(
    0.1,
    0.19,
    0.04,
    0.02,
    i === 3 ? gold : teal,
    (i - 1.5) * 0.14,
    1.17,
    0.41,
  );
box(0.73, 0.63, 0.22, 0.1, teal, 0, 1.2, -0.39);
mesh(new T.CylinderGeometry(1.1, 1.15, 0.11, 64), teal, 0, 0, 0);
mkdirSync("scratch", { recursive: true });
const glb = await new GLTFExporter().parseAsync(scene, { binary: true });
writeFileSync("scratch/rover.glb", Buffer.from(glb));
const clips = ["Pulse", "Sweep"].map(
  (name, i) =>
    new T.AnimationClip(name, 2, [
      new T.VectorKeyframeTrack(
        i ? "Beacon.position" : "Beacon.scale",
        [0, 1, 2],
        i
          ? [-0.28, 3.02, 0, 0.28, 3.02, 0, -0.28, 3.02, 0]
          : [1, 1, 1, 1.7, 1.7, 1.7, 1, 1, 1],
      ),
    ]),
);
const animated = await new GLTFExporter().parseAsync(scene, {
  binary: true,
  animations: clips,
});
writeFileSync("scratch/motion.glb", Buffer.from(animated));
const buffer = Buffer.from(glb),
  len = buffer.readUInt32LE(12);
const json = JSON.parse(buffer.subarray(20, 20 + len));
const bones = {};
function bone(name, parent, translation) {
  const node = json.nodes.push({ name, translation }) - 1;
  bones[name] = { node };
  if (parent) (json.nodes[bones[parent].node].children ??= []).push(node);
  else json.scenes[0].nodes.push(node);
}
bone("hips", null, [0, 0.8, 0]);
bone("spine", "hips", [0, 0.4, 0]);
bone("head", "spine", [0, 0.95, 0]);
for (const [side, k] of [
  ["left", 1],
  ["right", -1],
]) {
  bone(side + "UpperLeg", "hips", [k * 0.27, 0, 0]);
  bone(side + "LowerLeg", side + "UpperLeg", [0, -0.37, 0]);
  bone(side + "Foot", side + "LowerLeg", [0, -0.26, 0.1]);
  bone(side + "UpperArm", "spine", [k * 0.5, 0.2, 0]);
  bone(side + "LowerArm", side + "UpperArm", [k * 0.3, 0, 0]);
  bone(side + "Hand", side + "LowerArm", [k * 0.3, 0, 0]);
}
json.extensionsUsed = [...(json.extensionsUsed ?? []), "VRMC_vrm"];
json.extensions = {
  ...json.extensions,
  VRMC_vrm: {
    specVersion: "1.0",
    meta: {
      name: "Rover fixture",
      authors: ["tern-atelier-mcp"],
      licenseUrl: "https://vrm.dev/licenses/1.0/",
    },
    humanoid: { humanBones: bones },
    expressions: {
      preset: {
        blink: {
          morphTargetBinds: ["LeftEye", "RightEye"].map((name) => ({
            node: json.nodes.findIndex((n) => n.name === name),
            index: 0,
            weight: 1,
          })),
        },
      },
    },
  },
};
let chunk = Buffer.from(JSON.stringify(json));
chunk = Buffer.concat([chunk, Buffer.alloc((4 - (chunk.length % 4)) % 4, 32)]);
const vrm = Buffer.concat([
  buffer.subarray(0, 20),
  chunk,
  buffer.subarray(20 + len),
]);
vrm.writeUInt32LE(vrm.length, 8);
vrm.writeUInt32LE(chunk.length, 12);
writeFileSync("scratch/rover.vrm", vrm);
