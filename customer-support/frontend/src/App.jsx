import { useEffect, useRef, useState } from 'react';
import { startRecording } from './voice-recorder';
import './voice.css';

export default function App() {
  const [active, setActive] = useState(false);
  const [status, setStatus] = useState('Tap to start');
  const [messages, setMessages] = useState([]);
  const history = useRef([]);

  useEffect(() => {
    if (!active) return;
    const controller = new AbortController();
    let recording;
    let audio;
    function fail(error) {
      if (controller.signal.aborted) return;
      setStatus(error.message);
      setActive(false);
    }
    async function listen() {
      if (controller.signal.aborted) return;
      setStatus('Listening…');
      const next = await startRecording(respond, fail);
      if (controller.signal.aborted) next.stop(false);
      else recording = next;
    }
    async function respond(wav) {
      try {
        setStatus('Thinking…');
        const body = new FormData();
        body.append('file', wav, 'recording.wav');
        body.append('history', JSON.stringify(history.current.slice(-10)));
        const response = await fetch('/api/voice', { method: 'POST', body, signal: controller.signal });
        const result = await response.json();
        if (!response.ok) throw new Error(typeof result.detail === 'string' ? result.detail : 'Please try again.');
        if (controller.signal.aborted) return;
        history.current.push({ role: 'user', content: result.question }, { role: 'assistant', content: result.answer });
        setMessages([...history.current].slice(-10));
        audio = new Audio(`data:audio/wav;base64,${result.audio}`);
        audio.onended = () => listen().catch(fail);
        audio.onerror = () => fail(new Error('Audio could not play. Please try again.'));
        setStatus('Speaking…');
        await audio.play();
      } catch (error) { fail(error); }
    }
    listen().catch(fail);
    const stop = () => setActive(false);
    const hidden = () => { if (document.hidden) stop(); };
    window.addEventListener('pagehide', stop);
    document.addEventListener('visibilitychange', hidden);
    return () => {
      controller.abort();
      recording?.stop(false);
      audio?.pause();
      window.removeEventListener('pagehide', stop);
      document.removeEventListener('visibilitychange', hidden);
    };
  }, [active]);

  return <main className="voice-panel">
    <h1>Customer Support</h1>
    <p>Speak, pause, and hear a short answer.</p>
    <button className={`voice-orb${active ? ' active' : ''}`} aria-pressed={active}
      aria-label={active ? 'End voice conversation' : 'Start voice conversation'}
      onClick={() => { setStatus('Tap to start'); setActive(!active); }}><span className="voice-globe">◎</span></button>
    <p className="voice-status" role="status">{status}</p>
    <div className="voice-transcript" role="log" aria-label="Voice conversation">
      {messages.map((message, i) => <p key={i}><strong>{message.role === 'user' ? 'You' : 'Support'}: </strong>{message.content}</p>)}
    </div>
  </main>;
}
