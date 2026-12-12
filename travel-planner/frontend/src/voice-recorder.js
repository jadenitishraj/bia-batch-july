import { encodeWav } from './speech-audio';

// Local energy-based silence detection. About 600 ms of silence ends a turn.
export async function startRecording(onComplete, onError, onPartial) {
  const context = new AudioContext();
  let stream;
  try {
    await context.resume();
    stream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: true, noiseSuppression: true, channelCount: 1 },
    });
    await context.audioWorklet.addModule(new URL('./voice-capture.js', import.meta.url));
  } catch {
    stream?.getTracks().forEach(track => track.stop());
    await context.close();
    throw new Error('Microphone unavailable. Allow microphone access, then try again.');
  }
  let source;
  let capture;
  try {
    source = context.createMediaStreamSource(stream);
    capture = new AudioWorkletNode(context, 'voice-capture');
    source.connect(capture);
    capture.connect(context.destination);
  } catch {
    stream.getTracks().forEach(track => track.stop());
    await context.close();
    throw new Error('Audio capture could not start. Please try Chrome and allow microphone access.');
  }
  const chunks = [];
  let stopped = false;
  let speechMs = 0;
  let totalSamples = 0;
  let silenceMs = 0;
  let lastPreview = performance.now();
  let previewBusy = false;
  const minimumSpeechMs = 150; // Keep short replies such as "yes" or "no".

  function wav() {
    const samples = new Float32Array(totalSamples);
    let offset = 0;
    for (const chunk of chunks) { samples.set(chunk, offset); offset += chunk.length; }
    return encodeWav(samples, context.sampleRate);
  }
  async function stop(send = true) {
    if (stopped) return;
    stopped = true;
    clearTimeout(limit);
    capture.port.onmessage = null;
    source.disconnect();
    capture.disconnect();
    stream.getTracks().forEach(track => track.stop());
    await context.close();
    if (!send) return;
    if (speechMs < minimumSpeechMs) { onError(new Error('No speech detected. Start again when ready.')); return; }
    try { await onComplete(wav()); } catch (error) { onError(error); }
  }
  const limit = setTimeout(() => stop(), 30000);
  capture.onprocessorerror = () => {
    stop(false);
    onError(new Error('Microphone audio processing stopped. Please start again.'));
  };
  capture.port.onmessage = async event => {
    if (stopped) return;
    const samples = event.data;
    chunks.push(samples);
    totalSamples += samples.length;
    const duration = samples.length / context.sampleRate * 1000;
    const energy = Math.sqrt(samples.reduce((sum, sample) => sum + sample * sample, 0) / samples.length);
    if (energy > 0.02) { speechMs += duration; silenceMs = 0; }
    else silenceMs += duration;
    if (speechMs >= minimumSpeechMs && silenceMs >= 600) { stop(); return; }
    if (onPartial && speechMs >= minimumSpeechMs && !previewBusy && performance.now() - lastPreview > 1500) {
      lastPreview = performance.now();
      previewBusy = true;
      try { await onPartial(wav()); } catch { /* The final transcription can still succeed. */ }
      finally { previewBusy = false; }
    }
  };
  return { stop };
}
