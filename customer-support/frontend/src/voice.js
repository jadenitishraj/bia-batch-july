import { startRecording } from './voice-recorder';
import { transcribe, askAssistant, synthesize } from './voice-api';
import { createSpeechPlayer } from './voice-player';

// Coordinate one conversation. React displays the callbacks below.
export function createVoiceSession({ onStatus, onTranscript, onError, onActive }) {
  let active = false;
  let generation = 0;
  let recording;
  let controller;
  let previewController;
  let player;
  let history = [];
  let messageId = 0;

  function stop() {
    active = false;
    generation += 1;
    controller?.abort();
    previewController?.abort();
    recording?.stop(false);
    recording = undefined;
    player?.stop();
    player = undefined;
    onActive(false);
    onStatus('Tap to start');
  }
  function fail(error, turn) {
    if (!active || turn !== generation) return;
    stop();
    onError(error.message || 'Voice connection failed. Please try again.');
  }
  async function listen(turn) {
    if (!active || turn !== generation) return;
    onStatus('Listening…');
    const id = ++messageId;
    onTranscript({ id, role: 'You', text: '…' });
    try {
      const next = await startRecording(wav => respond(wav, turn, id), error => fail(error, turn), async wav => {
        previewController = new AbortController();
        const text = await transcribe(wav, previewController.signal);
        if (active && turn === generation && recording && messageId === id) {
          onTranscript({ id, role: 'You', text });
        }
      });
      if (!active || turn !== generation) next.stop(false);
      else recording = next;
    } catch (error) { fail(error, turn); }
  }
  async function respond(wav, turn, id) {
    if (!active || turn !== generation) return;
    recording = undefined;
    previewController?.abort();
    controller = new AbortController();
    const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(180000)]);
    try {
      onStatus('Hearing your words…');
      const question = await transcribe(wav, signal);
      if (!active || turn !== generation) return;
      onTranscript({ id, role: 'You', text: question });
      onStatus('Thinking…');
      const answer = await askAssistant(question, history, signal);
      if (!active || turn !== generation) return;
      onTranscript({ id: ++messageId, role: 'Support', text: answer });
      history = [...history, { role: 'user', content: question },
        { role: 'assistant', content: answer }].slice(-10);
      onStatus('Preparing voice…');
      const speech = await synthesize(answer, signal);
      if (!active || turn !== generation) return;
      await player.play(speech, () => onStatus('Speaking…'));
      if (active && turn === generation) listen(turn);
    } catch (error) { fail(error, turn); }
  }
  function start() {
    if (active) return;
    active = true;
    generation += 1;
    onActive(true);
    onError('');
    try { player = createSpeechPlayer(); }
    catch (error) { fail(error, generation); return; }
    listen(generation);
  }
  return { start, stop };
}
