import * as THREE from 'three';
import {
  addMesh,
  addOrbit,
  addParticles,
  addSphere,
  createEnvironment,
  randomSource,
  standard,
  basic,
} from './primitives.js';

const PLANETS = [
  { name: 'Mercury', radius: 0.32, orbit: 5, color: 0x9c9387, speed: 0.24 },
  { name: 'Venus', radius: 0.62, orbit: 7, color: 0xd7aa67, speed: 0.18 },
  { name: 'Earth', radius: 0.67, orbit: 9.4, color: 0x3979a8, speed: 0.14 },
  { name: 'Mars', radius: 0.46, orbit: 11.7, color: 0xb65f43, speed: 0.11 },
  { name: 'Jupiter', radius: 1.65, orbit: 16, color: 0xc49b78, speed: 0.072 },
  { name: 'Saturn', radius: 1.4, orbit: 20.5, color: 0xd6bd86, speed: 0.052 },
  { name: 'Uranus', radius: 0.92, orbit: 24.5, color: 0x83c6cc, speed: 0.037 },
  { name: 'Neptune', radius: 0.88, orbit: 28, color: 0x4469b1, speed: 0.028 },
];

/** A real 3D, deliberately compressed solar system. Sizes/distances are not to scale. */
export function createSolarSystemEnvironment({ earthTexture = null } = {}) {
  const group = new THREE.Group();
  const sun = addSphere(group, 2.7, [0, 0, 0], basic(0xffc766));
  sun.name = 'Sun';
  const corona = addSphere(
    group,
    3.25,
    [0, 0, 0],
    basic(0xffb34d, { transparent: true, opacity: 0.1, side: THREE.BackSide, depthWrite: false }),
  );
  const sunlight = new THREE.PointLight(0xffe0ae, 950, 150, 1.7);
  group.add(sunlight, new THREE.AmbientLight(0x8290aa, 0.62));

  const planets = [];
  PLANETS.forEach((definition, index) => {
    addOrbit(group, definition.orbit, 0x8fa8c8, 0.17, 128);
    const pivot = new THREE.Group();
    pivot.rotation.y = index * 0.79;
    const options = { roughness: 0.82, metalness: 0 };
    if (definition.name === 'Earth' && earthTexture) options.map = earthTexture;
    const planet = addSphere(pivot, definition.radius, [definition.orbit, 0, 0], standard(definition.color, options));
    planet.name = definition.name;
    planet.rotation.z = definition.name === 'Uranus' ? 1.45 : 0.15;

    if (definition.name === 'Saturn') {
      const rings = addMesh(
        planet,
        new THREE.RingGeometry(definition.radius * 1.35, definition.radius * 2.05, 64),
        basic(0xcdbb96, { transparent: true, opacity: 0.7, side: THREE.DoubleSide }),
        [0, 0, 0],
        [Math.PI / 2.35, 0, 0],
      );
      rings.name = 'Saturn rings';
    }
    if (definition.name === 'Jupiter') {
      // A subtle equatorial band gives the largest planet a recognizable surface rhythm.
      addMesh(
        planet,
        new THREE.TorusGeometry(definition.radius * 0.93, 0.055, 6, 48),
        standard(0x8f6858),
        [0, 0, 0],
        [Math.PI / 2, 0, 0],
      );
    }
    group.add(pivot);
    planets.push({ pivot, planet, speed: definition.speed });
  });

  // One instanced draw call for the asteroid belt.
  const random = randomSource(208);
  const asteroids = new THREE.InstancedMesh(
    new THREE.DodecahedronGeometry(0.04, 0),
    standard(0x8d867c, { transparent: true, opacity: 0.48 }),
    120,
  );
  const matrix = new THREE.Matrix4();
  const position = new THREE.Vector3();
  const rotation = new THREE.Quaternion();
  const scale = new THREE.Vector3();
  for (let i = 0; i < 120; i += 1) {
    const angle = random() * Math.PI * 2;
    const radius = 13.1 + random() * 1.25;
    position.set(Math.cos(angle) * radius, (random() - 0.5) * 0.55, Math.sin(angle) * radius);
    rotation.setFromEuler(new THREE.Euler(random() * 3, random() * 3, random() * 3));
    const size = 0.5 + random() * 1.5;
    scale.set(size, size, size);
    matrix.compose(position, rotation, scale);
    asteroids.setMatrixAt(i, matrix);
  }
  group.add(asteroids);

  const nebulaA = addParticles(group, {
    count: 90,
    bounds: [[-65, -20, -65], [65, 35, 65]],
    color: 0xa78bfa,
    size: 0.32,
    opacity: 0.12,
    seed: 31,
  });
  const nebulaB = addParticles(group, {
    count: 70,
    bounds: [[-55, -30, -55], [55, 25, 55]],
    color: 0x5eead4,
    size: 0.24,
    opacity: 0.1,
    seed: 32,
  });

  return createEnvironment({
    id: 'solar_system',
    group,
    camera: [0, 43, 52],
    target: [0, 0, 0],
    minDistance: 12,
    maxDistance: 115,
    background: 0x03050c,
    starfield: true,
    autoRotateSpeed: 0.09,
    update(delta, elapsed) {
      planets.forEach(({ pivot, planet, speed }) => {
        pivot.rotation.y += delta * speed;
        planet.rotation.y += delta * (0.12 + speed);
      });
      asteroids.rotation.y += delta * 0.018;
      corona.scale.setScalar(1 + Math.sin(elapsed * 0.8) * 0.025);
      nebulaA.points.rotation.y += delta * 0.0015;
      nebulaB.points.rotation.y -= delta * 0.001;
    },
  });
}
