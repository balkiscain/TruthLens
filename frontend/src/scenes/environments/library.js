import * as THREE from 'three';
import {
  addBox,
  addCylinder,
  addMesh,
  addParticles,
  createEnvironment,
  randomSource,
  standard,
} from './primitives.js';

/** A warm architectural library with instanced books and an animated open book. */
export function createLibraryEnvironment() {
  const group = new THREE.Group();
  const walnut = standard(0x35231a, { roughness: 0.88 });
  const darkWood = standard(0x1e1511, { roughness: 0.9 });
  const stone = standard(0x6f6252, { roughness: 0.96 });
  const brass = standard(0xb58a4a, { metalness: 0.55, roughness: 0.35 });
  const paper = standard(0xd8c9a6, { side: THREE.DoubleSide });

  addBox(group, [24, 0.25, 30], [0, -0.15, 0], darkWood);
  addBox(group, [24, 11, 0.4], [0, 5.4, -10], stone);
  addBox(group, [0.4, 11, 30], [-10, 5.4, 0], stone);
  addBox(group, [0.4, 11, 30], [10, 5.4, 0], stone);

  // Repeated shelving uses shared geometry/materials; hundreds of books use four draw calls.
  const shelfPositions = [];
  for (const x of [-7.4, 7.4]) {
    for (const z of [-6.8, -1.8, 3.2]) shelfPositions.push([x, z, x < 0 ? Math.PI / 2 : -Math.PI / 2]);
  }
  shelfPositions.push([-3.8, -8.8, 0], [3.8, -8.8, 0]);
  for (const [x, z, rotation] of shelfPositions) {
    const shelf = new THREE.Group();
    shelf.position.set(x, 0, z);
    shelf.rotation.y = rotation;
    addBox(shelf, [5.8, 0.22, 1.15], [0, 0.25, 0], walnut);
    addBox(shelf, [5.8, 0.22, 1.15], [0, 7.6, 0], walnut);
    addBox(shelf, [0.22, 7.6, 1.15], [-2.85, 3.8, 0], walnut);
    addBox(shelf, [0.22, 7.6, 1.15], [2.85, 3.8, 0], walnut);
    for (let level = 1; level < 5; level += 1) {
      addBox(shelf, [5.8, 0.13, 1.05], [0, 0.4 + level * 1.43, 0], walnut);
    }
    group.add(shelf);
  }

  const random = randomSource(123);
  const bookColors = [0x6f3131, 0x294b4c, 0x8a6736, 0x3c385f];
  const matrix = new THREE.Matrix4();
  const position = new THREE.Vector3();
  const quaternion = new THREE.Quaternion();
  const scale = new THREE.Vector3();
  for (let colorIndex = 0; colorIndex < bookColors.length; colorIndex += 1) {
    const books = new THREE.InstancedMesh(
      new THREE.BoxGeometry(0.22, 1, 0.72),
      standard(bookColors[colorIndex], { roughness: 0.82 }),
      72,
    );
    let instance = 0;
    for (const [shelfX, shelfZ, rotation] of shelfPositions) {
      for (let level = 0; level < 5; level += 1) {
        for (let slot = colorIndex; slot < 18 && instance < 72; slot += 4) {
          const localX = -2.45 + slot * 0.285;
          const local = new THREE.Vector3(localX, 0.94 + level * 1.43, 0);
          local.applyAxisAngle(new THREE.Vector3(0, 1, 0), rotation);
          position.set(shelfX + local.x, local.y, shelfZ + local.z);
          quaternion.setFromAxisAngle(new THREE.Vector3(0, 1, 0), rotation + (random() - 0.5) * 0.06);
          scale.set(0.85 + random() * 0.35, 0.8 + random() * 0.4, 1);
          matrix.compose(position, quaternion, scale);
          books.setMatrixAt(instance, matrix);
          instance += 1;
        }
      }
    }
    books.count = instance;
    books.instanceMatrix.needsUpdate = true;
    group.add(books);
  }

  for (const x of [-8.8, 8.8]) {
    for (const z of [-8, 0, 8]) {
      addCylinder(group, [0.4, 0.48], 9.8, [x, 4.9, z], stone, undefined, 16);
      addBox(group, [1.1, 0.25, 1.1], [x, 9.6, z], brass);
    }
  }

  // Reading table and an open volume in the foreground.
  addBox(group, [5.4, 0.25, 3.2], [0, 1.2, 2.5], walnut);
  for (const x of [-2.2, 2.2]) {
    for (const z of [1.4, 3.6]) addBox(group, [0.25, 1.2, 0.25], [x, 0.6, z], walnut);
  }
  const book = new THREE.Group();
  book.position.set(0, 1.38, 2.2);
  addBox(book, [1.05, 0.07, 1.55], [-0.55, 0, 0], standard(0x304f4a));
  addBox(book, [1.05, 0.07, 1.55], [0.55, 0, 0], standard(0x304f4a));
  addBox(book, [0.98, 0.055, 1.45], [-0.52, 0.07, 0], paper);
  addBox(book, [0.98, 0.055, 1.45], [0.52, 0.07, 0], paper);
  const pagePivot = new THREE.Group();
  pagePivot.name = 'Turning page';
  pagePivot.position.y = 0.12;
  const pageGeometry = new THREE.BoxGeometry(0.96, 0.012, 1.42);
  pageGeometry.translate(0.48, 0, 0);
  addMesh(pagePivot, pageGeometry, paper);
  book.add(pagePivot);
  group.add(book);

  const lamp = new THREE.PointLight(0xffc777, 28, 16, 2);
  lamp.position.set(0, 5, 2.5);
  group.add(lamp);
  group.add(new THREE.HemisphereLight(0xd8b989, 0x130d0a, 1.2));
  const rim = new THREE.DirectionalLight(0xffd8a0, 2.2);
  rim.position.set(-4, 9, 4);
  group.add(rim);

  const dust = addParticles(group, {
    count: 120,
    bounds: [[-8, 0.4, -8], [8, 8, 8]],
    color: 0xf5d49a,
    size: 0.035,
    opacity: 0.45,
    seed: 14,
  });

  return createEnvironment({
    id: 'library',
    group,
    camera: [0, 3.4, 12],
    target: [0, 2.2, 0],
    minDistance: 3,
    maxDistance: 24,
    background: 0x120d0a,
    fog: new THREE.FogExp2(0x1a110c, 0.025),
    autoRotateSpeed: 0.12,
    update(delta, elapsed) {
      // One page turns every five seconds; smoothstep avoids a mechanical linear flip.
      const phase = (elapsed % 5) / 5;
      const turn = phase < 0.72 ? 0 : Math.min(1, (phase - 0.72) / 0.28);
      const eased = turn * turn * (3 - 2 * turn);
      pagePivot.rotation.z = eased * Math.PI;
      dust.points.rotation.y += delta * 0.008;
      lamp.intensity = 27 + Math.sin(elapsed * 1.7) * 1.2;
    },
  });
}
