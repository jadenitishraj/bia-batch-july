import { createLiveConnection } from './live-connection';
import { createLiveEvents } from './live-events';
import { animateMouth } from './live-avatar';
import './live.css';

export function createLiveAssistant() {
  const panel = document.createElement('section');
  panel.className = 'live-panel';
  panel.hidden = true;
  panel.innerHTML = `<div class="eyebrow">A LIVE CONVERSATION</div>
    <h1>Assistant Voice OpenAI Live</h1>
    <p>Speak naturally. You can interrupt and change your mind.</p>
    <button class="live-avatar" type="button" aria-label="Start OpenAI Live conversation" aria-pressed="false">
      <svg viewBox="0 0 200 200" aria-hidden="true">
        <radialGradient id="face" cx="36%" cy="28%" r="72%">
          <stop stop-color="#fff"/><stop offset="1" stop-color="#c6e0da"/>
        </radialGradient>
        <path fill="#245c57" d="M28 205 Q32 146 100 146 Q168 146 172 205"/>
        <path fill="#e78858" d="M66 141 Q100 162 134 141 L128 161 L95 175 L72 161Z"/>
        <path fill="none" stroke="#174741" stroke-width="9" d="M29 91 A71 71 0 0 1 171 91"/>
        <rect x="18" y="75" width="164" height="42" rx="15" fill="#286761"/>
        <rect x="33" y="31" width="134" height="123" rx="58" fill="url(#face)"/>
        <g fill="#163539"><ellipse cx="73" cy="85" rx="7" ry="10"/><ellipse cx="127" cy="85" rx="7" ry="10"/></g>
        <g fill="white"><circle cx="71" cy="81" r="2"/><circle cx="125" cy="81" r="2"/></g>
        <g fill="#f6b99f"><ellipse cx="61" cy="105" rx="9" ry="5"/><ellipse cx="139" cy="105" rx="9" ry="5"/></g>
        <g class="live-mouth">
          <path fill="#322338" d="M78 109 Q100 116 122 109 C121 137 79 137 78 109"/>
          <path fill="#fa8b93" d="M89 126 Q100 117 111 126 Q100 132 89 126"/>
        </g>
        <path fill="none" stroke="#174741" stroke-width="4" d="M169 109 Q170 135 137 135"/>
        <rect x="126" y="130" width="17" height="10" rx="5" fill="#174741"/>
      </svg>
    </button>
    <p class="live-status" role="status" aria-live="polite">Tap the avatar to start</p>
    <p class="live-hint">Audio goes to OpenAI. API usage is billed.<br>Tap again to stop. Sessions end after five minutes.</p>
    <div class="live-transcript" role="log" aria-label="Live voice conversation"></div>
    <p class="live-error" role="alert" hidden></p>`;
  const button = panel.querySelector('button');
  const mouth = button.querySelector('.live-mouth');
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
      }, stream => animateMouth(stream, mouth));
      const current = connection;
      events = createLiveEvents(transcript, text => { status.textContent = text; });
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
