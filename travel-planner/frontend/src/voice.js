import { startRecording } from './voice-recorder';
import { transcribe, askAssistant, synthesize } from './voice-api';
import { createSpeechPlayer } from './voice-player';
import './voice.css';

export function createVoiceAssistant() {
  const panel = document.createElement('section');
  panel.className = 'voice-panel';
  panel.hidden = true;
  panel.innerHTML = `<div class="eyebrow">A CONVERSATION, NOT A FORM</div>
    <h1>Assistant Voice Local</h1>
    <p>Talk through your next trip.</p>
    <button class="voice-orb" type="button" aria-label="Start voice conversation" aria-pressed="false">
      <span class="voice-globe" aria-hidden="true">◎</span>
    </button>
    <p class="voice-status" role="status" aria-live="polite">Tap to start</p>
    <p class="voice-hint">Pause briefly to send your turn.<br>Tap again to end the conversation.</p>
    <div class="voice-transcript" role="log" aria-label="Voice conversation"></div>
    <p class="voice-error" role="alert" hidden></p>`;
  const button = panel.querySelector('button');
  const status = panel.querySelector('.voice-status');
  const errorBox = panel.querySelector('.voice-error');
  const transcript = panel.querySelector('.voice-transcript');
  let active = false;
  let generation = 0;
  let recording;
  let controller;
  let player;
  let history = [];
  let previewController;
  let currentWords;

  function addWords(role, words) {
    const line = document.createElement('p');
    const label = document.createElement('strong');
    label.textContent = `${role}: `;
    const text = document.createElement('span');
    text.textContent = words;
    line.append(label, text);
    transcript.append(line);
    return text;
  }

  function setStatus(text) { status.textContent = text; }
  function stop() {
    active = false;
    generation += 1;
    controller?.abort();
    previewController?.abort();
    recording?.stop(false);
    recording = undefined;
    player?.stop();
    player = undefined;
    button.classList.remove('active');
    button.setAttribute('aria-pressed', 'false');
    button.setAttribute('aria-label', 'Start voice conversation');
    setStatus('Tap to start');
  }
  function fail(error, turn) {
    if (!active || turn !== generation) return;
    stop();
    errorBox.textContent = error.message || 'Voice connection failed. Please try again.';
    errorBox.hidden = false;
  }
  async function listen(turn) {
    if (!active || turn !== generation) return;
    setStatus('Listening…');
    const words = addWords('You', '…');
    currentWords = words;
    try {
      const next = await startRecording(wav => respond(wav, turn), error => fail(error, turn), async wav => {
        previewController = new AbortController();
        const text = await transcribe(wav, previewController.signal);
        if (active && turn === generation && recording && currentWords === words) words.textContent = text;
      });
      if (!active || turn !== generation) next.stop(false);
      else recording = next;
    } catch (error) { fail(error, turn); }
  }
  async function respond(wav, turn) {
    if (!active || turn !== generation) return;
    recording = undefined;
    previewController?.abort();
    controller = new AbortController();
    const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(180000)]);
    try {
      setStatus('Hearing your words…');
      const question = await transcribe(wav, signal);
      if (!active || turn !== generation) return;
      currentWords.textContent = question;
      setStatus('Thinking…');
      const answer = await askAssistant(question, history, signal);
      if (!active || turn !== generation) return;
      addWords('Travel Assistant', answer);
      setStatus('Preparing voice…');
      const speech = await synthesize(answer, signal);
      if (!active || turn !== generation) return;
      history = [...history, { role: 'user', content: question },
        { role: 'assistant', content: answer }].slice(-10);
      await player.play(speech, () => setStatus('Speaking…'));
      if (active && turn === generation) listen(turn);
    } catch (error) { fail(error, turn); }
  }
  button.onclick = () => {
    if (active) { stop(); return; }
    active = true;
    generation += 1;
    try { player = createSpeechPlayer(); }
    catch (error) { fail(error, generation); return; }
    errorBox.hidden = true;
    button.classList.add('active');
    button.setAttribute('aria-pressed', 'true');
    button.setAttribute('aria-label', 'End voice conversation');
    listen(generation);
  };
  window.addEventListener('pagehide', stop);
  document.addEventListener('visibilitychange', () => { if (document.hidden) stop(); });
  return { panel, stop };
}
