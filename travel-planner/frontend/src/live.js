import { createLiveConnection } from './live-connection';
import { createLiveEvents } from './live-events';
import './live.css';

export function createLiveAssistant() {
  const panel = document.createElement('section');
  panel.className = 'live-panel';
  panel.hidden = true;
  panel.innerHTML = `<div class="eyebrow">A LIVE CONVERSATION</div>
    <h1>Assistant Voice OpenAI Live</h1>
    <p>Speak naturally. You can interrupt and change your mind.</p>
    <button class="live-orb" type="button" aria-label="Start OpenAI Live conversation" aria-pressed="false">
      <span class="live-globe" aria-hidden="true">◎</span>
    </button>
    <p class="live-status" role="status" aria-live="polite">Tap to start</p>
    <p class="live-hint">Audio goes to OpenAI. API usage is billed.<br>Tap again to stop. Sessions end after five minutes.</p>
    <div class="live-transcript" role="log" aria-label="Live voice conversation"></div>
    <p class="live-error" role="alert" hidden></p>`;
  const button = panel.querySelector('button');
  const status = panel.querySelector('.live-status');
  const errorBox = panel.querySelector('.live-error');
  const transcript = panel.querySelector('.live-transcript');
  let connection;
  let events;
  let active = false;
  let generation = 0;

  function reset() {
    active = false;
    button.classList.remove('active');
    button.setAttribute('aria-pressed', 'false');
    button.setAttribute('aria-label', 'Start OpenAI Live conversation');
  }
  function stop() {
    generation += 1;
    events?.stop();
    connection?.close();
    reset();
    status.textContent = 'Conversation ended';
  }
  button.onclick = async () => {
    if (active) { stop(); return; }
    active = true;
    generation += 1;
    const turn = generation;
    errorBox.hidden = true;
    transcript.replaceChildren();
    button.classList.add('active');
    button.setAttribute('aria-pressed', 'true');
    button.setAttribute('aria-label', 'End OpenAI Live conversation');
    status.textContent = 'Connecting to OpenAI…';
    try {
      connection = createLiveConnection(event => {
        if (turn !== generation) return;
        if (event.type === 'session.closed' || event.type === 'app.closed') {
          events?.stop(); reset(); status.textContent = 'Conversation ended'; return;
        }
        events.handle(event);
      }, error => {
        if (turn !== generation) return;
        events?.stop(); reset(); status.textContent = 'Tap to retry';
        errorBox.textContent = error.message; errorBox.hidden = false;
      });
      const current = connection;
      events = createLiveEvents(transcript, event => current.send(event), text => { status.textContent = text; });
      await current.connect();
    } catch (error) {
      if (turn !== generation) return;
      stop(); errorBox.textContent = error.message; errorBox.hidden = false;
    }
  };
  window.addEventListener('pagehide', stop);
  document.addEventListener('visibilitychange', () => { if (document.hidden) stop(); });
  return { panel, stop };
}
