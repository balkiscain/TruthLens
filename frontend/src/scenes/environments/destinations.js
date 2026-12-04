import * as THREE from 'three';
import {
  addBox,
  addCylinder,
  addLine,
  addMesh,
  addOrbit,
  addParticles,
  addSphere,
  basic,
  createEnvironment,
  randomSource,
  standard,
  TAU,
} from './primitives.js';

function room(group, wallColor, floorColor, size = 28) {
  addMesh(group, new THREE.PlaneGeometry(size, size), standard(floorColor), [0, 0, 0], [-Math.PI / 2, 0, 0]);
  addBox(group, [size, 10, 0.3], [0, 5, -size / 2], standard(wallColor));
  group.add(new THREE.HemisphereLight(0xc5d4e8, 0x15110e, 1.25));
  const key = new THREE.DirectionalLight(0xffe2bd, 2.2);
  key.position.set(5, 9, 6);
  group.add(key);
}

function historicalExpedition() {
  const group = new THREE.Group();
  const limestone = standard(0x9a8464, { roughness: 1 });
  const sand = standard(0x8e7653, { roughness: 1 });
  addMesh(group, new THREE.PlaneGeometry(70, 70), sand, [0, -0.1, 0], [-Math.PI / 2, 0, 0]);
  for (const x of [-7, -3.5, 3.5, 7]) {
    for (const z of [-5, 1]) {
      const height = 2.8 + ((Math.abs(x) + z + 8) % 4);
      addCylinder(group, [0.42, 0.54], height, [x, height / 2, z], limestone, undefined, 12);
      addBox(group, [1.25, 0.28, 1.25], [x, height, z], limestone);
    }
  }
  // Broken colonnade, a central arch and scattered stone blocks create real parallax.
  for (const x of [-2.2, 2.2]) addBox(group, [1.15, 6.5, 1.4], [x, 3.25, -8], limestone);
  addBox(group, [5.6, 1.1, 1.5], [0, 6.3, -8], limestone);
  addBox(group, [2.8, 0.65, 1.1], [-5, 0.35, 4], limestone, [0.1, 0.35, 0.2]);
  addBox(group, [1.4, 1.1, 2.5], [4.5, 0.55, 4.5], limestone, [0, -0.45, 0.1]);
  addCylinder(group, [0.48, 0.48], 5.2, [-4, 0.6, 5], limestone, [0, 0, Math.PI / 2], 12);
  const dust = addParticles(group, {
    count: 130, bounds: [[-15, 0, -14], [15, 9, 12]], color: 0xe3c48f, size: 0.04, opacity: 0.4,
  });
  group.add(new THREE.HemisphereLight(0xe3c59c, 0x35291e, 1.7));
  const sun = new THREE.DirectionalLight(0xffd39a, 3.2);
  sun.position.set(-8, 12, 4);
  group.add(sun);
  return createEnvironment({
    id: 'historical_expedition', group, camera: [0, 4, 16], target: [0, 2.8, -3],
    minDistance: 4, maxDistance: 30, background: 0x2b2119, fog: new THREE.FogExp2(0x4b3825, 0.018),
    update(delta) { dust.points.rotation.y += delta * 0.006; },
  });
}

function spaceExploration({ earthTexture }) {
  const group = new THREE.Group();
  const metal = standard(0x9ba8b4, { metalness: 0.72, roughness: 0.3 });
  const panel = standard(0x244b83, { metalness: 0.5, roughness: 0.3 });
  addSphere(group, 6, [-13, -7, -20], standard(0x3979a8, earthTexture ? { map: earthTexture } : {}));
  const station = new THREE.Group();
  addCylinder(station, [0.7, 0.7], 5.5, [0, 0, 0], metal, [0, 0, Math.PI / 2]);
  addCylinder(station, [1.1, 1.1], 1.6, [0, 0, 0], metal, [Math.PI / 2, 0, 0]);
  for (const x of [-4.5, 4.5]) {
    addBox(station, [4.8, 0.09, 2.1], [x, 0, 0], panel);
    for (let strip = -1; strip <= 1; strip += 1) addBox(station, [4.8, 0.11, 0.035], [x, 0.06, strip * 0.65], metal);
  }
  addSphere(station, 0.75, [2.8, 0, 0], metal);
  group.add(station);
  const orbit = addOrbit(group, 10, 0x5eead4, 0.2);
  orbit.rotation.x = 0.4;

  const rocket = new THREE.Group();
  rocket.position.set(7, -5, 1);
  addCylinder(rocket, [0.38, 0.45], 2.6, [0, 0, 0], metal);
  addMesh(rocket, new THREE.ConeGeometry(0.39, 1.1, 24), standard(0xd9dfe5), [0, 1.8, 0]);
  const flame = addMesh(
    rocket,
    new THREE.ConeGeometry(0.34, 1.8, 16),
    basic(0xffa43b, { transparent: true, opacity: 0.75 }),
    [0, -2.1, 0],
    [0, 0, Math.PI],
  );
  group.add(rocket);
  group.add(new THREE.AmbientLight(0x8fa8c8, 0.6));
  const sun = new THREE.DirectionalLight(0xfff0d5, 3);
  sun.position.set(6, 8, 10);
  group.add(sun);
  return createEnvironment({
    id: 'space', group, camera: [0, 4, 18], target: [0, 0, 0], minDistance: 5, maxDistance: 42,
    background: 0x030711, starfield: true, autoRotateSpeed: 0.13,
    update(delta, elapsed) {
      station.rotation.y += delta * 0.12;
      station.rotation.z = Math.sin(elapsed * 0.12) * 0.15;
      rocket.position.y = -5 + Math.min(11, elapsed * 0.65);
      flame.scale.y = 0.8 + Math.sin(elapsed * 19) * 0.2;
    },
  });
}

function observatory() {
  const group = new THREE.Group();
  const stone = standard(0x3b424c);
  const metal = standard(0x71818e, { metalness: 0.65, roughness: 0.35 });
  addMesh(group, new THREE.PlaneGeometry(60, 60), standard(0x101b20), [0, 0, 0], [-Math.PI / 2, 0, 0]);
  addCylinder(group, [3.4, 3.6], 2.4, [0, 1.2, 0], stone, undefined, 40);
  addMesh(group, new THREE.SphereGeometry(3.4, 40, 20, 0, TAU, 0, Math.PI / 2), metal, [0, 2.4, 0]);
  addBox(group, [0.45, 2.8, 3.5], [0, 4.1, 1.5], basic(0x080d14), [0.45, 0, 0]);
  const telescope = new THREE.Group();
  telescope.position.set(0, 4.1, 0.5);
  addCylinder(telescope, [0.38, 0.5], 4.6, [0, 0, 0], metal, [Math.PI / 2, 0, 0]);
  addCylinder(telescope, [0.54, 0.54], 0.25, [0, 0, 2.25], basic(0x5eead4), [Math.PI / 2, 0, 0]);
  telescope.rotation.x = -0.42;
  group.add(telescope);

  const constellation = new THREE.Group();
  const points = [[-7, 9, -15], [-4, 12, -16], [-1, 10, -15], [2, 13, -17], [5, 11, -16], [7, 14, -18]];
  const starMaterial = basic(0xd9f8ff);
  points.forEach((point, index) => {
    addSphere(constellation, 0.12, point, starMaterial);
    if (index > 0) addLine(constellation, points[index - 1], point, new THREE.LineBasicMaterial({ color: 0x7799bb, transparent: true, opacity: 0.45 }));
  });
  group.add(constellation);
  group.add(new THREE.HemisphereLight(0x637ea5, 0x080b10, 0.8));
  const lamp = new THREE.PointLight(0x8edbd8, 15, 15);
  lamp.position.set(0, 5, 3);
  group.add(lamp);
  return createEnvironment({
    id: 'observatory', group, camera: [0, 5.5, 15], target: [0, 5, -3], minDistance: 5, maxDistance: 30,
    background: 0x030814, starfield: true, autoRotateSpeed: 0.08,
    update(delta, elapsed) {
      telescope.rotation.y = Math.sin(elapsed * 0.12) * 0.35;
      telescope.rotation.x = -0.42 + Math.sin(elapsed * 0.09) * 0.08;
      constellation.rotation.y += delta * 0.003;
    },
  });
}

function kitchen() {
  const group = new THREE.Group();
  room(group, 0x42372d, 0x5b4937);
  const cabinet = standard(0x43524b);
  const counter = standard(0xb5a58e, { roughness: 0.4 });
  const steel = standard(0x8f999d, { metalness: 0.75, roughness: 0.25 });
  addBox(group, [12, 2.2, 2.5], [0, 1.1, -5], cabinet);
  addBox(group, [12.4, 0.22, 2.8], [0, 2.25, -5], counter);
  addBox(group, [3.2, 0.08, 2], [-2, 2.39, -5], basic(0x15191b));
  for (const x of [-2.8, -1.2]) for (const z of [-5.5, -4.5]) addCylinder(group, [0.4, 0.4], 0.035, [x, 2.45, z], steel);
  addBox(group, [2.5, 0.12, 1.5], [2.8, 2.4, -5], steel);
  addBox(group, [4.2, 0.18, 2.4], [0, 1.35, 1.5], counter);
  addBox(group, [3.8, 1.3, 2], [0, 0.65, 1.5], cabinet);
  addBox(group, [1.8, 0.08, 1.1], [0, 1.5, 1.5], standard(0xb88a54));

  const pot = new THREE.Group();
  pot.position.set(-2, 2.65, -5);
  addCylinder(pot, [0.65, 0.55], 0.85, [0, 0, 0], steel);
  addCylinder(pot, [0.7, 0.7], 0.08, [0, 0.46, 0], steel);
  group.add(pot);
  const ingredients = new THREE.Group();
  const tomato = standard(0xb94336);
  const greens = standard(0x5b873f);
  for (let i = 0; i < 7; i += 1) {
    addSphere(ingredients, 0.22, [-0.7 + i * 0.24, 1.85, 1.5 + (i % 2) * 0.25], i % 3 ? tomato : greens);
  }
  group.add(ingredients);
  const steam = addParticles(group, {
    count: 45, bounds: [[-2.4, 3, -5.4], [-1.6, 5.8, -4.6]], color: 0xe6edf5, size: 0.07, opacity: 0.25,
  });
  const warm = new THREE.PointLight(0xffbd72, 35, 18);
  warm.position.set(0, 6, 2);
  group.add(warm);
  return createEnvironment({
    id: 'kitchen', group, camera: [0, 5, 13], target: [0, 2, -1], minDistance: 4, maxDistance: 26,
    background: 0x211710, fog: new THREE.FogExp2(0x2b1d13, 0.018), autoRotateSpeed: 0.1,
    update(delta, elapsed) {
      ingredients.children.forEach((item, index) => { item.position.y = 1.8 + Math.sin(elapsed * 1.2 + index) * 0.16; });
      pot.rotation.y += delta * 0.04;
      for (let i = 0; i < steam.positions.length; i += 3) {
        steam.positions[i + 1] += delta * 0.3;
        if (steam.positions[i + 1] > 5.8) steam.positions[i + 1] = 3;
      }
      steam.points.geometry.attributes.position.needsUpdate = true;
    },
  });
}

function laboratory(id) {
  const medical = id === 'medical_lab';
  const group = new THREE.Group();
  room(group, medical ? 0x253d46 : 0x252f3d, 0x293139);
  const bench = standard(0x9ba9ae, { metalness: 0.35 });
  const dark = standard(0x26323b, { metalness: 0.4 });
  addBox(group, [10, 0.3, 3], [0, 1.7, -3], bench);
  addBox(group, [9, 1.7, 2.4], [0, 0.85, -3], dark);

  // Microscope: weighted base, curved arm, stage and optical tube.
  const microscope = new THREE.Group();
  microscope.position.set(-3, 2, -3);
  addCylinder(microscope, [0.8, 0.95], 0.18, [0, 0, 0], dark);
  addBox(microscope, [0.3, 2.1, 0.35], [-0.4, 1, 0], bench, [0, 0, -0.25]);
  addBox(microscope, [1.25, 0.12, 1], [0.15, 0.8, 0], dark);
  addCylinder(microscope, [0.18, 0.25], 1.5, [0.35, 1.65, 0], bench, [0, 0, -0.45]);
  group.add(microscope);

  const molecule = new THREE.Group();
  molecule.position.set(2.5, 4, -2);
  const atomMaterials = [standard(medical ? 0x5eead4 : 0xa78bfa, { emissive: medical ? 0x143d38 : 0x2b204d }), standard(0xd9e5ec)];
  const atoms = [[0, 0, 0], [1.2, 0.5, 0], [-1, 0.8, 0.4], [0.3, 1.5, -0.5], [0.2, -1.1, 0.5]];
  atoms.forEach((point, index) => {
    addSphere(molecule, index ? 0.35 : 0.5, point, atomMaterials[index % 2]);
    if (index) addLine(molecule, atoms[0], point, new THREE.LineBasicMaterial({ color: 0x9fb7c4 }));
  });
  group.add(molecule);

  const liquids = [];
  for (let i = 0; i < 5; i += 1) {
    const liquid = addCylinder(group, [0.18, 0.18], 0.65 + i * 0.08, [-0.8 + i * 0.45, 2.25, -3], standard(i % 2 ? 0x4aa5a0 : 0x7659a6, { transparent: true, opacity: 0.75 }));
    liquids.push(liquid);
    addCylinder(group, [0.22, 0.22], 1.25, [-0.8 + i * 0.45, 2.45, -3], standard(0xc4e1e5, { transparent: true, opacity: 0.18 }));
  }
  if (medical) {
    const cross = standard(0x5eead4, { emissive: 0x153d38 });
    addBox(group, [0.7, 3, 0.25], [0, 5.5, -8], cross);
    addBox(group, [3, 0.7, 0.25], [0, 5.5, -7.98], cross);
  } else {
    const helix = new THREE.Group();
    helix.position.set(-4, 4.5, -5);
    for (let i = 0; i < 18; i += 1) {
      const angle = i * 0.55;
      const y = i * 0.22;
      addSphere(helix, 0.12, [Math.cos(angle) * 0.65, y, Math.sin(angle) * 0.65], atomMaterials[0]);
      addSphere(helix, 0.12, [-Math.cos(angle) * 0.65, y, -Math.sin(angle) * 0.65], atomMaterials[1]);
    }
    group.add(helix);
  }
  const glow = new THREE.PointLight(medical ? 0x5eead4 : 0xa78bfa, 24, 16);
  glow.position.set(2, 5, 1);
  group.add(glow);
  return createEnvironment({
    id, group, camera: [0, 4.5, 14], target: [0, 2.8, -2], minDistance: 4, maxDistance: 27,
    background: medical ? 0x071a20 : 0x0b1020, fog: new THREE.FogExp2(medical ? 0x0b2830 : 0x11182a, 0.02),
    update(delta, elapsed) {
      molecule.rotation.y += delta * 0.35;
      molecule.rotation.x = Math.sin(elapsed * 0.3) * 0.18;
      liquids.forEach((liquid, index) => { liquid.scale.y = 0.9 + Math.sin(elapsed * 1.3 + index) * 0.08; });
    },
  });
}

function digitalWorld(id) {
  const financial = id === 'financial_world';
  const group = new THREE.Group();
  const accent = financial ? 0xf5c068 : 0x5eead4;
  const secondary = financial ? 0xa78bfa : 0x7287ff;
  const grid = new THREE.GridHelper(60, 40, accent, 0x1d3440);
  grid.material.transparent = true;
  grid.material.opacity = 0.28;
  group.add(grid);
  const random = randomSource(financial ? 81 : 82);
  const nodes = [];
  const nodeMaterial = standard(accent, { emissive: new THREE.Color(accent).multiplyScalar(0.25) });
  for (let i = 0; i < 22; i += 1) {
    const point = [(random() - 0.5) * 20, 1 + random() * 7, (random() - 0.5) * 18];
    const node = addSphere(group, 0.18 + random() * 0.18, point, nodeMaterial);
    nodes.push(node);
    if (i > 0) addLine(group, nodes[i - 1].position.toArray(), point, new THREE.LineBasicMaterial({ color: secondary, transparent: true, opacity: 0.32 }));
    if (i > 4 && i % 3 === 0) addLine(group, nodes[i - 4].position.toArray(), point, new THREE.LineBasicMaterial({ color: accent, transparent: true, opacity: 0.18 }));
  }
  const bars = [];
  for (let i = 0; i < 12; i += 1) {
    const height = financial ? 1 + i * 0.35 + Math.sin(i) : 1 + random() * 5;
    const bar = addBox(group, [0.65, height, 0.65], [-5 + i * 0.9, height / 2, -5], standard(i % 2 ? secondary : accent, { transparent: true, opacity: 0.62 }));
    bars.push(bar);
  }
  if (financial) {
    for (let i = 0; i < 8; i += 1) addCylinder(group, [0.65, 0.65], 0.12, [5, 0.2 + i * 0.14, 2], standard(0xd5a84c, { metalness: 0.7 }));
  }
  const packets = nodes.slice(1, 9).map((node, index) => ({
    mesh: addSphere(group, 0.09, [0, 0, 0], basic(0xffffff)),
    from: nodes[index].position,
    to: node.position,
    phase: index / 8,
  }));
  group.add(new THREE.HemisphereLight(0x6b8eb0, 0x071018, 1.1));
  const light = new THREE.PointLight(accent, 30, 25);
  light.position.set(0, 8, 2);
  group.add(light);
  return createEnvironment({
    id, group, camera: [0, 8, 20], target: [0, 3, 0], minDistance: 5, maxDistance: 42,
    background: financial ? 0x100d16 : 0x040d16, fog: new THREE.FogExp2(financial ? 0x161022 : 0x071522, 0.018),
    autoRotateSpeed: 0.18,
    update(delta, elapsed) {
      nodes.forEach((node, index) => node.scale.setScalar(0.85 + Math.sin(elapsed * 1.5 + index) * 0.18));
      bars.forEach((bar, index) => { bar.scale.y = 0.9 + Math.sin(elapsed * 0.55 + index * 0.4) * 0.1; });
      packets.forEach((packet) => {
        const t = (elapsed * 0.22 + packet.phase) % 1;
        packet.mesh.position.lerpVectors(packet.from, packet.to, t);
      });
    },
  });
}

function stadium() {
  const group = new THREE.Group();
  const grassA = standard(0x285f43);
  const grassB = standard(0x316d4c);
  addBox(group, [18, 0.18, 28], [0, 0, 0], grassA);
  for (let i = 0; i < 8; i += 1) addBox(group, [18, 0.02, 3.5], [0, 0.11, -12.25 + i * 3.5], i % 2 ? grassA : grassB);
  const line = basic(0xdde6db);
  addOrbit(group, 2.5, 0xdde6db, 0.9).position.y = 0.15;
  addBox(group, [18, 0.025, 0.08], [0, 0.14, 0], line);
  for (const x of [-12, 12]) {
    for (let tier = 0; tier < 4; tier += 1) addBox(group, [3, 1.1 + tier * 0.7, 32], [x + Math.sign(x) * tier * 1.2, tier * 0.5, 0], standard(tier % 2 ? 0x394554 : 0x4a5565));
  }
  for (const z of [-17, 17]) {
    for (let tier = 0; tier < 4; tier += 1) addBox(group, [24, 1 + tier * 0.7, 3], [0, tier * 0.5, z + Math.sign(z) * tier * 1.1], standard(tier % 2 ? 0x394554 : 0x4a5565));
  }
  const scoreboard = new THREE.Group();
  scoreboard.position.set(0, 8, -20);
  addBox(scoreboard, [8, 3.5, 0.4], [0, 0, 0], basic(0x081019));
  for (let i = 0; i < 5; i += 1) addBox(scoreboard, [0.5 + i * 0.55, 0.18, 0.05], [-2.3 + i * 1.1, 0.6 - i * 0.3, 0.24], basic(i % 2 ? 0xa78bfa : 0x5eead4));
  group.add(scoreboard);
  const ball = addSphere(group, 0.35, [0, 0.4, 0], standard(0xe8e4d9));
  const lights = [];
  for (const x of [-10, 10]) for (const z of [-13, 13]) {
    addCylinder(group, [0.12, 0.18], 10, [x, 5, z], standard(0x6f7b82));
    addBox(group, [2.4, 0.8, 0.5], [x, 10, z], basic(0xe7f1ff));
    const light = new THREE.SpotLight(0xd9ecff, 180, 50, 0.55, 0.5);
    light.position.set(x, 10, z);
    light.target.position.set(0, 0, 0);
    group.add(light, light.target);
    lights.push(light);
  }
  group.add(new THREE.HemisphereLight(0x9ebddb, 0x132219, 1.8));
  return createEnvironment({
    id: 'stadium', group, camera: [0, 12, 25], target: [0, 1, 0], minDistance: 8, maxDistance: 50,
    background: 0x07111d, fog: new THREE.FogExp2(0x0b1725, 0.012), autoRotateSpeed: 0.12,
    update(delta, elapsed) {
      const t = (elapsed % 5) / 5;
      ball.position.set(-6 + t * 12, 0.4 + Math.sin(t * Math.PI) * 5, Math.sin(t * TAU) * 2);
      ball.rotation.x += delta * 3;
      scoreboard.rotation.y = Math.sin(elapsed * 0.2) * 0.03;
    },
  });
}

function artStudio() {
  const group = new THREE.Group();
  room(group, 0x403833, 0x544336);
  const wood = standard(0x8a6543);
  const frame = standard(0xb8945f, { metalness: 0.25 });
  const colors = [0x5eead4, 0xa78bfa, 0xe68b6d, 0xe0bd68];
  for (let i = 0; i < 3; i += 1) {
    const easel = new THREE.Group();
    easel.position.set(-5 + i * 5, 0, -3 - (i % 2));
    addBox(easel, [0.18, 4.5, 0.18], [-0.8, 2.1, 0], wood, [0, 0, -0.15]);
    addBox(easel, [0.18, 4.5, 0.18], [0.8, 2.1, 0], wood, [0, 0, 0.15]);
    addBox(easel, [3.2, 0.18, 0.3], [0, 1.5, 0], wood);
    addBox(easel, [3, 2.5, 0.18], [0, 3, 0], frame);
    addBox(easel, [2.65, 2.15, 0.1], [0, 3, 0.12], standard(0x172231));
    addBox(easel, [0.7, 1.5, 0.08], [-0.55, 3.1, 0.2], standard(colors[i]), [0, 0, 0.4]);
    addSphere(easel, 0.55, [0.55, 2.8, 0.22], standard(colors[(i + 1) % colors.length]), [1, 1, 0.15]);
    group.add(easel);
  }
  addCylinder(group, [1.2, 1.4], 1.8, [0, 0.9, 3], standard(0x80766b));
  const sculpture = addMesh(group, new THREE.TorusKnotGeometry(0.85, 0.2, 80, 12), standard(0xa78bfa, { metalness: 0.55, roughness: 0.25 }), [0, 2.8, 3]);
  const mobile = new THREE.Group();
  mobile.position.set(5, 6, 3);
  for (let i = 0; i < 6; i += 1) {
    const angle = (i / 6) * TAU;
    const point = [Math.cos(angle) * 1.5, -i * 0.25, Math.sin(angle) * 1.5];
    addLine(mobile, [0, 1, 0], point, new THREE.LineBasicMaterial({ color: 0x9a8b7b }));
    addMesh(mobile, new THREE.OctahedronGeometry(0.35), standard(colors[i % colors.length]), point);
  }
  group.add(mobile);
  const lamp = new THREE.PointLight(0xffcf9a, 32, 20);
  lamp.position.set(-3, 7, 4);
  group.add(lamp);
  return createEnvironment({
    id: 'art_studio', group, camera: [0, 4.5, 14], target: [0, 2.8, 0], minDistance: 4, maxDistance: 28,
    background: 0x1d1512, fog: new THREE.FogExp2(0x251a16, 0.018), autoRotateSpeed: 0.1,
    update(delta, elapsed) {
      sculpture.rotation.x += delta * 0.15;
      sculpture.rotation.y += delta * 0.25;
      mobile.rotation.y = Math.sin(elapsed * 0.25) * 0.5;
      mobile.children.forEach((child, index) => { if (child.isMesh) child.rotation.y += delta * (0.1 + index * 0.01); });
    },
  });
}

/** Destination registry for scenes outside the four primary environment modules. */
export function createDestinationEnvironment(id, options = {}) {
  switch (id) {
    case 'historical_expedition': return historicalExpedition();
    case 'space': return spaceExploration(options);
    case 'observatory': return observatory();
    case 'kitchen': return kitchen();
    case 'laboratory':
    case 'medical_lab': return laboratory(id);
    case 'digital_lab':
    case 'financial_world': return digitalWorld(id);
    case 'stadium': return stadium();
    case 'art_studio': return artStudio();
    default: throw new Error(`Unknown 3D destination: ${id}`);
  }
}
