// WebRTC carries audio. The browser displays captions; Python handles agent requests.
export function createLiveConnection(onEvent, onError) {
  const peer = new RTCPeerConnection();
  const audio = new Audio();
  audio.autoplay = true;
  const events = peer.createDataChannel('oai-events');
  const controller = new AbortController();
  let microphone;
  let ready = false;
  let stopped = false;
  let closing = false;
  let closeTimer;
  let sessionTimer;
  let startupTimer;

  function send(event) {
    if (!stopped && events.readyState === 'open') events.send(JSON.stringify(event));
  }
  function cleanup() {
    if (stopped) return;
    stopped = true;
    clearTimeout(closeTimer);
    clearTimeout(sessionTimer);
    clearTimeout(startupTimer);
    controller.abort();
    microphone?.getTracks().forEach(track => track.stop());
    audio.pause();
    audio.srcObject = null;
    events.close();
    peer.close();
  }
  function fail(message) {
    if (stopped || closing) return;
    cleanup();
    onError(new Error(message));
  }
  function close() {
    if (stopped || closing) return;
    closing = true;
    microphone?.getTracks().forEach(track => track.stop());
    audio.pause();
    if (!ready || events.readyState !== 'open') { cleanup(); return; }
    send({ type: 'session.close' });
    closeTimer = setTimeout(() => {
      cleanup();
      onEvent({ type: 'app.closed', confirmed: false });
    }, 15000);
  }
  events.onmessage = ({ data }) => {
    let event;
    try { event = JSON.parse(data); } catch { return; }
    if (event.type === 'session.started') {
      ready = true;
      clearTimeout(startupTimer);
      sessionTimer = setTimeout(close, 300000);
    }
    if (event.type === 'session.closed') cleanup();
    if (event.type === 'error') {
      fail('OpenAI Live reported a session error. Check API access and try again.');
      return;
    }
    if (!closing || event.type === 'session.closed') onEvent(event);
  };
  events.onclose = () => fail('The Live connection was interrupted. Start again to reconnect.');
  peer.onconnectionstatechange = () => {
    if (peer.connectionState === 'failed') fail('The live audio connection failed. Check your network.');
  };
  peer.ontrack = event => {
    if (stopped || closing) return;
    audio.srcObject = new MediaStream([event.track]);
    audio.play().catch(() => fail('Audio playback was blocked. Click Start again to allow playback.'));
  };

  async function connect() {
    try {
      startupTimer = setTimeout(() => fail('OpenAI Live took too long to connect. Please try again.'), 30000);
      // navigator is built into the browser. We do not import or install it.
      // mediaDevices.getUserMedia asks permission and opens a live microphone stream.
      microphone = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
      if (stopped || closing) { microphone.getTracks().forEach(track => track.stop()); return; }
      // Attach the microphone audio to WebRTC so it can stream to OpenAI.
      microphone.getAudioTracks().forEach(track => peer.addTrack(track, microphone));
      await peer.setLocalDescription(await peer.createOffer());
      if (peer.iceGatheringState !== 'complete') {
        await new Promise((resolve, reject) => {
          const timer = setTimeout(() => reject(new Error('Could not establish an audio connection.')), 10000);
          peer.addEventListener('icegatheringstatechange', function check() {
            if (peer.iceGatheringState !== 'complete') return;
            clearTimeout(timer);
            peer.removeEventListener('icegatheringstatechange', check);
            resolve();
          });
        });
      }
      if (stopped || closing) return;
      const response = await fetch('/api/live/session', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ sdp: peer.localDescription.sdp }), signal: controller.signal,
      });
      const result = await response.json();
      if (!response.ok) throw new Error(typeof result.detail === 'string' ? result.detail : 'OpenAI Live could not connect.');
      if (stopped || closing) return;
      await peer.setRemoteDescription({ type: 'answer', sdp: result.transport.sdp });
      // The HTTP request starts the session; do not send session.start here.
    } catch (error) {
      if (stopped || closing) return;
      fail(error.name === 'NotAllowedError' ? 'Allow microphone access, then start again.' : error.message);
    }
  }
  return { connect, close };
}
