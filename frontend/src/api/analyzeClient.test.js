import { test } from 'node:test';
import assert from 'node:assert/strict';
import { AnalyzeError, analyzeText } from './analyzeClient.js';

const jsonResponse = (status, body) => ({
  ok: status >= 200 && status < 300,
  status,
  json: async () => body,
});

test('returns the real backend body unchanged', async () => {
  const body = { status: 'ok', claims: [{ claim: { claim_id: 'c1' } }] };
  let sent;
  const fetchImpl = async (url, init) => {
    sent = { url, init };
    return jsonResponse(200, body);
  };
  const result = await analyzeText('Some text.', { fetchImpl });
  assert.equal(result, body);
  assert.match(sent.url, /\/api\/analyze$/);
  assert.equal(JSON.parse(sent.init.body).text, 'Some text.');
});

test('network failure becomes a safe unavailable error', async () => {
  const fetchImpl = async () => {
    throw new TypeError('Failed to fetch secret-internal-host');
  };
  await assert.rejects(analyzeText('x', { fetchImpl }), (error) => {
    assert.ok(error instanceof AnalyzeError);
    assert.equal(error.kind, 'unavailable');
    assert.ok(!error.message.includes('secret-internal-host'));
    return true;
  });
});

test('422 surfaces only the backend validation message', async () => {
  const fetchImpl = async () =>
    jsonResponse(422, { detail: [{ msg: 'Value error, Text must not be empty or whitespace-only.' }] });
  await assert.rejects(analyzeText('  ', { fetchImpl }), (error) => {
    assert.equal(error.kind, 'invalid');
    assert.equal(error.message, 'Text must not be empty or whitespace-only.');
    return true;
  });
});

test('500 never exposes the server body', async () => {
  const fetchImpl = async () => jsonResponse(500, { detail: 'Traceback: GLM key sk-LEAK' });
  await assert.rejects(analyzeText('x', { fetchImpl }), (error) => {
    assert.equal(error.kind, 'server');
    assert.ok(!error.message.includes('sk-LEAK'));
    assert.ok(!error.message.includes('Traceback'));
    return true;
  });
});

test('malformed success body is rejected', async () => {
  const fetchImpl = async () => jsonResponse(200, { status: 'ok' });
  await assert.rejects(analyzeText('x', { fetchImpl }), (error) => error.kind === 'malformed');
});

test('caller abort is rethrown as AbortError, not shown as a backend error', async () => {
  const caller = new AbortController();
  const fetchImpl = (url, init) =>
    new Promise((_, reject) => {
      init.signal.addEventListener('abort', () => {
        const error = new Error('aborted');
        error.name = 'AbortError';
        reject(error);
      });
    });
  const pending = analyzeText('x', { fetchImpl, signal: caller.signal });
  caller.abort();
  await assert.rejects(pending, (error) => error.name === 'AbortError');
});

test('timeout becomes a timeout error', async () => {
  const fetchImpl = (url, init) =>
    new Promise((_, reject) => {
      init.signal.addEventListener('abort', () => {
        const error = new Error('aborted');
        error.name = 'AbortError';
        reject(error);
      });
    });
  await assert.rejects(analyzeText('x', { fetchImpl, timeoutMs: 10 }), (error) => error.kind === 'timeout');
});
