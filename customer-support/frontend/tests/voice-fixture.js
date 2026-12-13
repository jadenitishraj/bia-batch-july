// Mock only the voice package; SDK calls still use the real HTTP client.
export async function fakeMicrophone(page) {
  await page.route('**/node_modules/.vite/deps/@ricky0123_vad-react.js*', route => route.fulfill({
    contentType: 'text/javascript', body: `
      import React from '/node_modules/.vite/deps/react.js';
      function useMicVAD(options) {
        const [listening, setListening] = React.useState(false);
        window.submitSpeech = () => options.onSpeechEnd(new Float32Array(16000));
        return { loading: false, errored: false, listening,
          start: async () => { if (window.denyVoice) throw new Error('Denied'); setListening(true); },
          pause: async () => { window.voicePauses = (window.voicePauses || 0) + 1; setListening(false); } };
      }
      const utils = { encodeWAV: () => {
        const wav = new Uint8Array(44); wav.set([82,73,70,70]); wav.set([87,65,86,69],8); return wav.buffer;
      }};
      export { useMicVAD, utils };
      export default { useMicVAD, utils };
    `,
  }));
  await page.addInitScript(() => {
    window.Audio = class {
      constructor(src) { this.src = src; }
      async play() { window.finishVoicePlayback = () => this.onended?.(); }
      pause() {}
    };
  });
}

export async function speakThenPause(page) {
  await page.evaluate(() => window.submitSpeech());
}
