const LABELS = {
  ready: 'Ready',
  analyzing: 'Analyzing',
  exploring: 'Exploring',
  completed: 'Completed',
};

export default function AgentStatus({ status }) {
  return (
    <div className={`agent-status agent-status--${status}`} role="status" aria-live="polite">
      <span className="agent-status__dot" aria-hidden="true" />
      <span>{LABELS[status] ?? LABELS.ready}</span>
    </div>
  );
}
