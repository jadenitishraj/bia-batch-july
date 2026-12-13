import { OpenAILiveWebRTC } from 'openai/live/webrtc';

// The SDK handles the peer connection, SDP negotiation, and incoming events.
export function createLiveConnection(onEvent, onError, onAudio) {
  const live = new OpenAILiveWebRTC();
  const audio = new Audio();
  let microphone;
  let stopAnimation;
  let stopped = false;
  let closing = false;
  let sessionTimer;
  let closeTimer;

  function stopPlayback() {
    audio.pause();
    audio.srcObject = null;
    stopAnimation?.();
    stopAnimation = null;
  }
  function cleanup() {
    if (stopped) return;
    stopped = true;
    clearTimeout(sessionTimer);
    clearTimeout(closeTimer);
    microphone?.getTracks().forEach(track => track.stop());
    stopPlayback();
    live.close();
  }
  function fail(error) {
    if (stopped || closing) return;
    cleanup();
    onError(error);
  }
  function close() {
    if (stopped || closing) return;
    closing = true;
    microphone?.getTracks().forEach(track => track.stop());
    stopPlayback();
    if (live.state !== 'connected') { cleanup(); return; }
    live.send({ type: 'session.close' });
    closeTimer = setTimeout(() => { cleanup(); onEvent({ type: 'app.closed' }); }, 15000);
  }
  live.onEvent(event => {
    if (event.type === 'session.started') sessionTimer = setTimeout(close, 300000);
    if (event.type === 'session.closed') cleanup();
    if (event.type === 'error') { fail(new Error('OpenAI Live reported an error. Please try again.')); return; }
    if (!closing || event.type === 'session.closed') onEvent(event);
  });
  live.onConnectionEvent(event => {
    if (event.type === 'closed' && event.reason === 'remote') fail(new Error('The Live connection ended. Start again to reconnect.'));
    if (event.type === 'error' && event.fatal) fail(new Error('The Live audio connection failed. Please try again.'));
  });
  live.peerConnection.addEventListener('track', event => {
    if (stopped || closing) return;
    stopPlayback();
    audio.srcObject = new MediaStream([event.track]);
    audio.play().catch(() => fail(new Error('Click Start again to allow audio playback.')));
    stopAnimation = onAudio(audio.srcObject);
  });

  async function connect() {
    try {
      // This browser API asks permission and opens the microphone.
      microphone = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
      if (stopped) { microphone.getTracks().forEach(track => track.stop()); return; }
      microphone.getTracks().forEach(track => live.peerConnection.addTrack(track, microphone));
      // Give the SDK our existing backend's connection-offer exchange.
      await live.connect({ exchangeSdp: async (sdp, { signal }) => {
        const response = await fetch('/api/live/session', { method: 'POST',
          headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ sdp }), signal });
        const result = await response.json();
        if (!response.ok) throw new Error(typeof result.detail === 'string' ? result.detail : 'Live could not connect.');
        return result.transport.sdp;
      } });
    } catch (error) {
      fail(new Error(error.name === 'NotAllowedError' ? 'Allow microphone access, then start again.' : error.cause?.message || error.message));
    }
  }
  return { connect, close };
}
