import { useEffect, useRef, useState } from 'react';
import { createEnvironmentScene } from '../components/globeScene.js';
import { resolveScene } from './sceneRegistry.js';

const TEXTURE_PATH = '/textures/earth-2048.jpg';
const REDUCED_MOTION_QUERY = '(prefers-reduced-motion: reduce)';

/** Mounts exactly one shared WebGL renderer for Earth and every destination. */
export default function SceneRenderer({ sceneId, playing = true }) {
  const containerRef = useRef(null);
  const sceneRef = useRef(null);
  const [status, setStatus] = useState('loading');
  const [autoRotate, setAutoRotate] = useState(true);
  const [transitioning, setTransitioning] = useState(false);
  const scene = resolveScene(sceneId);

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return undefined;
    const reducedMotion = window.matchMedia(REDUCED_MOTION_QUERY).matches;
    const instance = createEnvironmentScene(container, {
      texturePath: TEXTURE_PATH,
      reducedMotion,
      initialSceneId: sceneId,
      onStatus: setStatus,
      onTransition: setTransitioning,
    });
    if (!instance) {
      setStatus('webgl_unavailable');
      return undefined;
    }
    sceneRef.current = instance;
    setAutoRotate(instance.api.isAutoRotating());
    return () => {
      instance.dispose();
      sceneRef.current = null;
    };
    // The renderer is intentionally persistent; scene changes use the API below.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    sceneRef.current?.api.setScene(scene.id);
  }, [scene.id, status]);

  useEffect(() => {
    sceneRef.current?.api.setPlaying(playing);
  }, [playing]);

  const onKeyDown = (event) => {
    const api = sceneRef.current?.api;
    if (!api) return;
    const actions = {
      ArrowLeft: () => api.rotate('left'),
      ArrowRight: () => api.rotate('right'),
      ArrowUp: () => api.rotate('up'),
      ArrowDown: () => api.rotate('down'),
      '+': () => api.zoom('in'),
      '=': () => api.zoom('in'),
      '-': () => api.zoom('out'),
    };
    if (!actions[event.key]) return;
    event.preventDefault();
    actions[event.key]();
  };

  const toggleAutoRotate = () => {
    const next = !autoRotate;
    setAutoRotate(next);
    sceneRef.current?.api.setAutoRotate(next);
  };
  const available = status !== 'webgl_unavailable';

  return (
    <div className={`space-globe scene-renderer scene-renderer--${scene.id}`} aria-hidden={available ? 'false' : 'true'}>
      <div className="space-globe__stage" ref={containerRef} />
      {!available && (
        <div className="space-globe__fallback" role="img" aria-label={`${scene.label} static fallback`}>
          <p>3D is unavailable on this device. Your analysis and journey controls still work.</p>
        </div>
      )}
      {available && (
        <>
          <div className="scene-renderer__caption" role="status" aria-live="polite">
            <span>{transitioning ? 'Travelling via Earth…' : scene.label}</span>
            {scene.id === 'neutral_research' && !transitioning && (
              <small>Illustrative solar system · sizes and distances are not to scale</small>
            )}
          </div>
          <div
            className="space-globe__controls"
            role="group"
            aria-label={`${scene.label} camera controls`}
            tabIndex={-1}
            onKeyDown={onKeyDown}
          >
            <button type="button" onClick={() => sceneRef.current?.api.rotate('left')} aria-label="Rotate scene left" disabled={transitioning}>←</button>
            <button type="button" onClick={() => sceneRef.current?.api.rotate('right')} aria-label="Rotate scene right" disabled={transitioning}>→</button>
            <button type="button" onClick={() => sceneRef.current?.api.zoom('in')} aria-label="Zoom in" disabled={transitioning}>+</button>
            <button type="button" onClick={() => sceneRef.current?.api.zoom('out')} aria-label="Zoom out" disabled={transitioning}>−</button>
            <button
              type="button"
              onClick={toggleAutoRotate}
              aria-pressed={autoRotate}
              aria-label={autoRotate ? 'Pause automatic camera rotation' : 'Resume automatic camera rotation'}
            >
              {autoRotate ? 'Pause' : 'Spin'}
            </button>
          </div>
        </>
      )}
      {status === 'loading' && available && <p className="space-globe__status" role="status">Preparing the 3D environment…</p>}
      {status === 'texture_failed' && <p className="space-globe__status" role="status">Earth texture unavailable. Showing a plain globe.</p>}
      {status === 'scene_failed' && <p className="space-globe__status" role="status">This scene could not start. Earth is shown instead.</p>}
    </div>
  );
}
