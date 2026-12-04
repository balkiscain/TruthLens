import { useEffect, useRef } from 'react';

/** Matches the backend default max_text_length (config.py). The API enforces it again. */
export const MAX_CHARS = 10000;

export const EXAMPLES = [
  'Ancient sailors used the stars to navigate the oceans.',
  'ابتكر العلماء بطارية جديدة في عام 2025.',
  'La Terre tourne autour du Soleil en 365 jours.',
];

const DEMOS = [
  { label: 'Reliable information', text: 'The Earth orbits the Sun.', source: 'https://science.nasa.gov/earth/facts/' },
  { label: 'Misleading information', text: 'The Great Wall of China is visible from the Moon.', source: 'https://www.nasa.gov/image-article/great-wall/' },
  { label: 'Difficult to verify', text: 'Scientists discovered a new battery technology in 2025.' },
];

export default function InputBar({ value, onChange, onSubmit, busy }) {
  const textareaRef = useRef(null);
  const trimmed = value.trim();
  const over = value.length > MAX_CHARS;
  const canSend = trimmed.length > 0 && !busy && !over;

  // Expand with content, up to the CSS max-height.
  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = `${el.scrollHeight}px`;
  }, [value]);

  const handleKeyDown = (event) => {
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      if (canSend) onSubmit();
    }
  };

  const handleSubmit = (event) => {
    event.preventDefault();
    if (canSend) onSubmit();
  };

  return (
    <div className="input-dock">
      <details className="demo-picker">
        <summary>Try a demo case</summary>
        <p>Choose a sample, then select Analyze. Labels describe the examples, not the analysis result. Reference links are curated separately, not retrieved evidence.</p>
        <ul>
          {DEMOS.map((demo) => (
            <li key={demo.label}>
              <button type="button" disabled={busy} onClick={(event) => { onChange(demo.text); event.currentTarget.closest('details').open = false; textareaRef.current?.focus(); }}>
                <strong>{demo.label}</strong><span>{demo.text}</span>
              </button>
              {demo.source && <a href={demo.source} target="_blank" rel="noopener noreferrer">NASA reference ↗</a>}
            </li>
          ))}
        </ul>
      </details>
      <div className="examples" aria-label="Example questions">
        {EXAMPLES.map((example) => (
          <button
            key={example}
            type="button"
            className="example-chip"
            disabled={busy}
            onClick={() => {
              onChange(example);
              textareaRef.current?.focus();
            }}
          >
            {example}
          </button>
        ))}
      </div>
      <form className="input-form" onSubmit={handleSubmit}>
        <textarea
          ref={textareaRef}
          className="input-form__text"
          rows={2}
          value={value}
          placeholder="What would you like me to investigate?"
          aria-label="Text to investigate"
          dir="auto"
          disabled={busy}
          onChange={(event) => onChange(event.target.value)}
          onKeyDown={handleKeyDown}
        />
        <div className="input-form__footer">
          <span className="input-form__hint">Enter to analyse · Shift+Enter for a new line</span>
          <span className={`input-form__counter${over ? ' is-over' : ''}`}>
            {value.length.toLocaleString()} / {MAX_CHARS.toLocaleString()}
          </span>
          <button type="submit" className="analyze-button" disabled={!canSend}>
            {busy ? 'Analyzing…' : 'Analyze'}
          </button>
        </div>
      </form>
    </div>
  );
}
