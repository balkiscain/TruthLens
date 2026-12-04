const CAPABILITIES = [
  { title: 'Paste a claim or article', body: 'I split it into individual factual claims.' },
  { title: 'Check claims against sources', body: 'I retrieve sources and compare them with each claim.' },
  { title: 'Explain what I find', body: 'Each result shows its evidence, limits and score.' },
];

function EmptyState() {
  return (
    <div className="conversation__empty">
      <h2>What would you like me to investigate?</h2>
      <p>
        I check factual claims against retrieved sources. I do not decide what is true: I show what the sources say,
        how well they cover the claim, and where the uncertainty remains.
      </p>
      <ul className="capabilities">
        {CAPABILITIES.map((item) => (
          <li key={item.title} className="capability">
            <strong>{item.title}</strong>
            <span>{item.body}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function Message({ message }) {
  const kindClass = message.kind === 'error' ? ' message--error' : '';
  return (
    <article className={`message message--${message.role}${kindClass}`} dir="auto">
      <p>{message.text}</p>
    </article>
  );
}

export default function ConversationPanel({ messages, busy }) {
  if (messages.length === 0 && !busy) {
    return <EmptyState />;
  }
  return (
    <div className="conversation" role="log" aria-live="polite">
      {messages.map((message) => (
        <Message key={message.id} message={message} />
      ))}
      {busy && (
        <div className="message message--agent message--thinking" role="status">
          <span className="thinking-dots" aria-hidden="true">
            <span />
            <span />
            <span />
          </span>
          <span>Analyzing the text. This can take a while when sources are fetched.</span>
        </div>
      )}
    </div>
  );
}
