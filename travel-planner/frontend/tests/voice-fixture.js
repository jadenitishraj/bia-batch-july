export async function fakeMicrophone(page) {
  await page.addInitScript(() => {
    window.voiceTracksStopped = 0;
    navigator.mediaDevices.getUserMedia = async () => ({
      getTracks: () => [{ stop() { window.voiceTracksStopped += 1; } }],
    });
    window.AudioContext = class {
      sampleRate = 16000;
      destination = {};
      audioWorklet = { async addModule() {} };
      async resume() {}
      async close() {}
      createMediaStreamSource() { return { connect() {}, disconnect() {} }; }
      currentTime = 0;
      createBuffer(channels, count, rate) { return { duration: count / rate, copyToChannel() {} }; }
      createBufferSource() {
        return { connect() {}, disconnect() {},
          start() { window.finishVoicePlayback = () => this.onended?.(); },
          stop() { this.onended?.(); },
        };
      }
    };
    window.AudioWorkletNode = class {
      port = {};
      constructor() { window.voiceCapture = this; }
      connect() {}
      disconnect() {}
    };
  });
}

export async function speakThenPause(page) {
  await page.evaluate(() => {
    // Half a second of voice, followed by six tenths of a second of silence.
    for (let i = 0; i < 5; i += 1) {
      window.voiceCapture.port.onmessage({ data: new Float32Array(1600).fill(0.1) });
    }
    for (let i = 0; i < 6; i += 1) {
      window.voiceCapture.port.onmessage({ data: new Float32Array(1600) });
    }
  });
}
