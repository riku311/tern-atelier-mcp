import * as T from "three";

// Use the posed triangle normal, including morphs and skinning. The geometry's
// vertex normals can still describe the bind pose when a mesh is animated.
export function pick(model, camera, mark) {
  const { type, points } = mark;
  const end = points.at(-1);
  const sample =
    type === "arrow"
      ? end
      : type === "rect"
        ? points[0].map((v, i) => (v + end[i]) / 2)
        : points[Math.floor(points.length / 2)];
  const ray = new T.Raycaster();
  camera.updateMatrixWorld();
  model.updateMatrixWorld(true);
  ray.setFromCamera(
    new T.Vector2(2 * sample[0] - 1, 1 - 2 * sample[1]),
    camera,
  );
  const meshes = [];
  model.traverseVisible((obj) => {
    if (!obj.isMesh) return;
    if (obj.isSkinnedMesh) {
      obj.computeBoundingSphere();
      if (obj.boundingBox) obj.computeBoundingBox();
    }
    meshes.push(obj);
  });
  for (const hit of ray.intersectObjects(meshes, false)) {
    const { object, point, face, instanceId } = hit;
    if (!face) continue;
    const depth = -point.clone().applyMatrix4(camera.matrixWorldInverse).z;
    if (depth < camera.near || depth > camera.far) continue;
    const material = Array.isArray(object.material)
      ? object.material[face.materialIndex]
      : object.material;
    if (!material?.visible || (material.transparent && material.opacity === 0))
      continue;
    const world = object.matrixWorld.clone();
    if (instanceId != null) {
      const instance = new T.Matrix4();
      object.getMatrixAt(instanceId, instance);
      world.multiply(instance);
    }
    const path = [];
    for (let node = object; node && node !== model.parent; node = node.parent)
      path.unshift(node.name || node.type);
    return {
      sample,
      mesh: object.name || null,
      material: material.name || null,
      nodePath: path.join("/"),
      objectId: object.uuid,
      instanceId: instanceId ?? null,
      faceIndex: hit.faceIndex,
      uv: hit.uv?.toArray() ?? null,
      worldPosition: point.toArray(),
      normal: face.normal
        .clone()
        .applyNormalMatrix(new T.Matrix3().getNormalMatrix(world))
        .toArray(),
      localPosition: point.clone().applyMatrix4(world.invert()).toArray(),
    };
  }
  return null;
}
