import { SCENES } from '../scenes/sceneRegistry.js';

/**
 * Themed layers sit over the dimmed globe and cross-fade on scene change. Only the active
 * layer is visible. Placeholder scenes get a neutral backdrop until their art is built.
 */
export default function ThemeBackdrop({ activeSceneId }) {
  return (
    <div className="theme-layers" aria-hidden="true">
      {Object.entries(SCENES)
        .filter(([, scene]) => scene.mode === 'themed')
        .map(([id, scene]) => (
          <div
            key={id}
            className={`theme theme--${scene.implemented ? id : 'placeholder'}${id === activeSceneId ? ' is-active' : ''}`}
          />
        ))}
    </div>
  );
}
