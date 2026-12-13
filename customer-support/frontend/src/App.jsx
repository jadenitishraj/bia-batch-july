import { useEffect, useRef, useState } from 'react';
import { useMicVAD, utils } from '@ricky0123/vad-react';
import OpenAI from 'openai';
import wasmLoader from 'onnxruntime-web/ort-wasm-simd-threaded.mjs?url';
import './voice.css';

// This SDK calls our local MLX server. 'local' is a placeholder, never a real API key.
const speech = new OpenAI({ baseURL: `${window.location.origin}/speech/v1`,
  apiKey: 'local', dangerouslyAllowBrowser: true, maxRetries: 0, timeout: 90000 });
const STT = 'mlx-community/parakeet-tdt-0.6b-v3';
const TTS = 'mlx-community/Qwen3-TTS-12Hz-0.6B-CustomVoice-8bit';

export default function App() {
  const [active, setActive] = useState(false);
  const [status, setStatus] = useState('Tap to start');
  const [messages, setMessages] = useState([]);
  const voice = useRef({ active: false, audio: null, request: null });
  // The package handles the microphone, silence detection, and speech segments.
  const vad = useMicVAD({ model: 'v5', startOnLoad: false, redemptionMs: 600,
    baseAssetPath: '/vad/', onnxWASMBasePath: '/vad/',
    ortConfig: ort => { ort.env.wasm.wasmPaths = { mjs: wasmLoader, wasm: '/vad/ort-wasm-simd-threaded.wasm' }; },
    onSpeechEnd: answer });

  async function answer(samples) {
    if (!voice.current.active) return;
    await vad.pause();
    const request = new AbortController();
    voice.current.request = request;
    setStatus('Thinking…');
    try {
      // 1. The voice package makes the WAV; the local speech SDK transcribes it.
      const file = new File([utils.encodeWAV(samples)], 'recording.wav', { type: 'audio/wav' });
      const { text } = await speech.audio.transcriptions.create({ model: STT, file, response_format: 'json' }, { signal: request.signal });
      // 2. Our Python backend receives text and returns the agent's text answer.
      const response = await fetch('/api/chat', { method: 'POST', signal: request.signal,
        headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ message: text, history: messages }) });
      const result = await response.json();
      if (!response.ok) throw new Error(typeof result.detail === 'string' ? result.detail : 'Please try again.');
      if (request.signal.aborted) return;
      setMessages(previous => [...previous, { role: 'user', content: text },
        { role: 'assistant', content: result.answer }].slice(-10));
      // 3. The local speech SDK turns the answer into audio for the browser to play.
      const sound = await speech.audio.speech.create({ model: TTS, input: result.answer,
        voice: 'Ryan', response_format: 'wav', lang_code: 'English', max_tokens: 512 }, { signal: request.signal });
      if (request.signal.aborted) return;
      const audio = new Audio(URL.createObjectURL(await sound.blob()));
      voice.current.audio = audio;
      audio.onended = () => { URL.revokeObjectURL(audio.src); if (voice.current.active) start(); };
      audio.onerror = () => { stop(); setStatus('Audio could not play. Please try again.'); };
      setStatus('Speaking…');
      await audio.play();
    } catch (error) { if (!request.signal.aborted) { stop(); setStatus(error.message); } }
  }
  async function start() {
    try {
      voice.current.active = true;
      setActive(true);
      await vad.start();
      if (!voice.current.active) { await vad.pause(); return; }
      setStatus('Listening…');
    } catch { stop(); setStatus('Allow microphone access, then try again.'); }
  }
  function stop() {
    voice.current.active = false;
    voice.current.request?.abort();
    voice.current.audio?.pause();
    vad.pause();
    setActive(false);
    setStatus('Tap to start');
  }
  useEffect(() => {
    const hidden = () => { if (document.hidden) stop(); };
    window.addEventListener('pagehide', stop);
    document.addEventListener('visibilitychange', hidden);
    return () => { window.removeEventListener('pagehide', stop); document.removeEventListener('visibilitychange', hidden); };
  });

  return <main className="voice-panel">
    <h1>Customer Support</h1><p>Speak, pause, and hear a short answer.</p>
    <button className={`voice-orb${active ? ' active' : ''}`} disabled={vad.loading || Boolean(vad.errored)}
      aria-label={active ? 'End voice conversation' : 'Start voice conversation'} aria-pressed={active}
      onClick={() => active ? stop() : start()}><span className="voice-globe">◎</span></button>
    <p className="voice-status" role="status">{vad.loading ? 'Loading voice package…' : vad.errored || status}</p>
    <div role="log" className="voice-transcript" aria-label="Voice conversation">
      {messages.map((message, i) => <p key={i}><strong>{message.role === 'user' ? 'You' : 'Support'}: </strong>{message.content}</p>)}
    </div>
  </main>;
}
