export async function fakeLiveConnection(page) {
  await page.addInitScript(() => {
    window.liveTracksStopped = 0;
    window.livePeersClosed = 0;
    const track = { stopped: false, stop() { if (!this.stopped) window.liveTracksStopped += 1; this.stopped = true; } };
    navigator.mediaDevices.getUserMedia = async () => ({ getTracks: () => [track], getAudioTracks: () => [track] });
    window.RTCPeerConnection = class {
      iceGatheringState = 'complete';
      connectionState = 'new';
      constructor() { window.livePeer = this; }
      createDataChannel(label) {
        this.channel = {
          label, readyState: 'open', sent: [],
          send(data) { this.sent.push(JSON.parse(data)); },
          close() { this.readyState = 'closed'; this.onclose?.(); },
        };
        return this.channel;
      }
      addTrack() {}
      async createOffer() { return { type: 'offer', sdp: 'v=0\r\nm=audio 9 UDP/TLS/RTP/SAVPF 111\r\n' }; }
      async setLocalDescription(offer) { this.localDescription = offer; }
      async setRemoteDescription(answer) {
        this.remoteDescription = answer;
        queueMicrotask(() => this.channel.onmessage({ data: JSON.stringify({ type: 'session.started' }) }));
      }
      close() { window.livePeersClosed += 1; }
    };
    window.emitLiveEvent = event => window.livePeer.channel.onmessage({ data: JSON.stringify(event) });
  });
}

export async function emitLive(page, event) {
  await page.evaluate(value => window.emitLiveEvent(value), event);
}
