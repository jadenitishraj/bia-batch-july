// Captions are display-only. Python receives delegation events on its own socket.
export function createLiveEvents(transcript, setStatus) {
  const rows = { user: null, assistant: null };
  let stopped = false;

  function caption(role, event) {
    const previous = rows[role];
    if (!previous || event.start_ms - previous.end > 1800) {
      const line = document.createElement('p');
      const label = document.createElement('strong');
      label.textContent = role === 'user' ? 'You: ' : 'Assistant: ';
      const text = document.createElement('span');
      line.append(label, text);
      transcript.append(line);
      rows[role] = { text, end: event.end_ms };
    }
    rows[role].text.textContent += event.delta;
    rows[role].end = event.end_ms;
  }
  function handle(event) {
    if (stopped) return;
    if (event.type === 'session.input_transcript.delta') caption('user', event);
    if (event.type === 'session.output_transcript.delta') caption('assistant', event);
    if (event.type === 'session.delegation.created') setStatus('Your travel agent is checking…');
    if (event.type === 'session.started' || event.type === 'session.resumed') setStatus('Live conversation');
    if (event.type === 'session.paused') setStatus('Ready when you speak…');
  }
  return { handle, stop() { stopped = true; } };
}
