export async function fakeLiveConnection(page) {
  await page.addInitScript(() => {
    window.liveTracksStopped = 0;
    window.livePeersClosed = 0;
    const track = { stopped: false, stop() { if (!this.stopped) window.liveTracksStopped += 1; this.stopped = true; } };
    navigator.mediaDevices.getUserMedia = async () => ({ getTracks: () => [track], getAudioTracks: () => [track] });
    class Channel extends EventTarget {
      readyState = 'connecting';
      sent = [];
      send(data) { this.sent.push(JSON.parse(data)); }
      close() { this.readyState = 'closed'; this.dispatchEvent(new Event('close')); }
    }
    window.RTCPeerConnection = class extends EventTarget {
      connectionState = 'new';
      constructor() { super(); window.livePeer = this; }
      createDataChannel(label) { this.channel = new Channel(); this.channel.label = label; return this.channel; }
      addTrack() {}
      async createOffer() { return { type: 'offer', sdp: 'v=0\r\nm=audio 9 UDP/TLS/RTP/SAVPF 111\r\n' }; }
      async setLocalDescription(offer) { this.localDescription = offer; }
      async setRemoteDescription(answer) {
        this.remoteDescription = answer;
        this.connectionState = 'connected';
        this.channel.readyState = 'open';
        this.channel.dispatchEvent(new Event('open'));
        this.dispatchEvent(new Event('connectionstatechange'));
        queueMicrotask(() => window.emitLiveEvent({ type: 'session.started' }));
      }
      close() { this.connectionState = 'closed'; window.livePeersClosed += 1; }
    };
    window.emitLiveEvent = event => window.livePeer.channel.dispatchEvent(
      new MessageEvent('message', { data: JSON.stringify(event) }));
  });
}

export async function emitLive(page, event) {
  await page.evaluate(value => window.emitLiveEvent(value), event);
}
