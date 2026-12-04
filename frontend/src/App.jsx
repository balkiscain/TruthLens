import { useMemo, useRef, useState } from 'react';
import SceneRenderer from './scenes/SceneRenderer.jsx';
import AgentOrb from './agent/AgentOrb.jsx';
import AgentStatus from './agent/AgentStatus.jsx';
import ConversationPanel from './agent/ConversationPanel.jsx';
import InputBar from './agent/InputBar.jsx';
import JourneyTimeline from './agent/JourneyTimeline.jsx';
import ResultsPanel from './agent/ResultsPanel.jsx';
import { AnalyzeError, analyzeText } from './api/analyzeClient.js';
import { buildJourney } from './journey/journeyEngine.js';
import { useJourney } from './journey/useJourney.js';
import { resolveScene } from './scenes/sceneRegistry.js';
import './agent/agent.css';

/** Summary of a real response. Only counts and backend status are stated, never a verdict. */
function summarize(body) {
  const count = body.claims.length;
  const warnings = body.warnings?.length ?? 0;
  if (count === 0) {
    return 'I could not find a factual claim in this text. Try a sentence that states something checkable.';
  }
  const claims = `Found ${count} factual claim${count === 1 ? '' : 's'}.`;
  const review = warnings > 0 ? ' Some information may be unavailable; see the results for details.' : '';
  return `${claims}${review} Explore the results for sources and uncertainty.`;
}

export default function App() {
  const [messages, setMessages] = useState([]);
  const [draft, setDraft] = useState('');
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const [followJourney, setFollowJourney] = useState(true);
  const abortRef = useRef(null);
  const nextIdRef = useRef(1);

  const stops = useMemo(() => buildJourney(result), [result]);
  const journey = useJourney(stops);
  const { activeStop, state: journeyState } = journey;

  const scene = resolveScene(activeStop ? activeStop.sceneId : 'globe_exploration');
  const claimsById = useMemo(
    () => Object.fromEntries((result?.claims ?? []).map((item) => [item.claim.claim_id, item])),
    [result],
  );
  const journeyDone = Boolean(result) && (stops.length === 0 || journeyState.complete);
  const status = busy ? 'analyzing' : !result ? 'ready' : journeyDone ? 'completed' : 'exploring';
  const claimIds = followJourney && activeStop && activeStop.kind === 'stop' ? activeStop.claimIds : null;

  const addMessage = (role, text, kind) => {
    const id = nextIdRef.current;
    nextIdRef.current += 1;
    setMessages((previous) => [...previous, { id, role, text, kind }]);
  };

  const submit = async () => {
    const text = draft.trim();
    if (!text || busy) return;
    addMessage('user', text, 'text');
    setDraft('');
    setBusy(true);

    const controller = new AbortController();
    abortRef.current = controller;
    try {
      const body = await analyzeText(text, { signal: controller.signal });
      setResult(body);
      addMessage('agent', summarize(body), 'result');
    } catch (error) {
      if (error?.name === 'AbortError') return; // conversation was reset while analysing
      const message = error instanceof AnalyzeError ? error.message : 'Something went wrong while analysing this text.';
      addMessage('agent', message, 'error');
    } finally {
      if (abortRef.current === controller) abortRef.current = null;
      setBusy(false);
    }
  };

  const newConversation = () => {
    abortRef.current?.abort();
    abortRef.current = null;
    setMessages([]);
    setDraft('');
    setResult(null);
    setBusy(false);
    setFollowJourney(true);
  };

  return (
    <main className="app" data-scene-mode={scene.mode} data-scene={scene.id}>
      <SceneRenderer sceneId={scene.id} playing={journeyState.playing} />

      <div className="agent-shell">
        <header className="agent-header">
          <AgentOrb status={status} />
          <div className="agent-header__identity">
            <h1 className="agent-header__name">TruthLens</h1>
            <p className="agent-header__intro">
              A research agent that checks factual claims against sources and explains what they show.
            </p>
          </div>
          <AgentStatus status={status} />
        </header>

        <div className="agent-body">
          <div className="agent-area agent-area--journey">
            {stops.length > 0 ? (
              <JourneyTimeline journey={journey} claimsById={claimsById} />
            ) : (
              <p className="results__empty">The investigation journey appears here after analysis.</p>
            )}
            <details className="how-it-works">
              <summary>How it works</summary>
              <ol>
                <li>We identify checkable claims in your text; some may be missed.</li>
                <li>Topics choose the visual journey only, never the result.</li>
                <li>When available, sources are retrieved and compared with each claim. Snippets are not full articles.</li>
                <li>A transparent evidence-strength score weighs available independent sources and disagreements. It is not a probability or a final truth verdict.</li>
                <li>Missing sources, limited coverage and ambiguous wording leave uncertainty. No evidence does not mean a claim is false.</li>
                <li>Optional AI helps phrase explanations from supplied results; an offline template is used otherwise. Neither changes the score.</li>
              </ol>
            </details>
            <p className="agent-scene">
              Environment: {scene.label}
              {scene.id === 'neutral_research' && (
                <small className="agent-scene__note">Illustrative solar system · sizes and distances are not to scale</small>
              )}
            </p>
          </div>

          <section className="agent-area agent-area--conversation" aria-label="Agent conversation">
            <div className="agent-area__scroll">
              <ConversationPanel messages={messages} busy={busy} />
            </div>
            <div className="agent-area__dock">
              <InputBar value={draft} onChange={setDraft} onSubmit={submit} busy={busy} />
              {messages.length > 0 && (
                <button type="button" className="new-conversation" onClick={newConversation}>
                  New conversation
                </button>
              )}
            </div>
          </section>

          <div className="agent-area agent-area--results">
            <ResultsPanel
              result={result}
              claimIds={claimIds}
              stopLabel={activeStop ? activeStop.label : ''}
              busy={busy}
              followJourney={followJourney}
              onToggleFollow={() => setFollowJourney((value) => !value)}
            />
          </div>
        </div>
      </div>
    </main>
  );
}
