import * as THREE from 'three';
import {
  addCylinder,
  addMesh,
  addParticles,
  addSphere,
  createEnvironment,
  randomSource,
  standard,
  basic,
  TAU,
} from './primitives.js';

/** Procedural underwater destination: reef, fish, bubbles, surface and light shafts. */
export function createOceanEnvironment() {
  const group = new THREE.Group();
  const sand = standard(0x6c7668, { roughness: 1 });
  const rock = standard(0x244c50, { roughness: 0.95 });
  const coralMaterials = [standard(0xe07568), standard(0xd9a15b), standard(0x7f68a8)];

  addMesh(group, new THREE.PlaneGeometry(70, 70, 24, 24), sand, [0, -3.2, 0], [-Math.PI / 2, 0, 0]);
  const surface = addMesh(
    group,
    new THREE.PlaneGeometry(70, 70),
    standard(0x2a8c9b, { transparent: true, opacity: 0.22, side: THREE.DoubleSide, roughness: 0.2 }),
    [0, 8, 0],
    [Math.PI / 2, 0, 0],
  );

  const random = randomSource(91);
  for (let i = 0; i < 24; i += 1) {
    const x = (random() - 0.5) * 28;
    const z = (random() - 0.5) * 24;
    addSphere(group, 0.5 + random() * 1.2, [x, -3, z], rock, [1.4, 0.55, 1]);
  }

  for (let cluster = 0; cluster < 15; cluster += 1) {
    const coral = new THREE.Group();
    const material = coralMaterials[cluster % coralMaterials.length];
    const x = (random() - 0.5) * 22;
    const z = (random() - 0.5) * 18;
    coral.position.set(x, -2.8, z);
    for (let branch = 0; branch < 5; branch += 1) {
      const height = 0.6 + random() * 1.5;
      const stem = addCylinder(
        coral,
        [0.07, 0.18],
        height,
        [(branch - 2) * 0.2, height / 2, (random() - 0.5) * 0.3],
        material,
        [0, 0, (branch - 2) * 0.13],
        8,
      );
      stem.scale.x = 0.8 + random() * 0.4;
      addSphere(coral, 0.13, [stem.position.x, height, stem.position.z], material);
    }
    group.add(coral);
  }

  // Soft additive cones suggest volumetric shafts without an expensive post-processing pass.
  const rayMaterial = basic(0x8ee9df, {
    transparent: true,
    opacity: 0.045,
    side: THREE.DoubleSide,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
  });
  const rays = [];
  for (let i = 0; i < 6; i += 1) {
    const ray = addMesh(
      group,
      new THREE.ConeGeometry(1.3 + i * 0.12, 15, 20, 1, true),
      rayMaterial,
      [-8 + i * 3.1, 3.5, -5 - (i % 2) * 3],
      [0, 0, 0.12],
    );
    rays.push(ray);
  }

  const fish = [];
  const bodyGeometry = new THREE.SphereGeometry(0.38, 16, 10);
  const tailGeometry = new THREE.ConeGeometry(0.32, 0.62, 3);
  const fishMaterials = [standard(0xd5b35f), standard(0x68b8bd), standard(0x8798cf)];
  for (let i = 0; i < 16; i += 1) {
    const swimmer = new THREE.Group();
    swimmer.name = 'Fish';
    const material = fishMaterials[i % fishMaterials.length];
    addMesh(swimmer, bodyGeometry, material, [0, 0, 0]).scale.set(1.45, 0.62, 0.52);
    addMesh(swimmer, tailGeometry, material, [-0.72, 0, 0], [0, 0, -Math.PI / 2]);
    addSphere(swimmer, 0.045, [0.42, 0.12, 0.19], basic(0x061016));
    const direction = i % 2 ? 1 : -1;
    swimmer.position.set((random() - 0.5) * 24, -1 + random() * 6, -7 + random() * 13);
    swimmer.rotation.y = direction < 0 ? Math.PI : 0;
    swimmer.userData = { direction, speed: 0.35 + random() * 0.4, baseY: swimmer.position.y, phase: random() * TAU };
    group.add(swimmer);
    fish.push(swimmer);
  }

  const bubbles = addParticles(group, {
    count: 150,
    bounds: [[-15, -3, -12], [15, 7, 10]],
    color: 0xa9f4ef,
    size: 0.055,
    opacity: 0.55,
    seed: 45,
  });

  group.add(new THREE.HemisphereLight(0x78c9d0, 0x09252a, 1.8));
  const sunlight = new THREE.DirectionalLight(0xc4fff1, 2.2);
  sunlight.position.set(-4, 10, 3);
  group.add(sunlight);

  return createEnvironment({
    id: 'ocean',
    group,
    camera: [0, 1.5, 14],
    target: [0, 0.5, -2],
    minDistance: 4,
    maxDistance: 27,
    background: 0x052733,
    fog: new THREE.FogExp2(0x073b48, 0.035),
    autoRotateSpeed: 0.1,
    update(delta, elapsed) {
      surface.position.y = 8 + Math.sin(elapsed * 0.4) * 0.08;
      rays.forEach((ray, index) => { ray.rotation.z = 0.12 + Math.sin(elapsed * 0.18 + index) * 0.045; });
      fish.forEach((swimmer) => {
        swimmer.position.x += swimmer.userData.direction * swimmer.userData.speed * delta;
        if (swimmer.position.x > 15) swimmer.position.x = -15;
        if (swimmer.position.x < -15) swimmer.position.x = 15;
        swimmer.position.y = swimmer.userData.baseY + Math.sin(elapsed * 1.2 + swimmer.userData.phase) * 0.18;
      });
      for (let i = 0; i < bubbles.positions.length; i += 3) {
        bubbles.positions[i + 1] += delta * (0.18 + (i % 9) * 0.025);
        if (bubbles.positions[i + 1] > 7.5) bubbles.positions[i + 1] = -3;
      }
      bubbles.points.geometry.attributes.position.needsUpdate = true;
    },
  });
}
