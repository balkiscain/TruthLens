/**
 * Three.js scene for the TruthLens background globe.
 * Framework-free on purpose: React mounts it and receives the control API.
 *
 * Render loop: runs only while something changes (drag, damping, auto-rotate,
 * resize) and only while the globe is on screen and the tab is visible.
 */
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import {
  buildEnvironment,
  ENVIRONMENT_BUILDERS,
  isEarthScene,
  SOLAR_SCENE_ID,
} from '../scenes/environments/index.js';
import { createTransitionPlan, sampleTransition } from '../scenes/transitionPlanner.js';

const FOV_DEGREES = 35;
const PLANET_FILL = 0.9; // planet diameter as a share of the shorter viewport side
const AXIAL_TILT_DEGREES = 23.4;
const AUTO_ROTATE_SPEED = 0.35; // OrbitControls units; slow, roughly 3 minutes per orbit
const RESUME_DELAY_MS = 3000;
const KEY_ROTATE_STEP = THREE.MathUtils.degToRad(12);
const KEY_ZOOM_FACTOR = 0.85;
const MAX_PIXEL_RATIO = 2;
const MOBILE_PIXEL_RATIO = 1.5;
const MOBILE_QUERY = '(max-width: 767px)';

const GLOW_VERTEX = `
varying vec3 vNormal;
void main() {
  vNormal = normalize(normalMatrix * normal);
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
}
`;

const GLOW_FRAGMENT = `
uniform vec3 glowColor;
uniform float strength;
uniform float power;
varying vec3 vNormal;
void main() {
  float intensity = pow(0.7 - dot(vNormal, vec3(0.0, 0.0, 1.0)), power);
  gl_FragColor = vec4(glowColor, clamp(intensity, 0.0, 1.0) * strength);
}
`;

function createAtmosphere(radius, color, strength, power) {
  const material = new THREE.ShaderMaterial({
    vertexShader: GLOW_VERTEX,
    fragmentShader: GLOW_FRAGMENT,
    uniforms: {
      glowColor: { value: new THREE.Color(color) },
      strength: { value: strength },
      power: { value: power },
    },
    side: THREE.BackSide,
    blending: THREE.AdditiveBlending,
    transparent: true,
    depthWrite: false,
  });
  const mesh = new THREE.Mesh(new THREE.SphereGeometry(radius, 96, 64), material);
  return {
    mesh,
    dispose() {
      mesh.geometry.dispose();
      material.dispose();
    },
  };
}

// Round soft dot so stars read as points of light, not squares.
function createStarSprite() {
  const size = 32;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');
  const gradient = ctx.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
  gradient.addColorStop(0, 'rgba(255,255,255,1)');
  gradient.addColorStop(0.35, 'rgba(255,255,255,0.6)');
  gradient.addColorStop(1, 'rgba(255,255,255,0)');
  ctx.fillStyle = gradient;
  ctx.fillRect(0, 0, size, size);
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  return texture;
}

function createStarfield() {
  const starSprite = createStarSprite();
  const layers = [
    { count: 1400, minRadius: 40, maxRadius: 90, size: 0.34, opacity: 0.9 }, // distant stars
    { count: 160, minRadius: 14, maxRadius: 26, size: 0.55, opacity: 0.5 }, // nearer cosmic dust
  ];
  const palette = [new THREE.Color(0xe6edf5), new THREE.Color(0x5eead4), new THREE.Color(0xa78bfa)];
  const group = new THREE.Group();
  const disposables = [];

  for (const layer of layers) {
    const positions = new Float32Array(layer.count * 3);
    const colors = new Float32Array(layer.count * 3);
    for (let i = 0; i < layer.count; i += 1) {
      // Uniform direction on a sphere, then a radius inside the layer's shell.
      const z = Math.random() * 2 - 1;
      const theta = Math.random() * Math.PI * 2;
      const radius = layer.minRadius + Math.random() * (layer.maxRadius - layer.minRadius);
      const ring = Math.sqrt(1 - z * z);
      positions.set([radius * ring * Math.cos(theta), radius * z, radius * ring * Math.sin(theta)], i * 3);

      const roll = Math.random();
      const tint = roll < 0.8 ? palette[0] : roll < 0.92 ? palette[1] : palette[2];
      const brightness = 0.55 + Math.random() * 0.45;
      colors.set([tint.r * brightness, tint.g * brightness, tint.b * brightness], i * 3);
    }

    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute('position', new THREE.BufferAttribute(positions, 3));
    geometry.setAttribute('color', new THREE.BufferAttribute(colors, 3));
    const material = new THREE.PointsMaterial({
      size: layer.size,
      sizeAttenuation: true,
      vertexColors: true,
      map: starSprite,
      transparent: true,
      opacity: layer.opacity,
      depthWrite: false,
    });
    group.add(new THREE.Points(geometry, material));
    disposables.push(geometry, material);
  }
  disposables.push(starSprite);

  return {
    group,
    dispose() {
      disposables.forEach((item) => item.dispose());
    },
  };
}

/**
 * Create the globe inside `container`. Returns null when WebGL cannot start,
 * so the caller can show a static fallback.
 *
 * onStatus receives: 'loading' | 'ready' | 'texture_failed' | 'webgl_unavailable'.
 */
export function createGlobeScene(container, {
  texturePath,
  reducedMotion = false,
  onStatus = () => {},
  onTransition = () => {},
  initialSceneId = 'globe_exploration',
  environments = false,
}) {
  let renderer;
  try {
    renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'low-power' });
  } catch {
    return null;
  }

  let disposed = false;
  const isMobile = window.matchMedia(MOBILE_QUERY).matches;
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, isMobile ? MOBILE_PIXEL_RATIO : MAX_PIXEL_RATIO));
  renderer.setClearColor(0x000000, 0);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.domElement.className = 'space-globe__webgl';
  container.appendChild(renderer.domElement);

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(FOV_DEGREES, 1, 0.1, 500);
  camera.position.set(0, 0, 4);

  // Lighting: warm key light from the upper right, faint violet rim from behind.
  const sun = new THREE.DirectionalLight(0xfff3e0, 2.6);
  sun.position.set(5, 2, 4);
  const cosmicRim = new THREE.DirectionalLight(0xa78bfa, 0.6);
  cosmicRim.position.set(-4, -1, -3);
  const ambient = new THREE.AmbientLight(0x8fa8c8, 0.3);
  scene.add(ambient, sun, cosmicRim);

  const stars = createStarfield();
  scene.add(stars.group);

  // Ocean-blue placeholder until the texture loads (or if it fails).
  const planetMaterial = new THREE.MeshStandardMaterial({ color: 0x1d5b7a, roughness: 0.8, metalness: 0 });
  const planetGeometry = new THREE.SphereGeometry(1, 128, 96);
  const planet = new THREE.Mesh(planetGeometry, planetMaterial);
  planet.rotation.z = THREE.MathUtils.degToRad(AXIAL_TILT_DEGREES);

  const innerGlow = createAtmosphere(1.1, 0x5eead4, 0.45, 4.0); // cyan rim, kept soft to avoid neon
  const outerGlow = createAtmosphere(1.3, 0xa78bfa, 0.14, 2.5); // violet halo, very faint
  const earth = new THREE.Group();
  earth.name = 'Earth gateway';
  earth.add(planet, innerGlow.mesh, outerGlow.mesh);
  scene.add(earth);

  const veil = document.createElement('div');
  veil.className = 'scene-transition__veil';
  veil.setAttribute('aria-hidden', 'true');
  if (environments) container.appendChild(veil);

  const loader = new THREE.TextureLoader();
  loader.load(
    texturePath,
    (texture) => {
      if (disposed) {
        texture.dispose();
        return;
      }
      texture.colorSpace = THREE.SRGBColorSpace;
      texture.anisotropy = Math.min(8, renderer.capabilities.getMaxAnisotropy());
      planetMaterial.color.set(0xffffff);
      planetMaterial.map = texture;
      planetMaterial.needsUpdate = true;
      onStatus('ready');
      requestLoop();
    },
    undefined,
    () => {
      if (!disposed) onStatus('texture_failed');
    },
  );

  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = !reducedMotion; // inertia is motion, so it is off for reduced motion
  controls.dampingFactor = 0.06;
  controls.enablePan = false;
  controls.enableZoom = false; // wheel must keep scrolling the page; zoom uses the controls instead
  controls.rotateSpeed = 0.5;
  controls.autoRotate = !reducedMotion;
  controls.autoRotateSpeed = AUTO_ROTATE_SPEED;

  let autoPreferred = !reducedMotion; // what the user wants, as opposed to the current pause during drags
  let dragging = false;
  let inView = true;
  let frameId = 0;
  let resumeTimer = 0;
  let baseDistance = camera.position.length();
  let activeSceneId = environments ? initialSceneId : 'globe_exploration';
  let activeEnvironment = null;
  let transition = null;
  let journeyPlaying = true;
  let environmentElapsed = 0;
  let lastFrameTime = 0;

  function canAnimate() {
    return !disposed && inView && !document.hidden;
  }

  function requestLoop() {
    if (frameId || !canAnimate()) return;
    frameId = requestAnimationFrame(frame);
  }

  function frame(timestamp = 0) {
    frameId = 0;
    const delta = lastFrameTime ? Math.min(0.05, (timestamp - lastFrameTime) / 1000) : 0;
    lastFrameTime = timestamp;

    if (transition) {
      updateTransition(delta);
    } else {
      controls.update();
      if (activeEnvironment && !reducedMotion) {
        environmentElapsed += delta;
        activeEnvironment.update(delta, environmentElapsed);
      }
    }
    renderer.render(scene, camera);
    if (transition || controls.autoRotate || dragging || (activeEnvironment && !reducedMotion)) requestLoop();
  }

  function pauseAutoRotate() {
    controls.autoRotate = false;
    clearTimeout(resumeTimer);
  }

  function scheduleAutoRotate() {
    clearTimeout(resumeTimer);
    if (!autoPreferred || !journeyPlaying || transition) return;
    resumeTimer = window.setTimeout(() => {
      if (disposed || !autoPreferred || !journeyPlaying || transition) return;
      controls.autoRotate = true;
      requestLoop();
    }, RESUME_DELAY_MS);
  }

  controls.addEventListener('start', () => {
    dragging = true;
    pauseAutoRotate();
    requestLoop();
  });
  controls.addEventListener('end', () => {
    dragging = false;
    scheduleAutoRotate();
    requestLoop(); // let damping inertia finish
  });
  controls.addEventListener('change', requestLoop);

  // Distance limits scale with the viewport so the planet keeps about the same share of the screen.
  function fitCamera() {
    const halfTan = Math.tan(THREE.MathUtils.degToRad(FOV_DEGREES / 2));
    const visibleSidePerUnit = 2 * halfTan * Math.min(1, camera.aspect);
    const fitDistance = 2 / PLANET_FILL / visibleSidePerUnit;
    const zoomRatio = camera.position.length() / baseDistance; // keep the user's zoom across resizes
    baseDistance = fitDistance;
    if (isEarthScene(activeSceneId) && !transition) {
      controls.minDistance = fitDistance * 0.7;
      controls.maxDistance = fitDistance * 1.6;
      camera.position.setLength(THREE.MathUtils.clamp(fitDistance * zoomRatio, controls.minDistance, controls.maxDistance));
    }
  }

  function resize() {
    const width = container.clientWidth;
    const height = container.clientHeight;
    if (!width || !height) return;
    renderer.setSize(width, height, false);
    camera.aspect = width / height;
    camera.updateProjectionMatrix();
    fitCamera();
    requestLoop();
  }

  const resizeObserver = new ResizeObserver(resize);
  resizeObserver.observe(container);

  const intersectionObserver = new IntersectionObserver(([entry]) => {
    inView = entry.isIntersecting;
    if (inView) requestLoop();
  });
  intersectionObserver.observe(container);

  const onVisibility = () => {
    if (!document.hidden) requestLoop();
  };
  document.addEventListener('visibilitychange', onVisibility);

  const onPointerMove = () => {
    if (dragging) requestLoop();
  };
  renderer.domElement.addEventListener('pointermove', onPointerMove, { passive: true });

  const onContextLost = (event) => {
    event.preventDefault();
    disposed = true;
    cancelAnimationFrame(frameId);
    onStatus('webgl_unavailable');
  };
  renderer.domElement.addEventListener('webglcontextlost', onContextLost);

  function normalizeSceneId(sceneId) {
    if (isEarthScene(sceneId)) return sceneId;
    return Object.prototype.hasOwnProperty.call(ENVIRONMENT_BUILDERS, sceneId) ? sceneId : SOLAR_SCENE_ID;
  }

  function showGlobeLighting(visible) {
    ambient.visible = visible;
    sun.visible = visible;
    cosmicRim.visible = visible;
  }

  function updateControlPreference() {
    controls.autoRotateSpeed = activeEnvironment?.autoRotateSpeed ?? AUTO_ROTATE_SPEED;
    controls.autoRotate = Boolean(autoPreferred && journeyPlaying && !reducedMotion && !transition);
  }

  function removeActiveEnvironment() {
    if (!activeEnvironment) return;
    scene.remove(activeEnvironment.group);
    activeEnvironment.dispose();
    activeEnvironment = null;
  }

  function configureEarth(resetCamera = true) {
    removeActiveEnvironment();
    activeSceneId = 'globe_exploration';
    earth.visible = true;
    stars.group.visible = true;
    showGlobeLighting(true);
    scene.background = null;
    scene.fog = null;
    controls.target.set(0, 0, 0);
    controls.minDistance = baseDistance * 0.7;
    controls.maxDistance = baseDistance * 1.6;
    if (resetCamera) camera.position.set(0, 0, baseDistance);
    camera.lookAt(controls.target);
    renderer.domElement.dataset.scene = activeSceneId;
    updateControlPreference();
  }

  function activateScene(sceneId, resetCamera = true) {
    const normalized = normalizeSceneId(sceneId);
    if (isEarthScene(normalized)) {
      configureEarth(resetCamera);
      return;
    }
    removeActiveEnvironment();
    let environment;
    try {
      environment = buildEnvironment(normalized, { earthTexture: planetMaterial.map ?? null });
    } catch {
      onStatus('scene_failed');
      configureEarth(true);
      return;
    }
    activeSceneId = normalized;
    activeEnvironment = environment;
    environmentElapsed = 0;
    scene.add(environment.group);
    earth.visible = false;
    stars.group.visible = environment.starfield;
    showGlobeLighting(false);
    scene.background = environment.background;
    scene.fog = environment.fog;
    controls.target.copy(environment.target);
    controls.minDistance = environment.minDistance;
    controls.maxDistance = environment.maxDistance;
    if (resetCamera) camera.position.copy(environment.camera);
    camera.lookAt(controls.target);
    renderer.domElement.dataset.scene = normalized;
    updateControlPreference();
  }

  function completeTransition() {
    if (!transition) return;
    const destination = transition.plan.to;
    if (activeSceneId !== destination) activateScene(destination, true);
    if (activeEnvironment) {
      camera.position.copy(activeEnvironment.camera);
      controls.target.copy(activeEnvironment.target);
    } else {
      camera.position.set(0, 0, baseDistance);
      controls.target.set(0, 0, 0);
    }
    camera.lookAt(controls.target);
    transition = null;
    controls.enabled = true;
    veil.style.opacity = '0';
    updateControlPreference();
    onTransition(false);
  }

  function enterTransitionPhase(sample) {
    const current = transition;
    if (current.phaseId === sample.phase.id) return;
    current.phaseId = sample.phase.id;
    current.phaseStartPosition = camera.position.clone();
    current.phaseStartTarget = controls.target.clone();

    if (sample.phase.id === 'gateway') {
      configureEarth(false);
      current.phaseEndPosition = new THREE.Vector3(0, 0, baseDistance * 0.72);
    }
    if (sample.phase.id === 'arrive') {
      activateScene(current.plan.to, true);
      current.finalPosition = activeEnvironment
        ? activeEnvironment.camera.clone()
        : new THREE.Vector3(0, 0, baseDistance);
      current.finalTarget = activeEnvironment ? activeEnvironment.target.clone() : new THREE.Vector3();
      current.arrivalFrom = activeEnvironment
        ? activeEnvironment.camera.clone().sub(activeEnvironment.target).multiplyScalar(1.22).add(activeEnvironment.target)
        : current.phaseStartPosition.clone();
      camera.position.copy(current.arrivalFrom);
      controls.target.copy(current.finalTarget);
    }
  }

  function updateTransition(delta) {
    const current = transition;
    if (!current) return;
    current.elapsed += delta * 1000;
    const progress = Math.min(1, current.elapsed / current.plan.duration);
    const sample = sampleTransition(current.plan, progress);
    enterTransitionPhase(sample);

    if (sample.phase.id === 'depart') {
      camera.position.lerpVectors(current.phaseStartPosition, current.gatewayPosition, sample.eased);
      controls.target.lerpVectors(current.phaseStartTarget, new THREE.Vector3(), sample.eased);
    } else if (sample.phase.id === 'gateway') {
      camera.position.lerpVectors(current.phaseStartPosition, current.phaseEndPosition, sample.eased);
      controls.target.set(0, 0, 0);
    } else {
      camera.position.lerpVectors(current.arrivalFrom, current.finalPosition, sample.eased);
      controls.target.copy(current.finalTarget);
    }
    camera.lookAt(controls.target);
    veil.style.opacity = String(sample.veilOpacity);
    if (progress >= 1) completeTransition();
  }

  function setScene(sceneId) {
    if (!environments || disposed) return;
    if (transition) completeTransition();
    const destination = normalizeSceneId(sceneId);
    if (destination === activeSceneId) return;
    const plan = createTransitionPlan(activeSceneId, destination, { reducedMotion });
    if (plan.duration === 0) {
      activateScene(destination, true);
      controls.enabled = true;
      updateControlPreference();
      requestLoop();
      return;
    }
    transition = {
      plan,
      elapsed: 0,
      phaseId: null,
      phaseStartPosition: camera.position.clone(),
      phaseStartTarget: controls.target.clone(),
      gatewayPosition: new THREE.Vector3(0, 0, baseDistance * 0.82),
    };
    controls.autoRotate = false;
    controls.enabled = false;
    onTransition(true);
    requestLoop();
  }

  resize();
  activateScene(activeSceneId, true);

  // OrbitControls in this three.js version has no public rotate/dolly methods,
  // so keyboard and button controls move the camera on its orbit directly.
  const offset = new THREE.Vector3();
  const spherical = new THREE.Spherical();
  const POLAR_EPSILON = 0.05;

  function orbitBy(deltaTheta, deltaPhi) {
    offset.copy(camera.position).sub(controls.target);
    spherical.setFromVector3(offset);
    spherical.theta += deltaTheta;
    spherical.phi = THREE.MathUtils.clamp(spherical.phi + deltaPhi, POLAR_EPSILON, Math.PI - POLAR_EPSILON);
    offset.setFromSpherical(spherical);
    camera.position.copy(controls.target).add(offset);
    camera.lookAt(controls.target);
  }

  function dollyBy(factor) {
    offset.copy(camera.position).sub(controls.target);
    const distance = THREE.MathUtils.clamp(offset.length() * factor, controls.minDistance, controls.maxDistance);
    camera.position.copy(controls.target).add(offset.setLength(distance));
    camera.lookAt(controls.target);
  }

  const api = {
    /** Keyboard-friendly rotation step. direction: 'left' | 'right' | 'up' | 'down'. */
    rotate(direction) {
      if (disposed || transition) return;
      pauseAutoRotate();
      if (direction === 'left') orbitBy(-KEY_ROTATE_STEP, 0);
      else if (direction === 'right') orbitBy(KEY_ROTATE_STEP, 0);
      else if (direction === 'up') orbitBy(0, -KEY_ROTATE_STEP);
      else if (direction === 'down') orbitBy(0, KEY_ROTATE_STEP);
      controls.update();
      requestLoop();
      scheduleAutoRotate();
    },
    /** direction: 'in' | 'out'. Limits come from fitCamera. */
    zoom(direction) {
      if (disposed || transition) return;
      dollyBy(direction === 'in' ? KEY_ZOOM_FACTOR : 1 / KEY_ZOOM_FACTOR);
      controls.update();
      requestLoop();
    },
    setAutoRotate(enabled) {
      if (disposed) return;
      autoPreferred = enabled;
      clearTimeout(resumeTimer);
      updateControlPreference();
      requestLoop();
    },
    isAutoRotating() {
      return autoPreferred;
    },
    setScene,
    setPlaying(playing) {
      journeyPlaying = Boolean(playing);
      clearTimeout(resumeTimer);
      updateControlPreference();
      requestLoop();
    },
    getSceneId() {
      return activeSceneId;
    },
    getDiagnostics() {
      return {
        sceneId: activeSceneId,
        geometries: renderer.info.memory.geometries,
        textures: renderer.info.memory.textures,
        drawCalls: renderer.info.render.calls,
        triangles: renderer.info.render.triangles,
        transitioning: Boolean(transition),
      };
    },
  };

  return {
    api,
    dispose() {
      disposed = true;
      cancelAnimationFrame(frameId);
      clearTimeout(resumeTimer);
      resizeObserver.disconnect();
      intersectionObserver.disconnect();
      document.removeEventListener('visibilitychange', onVisibility);
      renderer.domElement.removeEventListener('pointermove', onPointerMove);
      renderer.domElement.removeEventListener('webglcontextlost', onContextLost);
      controls.dispose();
      removeActiveEnvironment();
      veil.remove();
      planetGeometry.dispose();
      planetMaterial.map?.dispose();
      planetMaterial.dispose();
      innerGlow.dispose();
      outerGlow.dispose();
      stars.dispose();
      renderer.dispose();
      renderer.forceContextLoss();
      renderer.domElement.remove();
    },
  };
}

/** Same renderer/camera as the globe, with the full destination registry enabled. */
export function createEnvironmentScene(container, options) {
  return createGlobeScene(container, { ...options, environments: true });
}
