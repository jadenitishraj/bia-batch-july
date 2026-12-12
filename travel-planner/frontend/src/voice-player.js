// Qwen's speech tokenizer outputs 24 kHz mono audio. The API sends signed 16-bit PCM.
export function createSpeechPlayer() {
  const context = new AudioContext({ sampleRate: 24000 });
  const ready = context.resume();
  const sources = new Set();
  let closed = false;

  async function play(response, onFirstAudio) {
    await ready;
    const reader = response.body.getReader();
    let pending = new Uint8Array();
    let nextTime = context.currentTime;
    let finished = Promise.resolve();
    let started = false;
    try {
      while (!closed) {
        const { value, done } = await reader.read();
        if (done) break;
        const bytes = new Uint8Array(pending.length + value.length);
        bytes.set(pending);
        bytes.set(value, pending.length);
        const count = Math.floor(bytes.length / 2);
        pending = bytes.slice(count * 2);
        if (!count) continue;
        const view = new DataView(bytes.buffer);
        const samples = new Float32Array(count);
        for (let i = 0; i < count; i += 1) samples[i] = view.getInt16(i * 2, true) / 32768;
        const buffer = context.createBuffer(1, count, 24000);
        buffer.copyToChannel(samples, 0);
        const source = context.createBufferSource();
        source.buffer = buffer;
        source.connect(context.destination);
        sources.add(source);
        finished = new Promise(resolve => {
          source.onended = () => { sources.delete(source); source.disconnect(); resolve(); };
        });
        nextTime = Math.max(nextTime, context.currentTime + 0.08);
        source.start(nextTime);
        nextTime += buffer.duration;
        if (!started) { started = true; onFirstAudio(); }
      }
      if (!closed && (!started || pending.length)) throw new Error('Speech audio was incomplete. Please try again.');
      await finished;
    } finally { reader.releaseLock(); }
  }
  function stop() {
    closed = true;
    for (const source of sources) source.stop();
    sources.clear();
    context.close();
  }
  return { play, stop };
}
