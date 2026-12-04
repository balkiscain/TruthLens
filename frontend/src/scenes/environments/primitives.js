import * as THREE from 'three';

export const TAU = Math.PI * 2;

/** Deterministic randomness keeps screenshots and tests reproducible. */
export function randomSource(seed = 17) {
  let value = seed >>> 0;
  return () => {
    value = (value * 1664525 + 1013904223) >>> 0;
    return value / 4294967296;
  };
}

export function standard(color, options = {}) {
  return new THREE.MeshStandardMaterial({ color, roughness: 0.72, metalness: 0.08, ...options });
}

export function basic(color, options = {}) {
  return new THREE.MeshBasicMaterial({ color, ...options });
}

export function addMesh(group, geometry, material, position = [0, 0, 0], rotation) {
  const mesh = new THREE.Mesh(geometry, material);
  mesh.position.set(...position);
  if (rotation) mesh.rotation.set(...rotation);
  group.add(mesh);
  return mesh;
}

export function addBox(group, size, position, material, rotation) {
  return addMesh(group, new THREE.BoxGeometry(...size), material, position, rotation);
}

export function addSphere(group, radius, position, material, scale) {
  const mesh = addMesh(group, new THREE.SphereGeometry(radius, 24, 16), material, position);
  if (scale) mesh.scale.set(...scale);
  return mesh;
}

export function addCylinder(group, radii, height, position, material, rotation, segments = 24) {
  return addMesh(
    group,
    new THREE.CylinderGeometry(radii[0], radii[1], height, segments),
    material,
    position,
    rotation,
  );
}

export function addLine(group, start, end, material) {
  const geometry = new THREE.BufferGeometry().setFromPoints([
    new THREE.Vector3(...start),
    new THREE.Vector3(...end),
  ]);
  const line = new THREE.Line(geometry, material);
  group.add(line);
  return line;
}

export function addOrbit(group, radius, color, opacity = 0.25, segments = 96) {
  const points = [];
  for (let i = 0; i <= segments; i += 1) {
    const angle = (i / segments) * TAU;
    points.push(new THREE.Vector3(Math.cos(angle) * radius, 0, Math.sin(angle) * radius));
  }
  const line = new THREE.Line(
    new THREE.BufferGeometry().setFromPoints(points),
    new THREE.LineBasicMaterial({ color, transparent: true, opacity }),
  );
  group.add(line);
  return line;
}

/** Bounded, lightweight point cloud. The caller owns animation of the returned positions. */
export function addParticles(group, { count, bounds, color = 0xffffff, size = 0.05, opacity = 0.5, seed = 17 }) {
  const random = randomSource(seed);
  const positions = new Float32Array(count * 3);
  for (let i = 0; i < count; i += 1) {
    positions[i * 3] = bounds[0][0] + random() * (bounds[1][0] - bounds[0][0]);
    positions[i * 3 + 1] = bounds[0][1] + random() * (bounds[1][1] - bounds[0][1]);
    positions[i * 3 + 2] = bounds[0][2] + random() * (bounds[1][2] - bounds[0][2]);
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  const material = new THREE.PointsMaterial({
    color,
    size,
    transparent: true,
    opacity,
    depthWrite: false,
    sizeAttenuation: true,
  });
  const points = new THREE.Points(geometry, material);
  group.add(points);
  return { points, positions, random };
}

/**
 * Common environment contract. Each factory supplies one detached Group; the shared
 * runtime owns when it enters/leaves the Scene. Geometry and materials are disposed once.
 */
export function createEnvironment({
  id,
  group,
  camera = [0, 3, 12],
  target = [0, 1, 0],
  minDistance = 3,
  maxDistance = 35,
  background = 0x070b12,
  fog = null,
  starfield = false,
  autoRotateSpeed = 0.18,
  update = () => {},
}) {
  let disposed = false;
  group.name = id;
  return {
    id,
    group,
    camera: new THREE.Vector3(...camera),
    target: new THREE.Vector3(...target),
    minDistance,
    maxDistance,
    background: new THREE.Color(background),
    fog,
    starfield,
    autoRotateSpeed,
    update,
    dispose() {
      if (disposed) return;
      disposed = true;
      const geometries = new Set();
      const materials = new Set();
      group.traverse((object) => {
        if (object.geometry) geometries.add(object.geometry);
        if (object.material) {
          for (const material of Array.isArray(object.material) ? object.material : [object.material]) {
            materials.add(material);
          }
        }
      });
      geometries.forEach((geometry) => geometry.dispose());
      // Maps can be shared with the original Earth; its owner disposes them.
      materials.forEach((material) => material.dispose());
      group.clear();
    },
  };
}
