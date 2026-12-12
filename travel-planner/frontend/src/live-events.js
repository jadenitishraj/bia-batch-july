import { askAssistant } from './voice-api';

// GPT-Live asks for backend work; the same guarded travel agent runs the tools.
export function createLiveEvents(transcript, send, setStatus) {
  const rows = { user: null, assistant: null };
  const fragments = [];
  const handled = new Set();
  let history = [];
  let pending;
  let pendingQuestion = '';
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
    if (role === 'user') fragments.push({ text: event.delta, start: event.start_ms, end: event.end_ms });
  }
  async function delegate(event) {
    const id = event.delegation?.id;
    if (stopped || !id || event.delegation.target !== 'client' || handled.has(id)) return;
    handled.add(id);
    const unfinishedQuestion = pending ? pendingQuestion : '';
    pending?.abort();
    const controller = new AbortController();
    pending = controller;
    setStatus('Your travel agent is checking…');
    // Delegation includes timing, not task text. Read the saved captions.
    const newParts = fragments.filter(part => !part.used && part.start <= event.offset_ms + 250);
    newParts.forEach(part => { part.used = true; });
    const newWords = newParts.map(part => part.text).join('').trim();
    const request = [unfinishedQuestion, newWords].filter(Boolean).join('\n');
    pendingQuestion = request;
    if (!request) {
      send({ type: 'session.commentary.append', delegation_id: id,
        content: 'I could not capture the question. Please ask the user to repeat it.' });
      pending = undefined;
      setStatus('Live conversation');
      return;
    }
    try {
      const answer = await askAssistant(request, history,
        AbortSignal.any([controller.signal, AbortSignal.timeout(90000)]));
      if (stopped || controller.signal.aborted) return;
      history = [...history, { role: 'user', content: request }, { role: 'assistant', content: answer }].slice(-10);
      send({ type: 'session.commentary.append', delegation_id: id, content: answer });
      setStatus('Live conversation');
    } catch (error) {
      if (stopped || controller.signal.aborted) return;
      send({ type: 'session.commentary.append', delegation_id: id,
        content: 'The travel backend could not finish this request. Ask the user to try again.' });
      setStatus(error.message || 'Travel backend unavailable.');
    } finally {
      if (pending === controller) { pending = undefined; pendingQuestion = ''; }
    }
  }
  function handle(event) {
    if (stopped) return;
    if (event.type === 'session.input_transcript.delta') caption('user', event);
    if (event.type === 'session.output_transcript.delta') caption('assistant', event);
    if (event.type === 'session.delegation.created') delegate(event);
    if (event.type === 'session.started' || event.type === 'session.resumed') setStatus('Live conversation');
    if (event.type === 'session.paused') setStatus('Ready when you speak…');
  }
  return { handle, stop() { stopped = true; pending?.abort(); } };
}
