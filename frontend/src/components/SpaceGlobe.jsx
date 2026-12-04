import { useEffect, useRef, useState } from 'react';
import { createGlobeScene } from './globeScene.js';

const TEXTURE_PATH = '/textures/earth-2048.jpg';
const REDUCED_MOTION_QUERY = '(prefers-reduced-motion: reduce)';

/**
 * Decorative 3D Earth behind the agent UI. Purely a background: the wrapper
 * ignores pointer events so it never blocks the conversation, and only the
 * globe canvas itself is interactive via its own controls.
 */
export default function SpaceGlobe() {
  const containerRef = useRef(null);
  const [status, setStatus] = useState('loading');
  const [autoRotate, setAutoRotate] = useState(true);
  const sceneRef = useRef(null);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return undefined;

    const reducedMotion = window.matchMedia(REDUCED_MOTION_QUERY).matches;
    const scene = createGlobeScene(container, {
      texturePath: TEXTURE_PATH,
      reducedMotion,
      onStatus: setStatus,
    });

    if (!scene) {
      setStatus('webgl_unavailable');
      return undefined;
    }

    sceneRef.current = scene;
    setAutoRotate(scene.api.isAutoRotating());
    return () => {
      scene.dispose();
      sceneRef.current = null;
    };
  }, []);

  const onKeyDown = (event) => {
    const scene = sceneRef.current?.api;
    if (!scene) return;
    const keyMap = {
      ArrowLeft: () => scene.rotate('left'),
      ArrowRight: () => scene.rotate('right'),
      ArrowUp: () => scene.rotate('up'),
      ArrowDown: () => scene.rotate('down'),
      '+': () => scene.zoom('in'),
      '=': () => scene.zoom('in'),
      '-': () => scene.zoom('out'),
    };
    const action = keyMap[event.key];
    if (!action) return;
    event.preventDefault();
    action();
  };

  const toggleAutoRotate = () => {
    const next = !autoRotate;
    setAutoRotate(next);
    sceneRef.current?.api.setAutoRotate(next);
  };

  const webglReady = status !== 'webgl_unavailable';

  return (
    <div className="space-globe" aria-hidden={webglReady ? 'false' : 'true'}>
      <div className="space-globe__stage" ref={containerRef} />

      {!webglReady && <div className="space-globe__fallback" role="img" aria-label="Earth from space" />}

      {webglReady && (
        <div
          className="space-globe__controls"
          role="group"
          aria-label="Globe controls"
          tabIndex={-1}
          onKeyDown={onKeyDown}
        >
          <button type="button" onClick={() => sceneRef.current?.api.rotate('left')} aria-label="Rotate globe left">
            ←
          </button>
          <button type="button" onClick={() => sceneRef.current?.api.rotate('right')} aria-label="Rotate globe right">
            →
          </button>
          <button type="button" onClick={() => sceneRef.current?.api.zoom('in')} aria-label="Zoom in">
            +
          </button>
          <button type="button" onClick={() => sceneRef.current?.api.zoom('out')} aria-label="Zoom out">
            −
          </button>
          <button
            type="button"
            onClick={toggleAutoRotate}
            aria-pressed={autoRotate}
            aria-label={autoRotate ? 'Pause automatic rotation' : 'Resume automatic rotation'}
          >
            {autoRotate ? 'Pause' : 'Spin'}
          </button>
        </div>
      )}

      {status === 'loading' && webglReady && (
        <p className="space-globe__status" role="status">
          Loading Earth…
        </p>
      )}
      {status === 'texture_failed' && (
        <p className="space-globe__status" role="status">
          Earth texture unavailable. Showing a plain globe.
        </p>
      )}
    </div>
  );
}
