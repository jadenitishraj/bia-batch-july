import { useEffect, useRef, useState } from 'react';
import { createVoiceSession } from './voice';
import './voice.css';

export default function App() {
  const session = useRef();
  const [active, setActive] = useState(false);
  const [status, setStatus] = useState('Tap to start');
  const [error, setError] = useState('');
  const [messages, setMessages] = useState([]);

  useEffect(() => {
    session.current = createVoiceSession({
      onActive: setActive, onStatus: setStatus, onError: setError,
      onTranscript: message => setMessages(previous => {
        const exists = previous.some(item => item.id === message.id);
        return exists ? previous.map(item => item.id === message.id ? message : item)
          : [...previous, message].slice(-20);
      }),
    });
    const stop = () => session.current.stop();
    const hidden = () => { if (document.hidden) stop(); };
    window.addEventListener('pagehide', stop);
    document.addEventListener('visibilitychange', hidden);
    return () => {
      stop();
      window.removeEventListener('pagehide', stop);
      document.removeEventListener('visibilitychange', hidden);
    };
  }, []);

  return <main className="voice-panel">
    <div className="eyebrow">A LITTLE HELP, SPOKEN SIMPLY</div>
    <h1>Customer Support</h1>
    <p>Tell us what you need help with.</p>
    <button className={`voice-orb${active ? ' active' : ''}`} type="button"
      aria-label={active ? 'End voice conversation' : 'Start voice conversation'} aria-pressed={active}
      onClick={() => active ? session.current.stop() : session.current.start()}>
      <span className="voice-globe" aria-hidden="true">◎</span>
    </button>
    <p className="voice-status" role="status" aria-live="polite">{status}</p>
    <p className="voice-hint">Pause briefly to send your turn.<br />Tap again to end the conversation.</p>
    <div className="voice-transcript" role="log" aria-label="Voice conversation">
      {messages.map(message => <p key={message.id}><strong>{message.role}: </strong>{message.text}</p>)}
    </div>
    {error && <p className="voice-error" role="alert">{error}</p>}
  </main>;
}
