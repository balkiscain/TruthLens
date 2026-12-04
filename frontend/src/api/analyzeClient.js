/**
 * Client for POST /api/analyze. Returns the real backend body unchanged.
 * Errors are mapped to safe, user-facing messages; raw server text is never shown.
 */
export const API_BASE =
  (typeof import.meta !== 'undefined' && import.meta.env?.VITE_API_BASE) || 'http://localhost:8000';

const TIMEOUT_MS = 120000;

export class AnalyzeError extends Error {
  constructor(kind, message) {
    super(message);
    this.name = 'AnalyzeError';
    this.kind = kind;
  }
}

function validationMessage(detail) {
  // FastAPI 422 detail: our own validation messages only (e.g. empty text, max length).
  const first = Array.isArray(detail) ? detail[0] : detail;
  const text = typeof first === 'string' ? first : first?.msg;
  if (typeof text !== 'string') return 'The text was rejected. Check that it is not empty and not too long.';
  return text.replace(/^Value error,\s*/i, '').slice(0, 200);
}

export async function analyzeText(text, { signal, fetchImpl = fetch, timeoutMs = TIMEOUT_MS } = {}) {
  const controller = new AbortController();
  const onAbort = () => controller.abort();
  signal?.addEventListener('abort', onAbort);
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  let response;
  try {
    response = await fetchImpl(`${API_BASE}/api/analyze`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text }),
      signal: controller.signal,
    });
  } catch (error) {
    if (signal?.aborted) throw error; // user reset the conversation
    if (controller.signal.aborted) {
      throw new AnalyzeError('timeout', 'The analysis took too long and was stopped. Try a shorter text.');
    }
    throw new AnalyzeError('unavailable', `Could not reach the TruthLens backend at ${API_BASE}. Check that it is running.`);
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener('abort', onAbort);
  }

  if (!response.ok) {
    if (response.status === 422) {
      let detail;
      try {
        detail = (await response.json())?.detail;
      } catch {
        detail = undefined;
      }
      throw new AnalyzeError('invalid', validationMessage(detail));
    }
    if (response.status >= 500) {
      throw new AnalyzeError('server', 'The backend could not complete the analysis. Please try again.');
    }
    throw new AnalyzeError('server', `The backend returned an unexpected status (${response.status}).`);
  }

  let body;
  try {
    body = await response.json();
  } catch {
    throw new AnalyzeError('malformed', 'The backend returned a response that could not be read.');
  }
  if (!body || !Array.isArray(body.claims)) {
    throw new AnalyzeError('malformed', 'The backend response did not contain a claims list.');
  }
  return body;
}
