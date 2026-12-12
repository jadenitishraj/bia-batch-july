// The browser calls our Python backend, never the models or LLM provider directly.
export async function transcribe(wav, signal) {
  const body = new FormData();
  body.append('file', wav, 'recording.wav');
  const response = await fetch('/api/transcribe', { method: 'POST', body, signal });
  if (!response.ok) throw new Error('Transcription unavailable. Check the backend and local speech server.');
  const { text } = await response.json();
  if (!text?.trim()) throw new Error('No speech detected. Please try again.');
  if (text.length > 4000) throw new Error('That turn was too long. Please try a shorter question.');
  return text.trim();
}

export async function askAssistant(message, history, signal) {
  const response = await fetch('/api/chat', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message, history }), signal,
  });
  const data = await response.json();
  if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'The support agent could not reply.');
  if (typeof data.answer !== 'string' || !data.answer.trim()) throw new Error('No answer was returned.');
  return data.answer;
}

export async function synthesize(text, signal) {
  const response = await fetch('/api/speech', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text }), signal,
  });
  if (!response.ok) throw new Error('Voice generation unavailable. Check the local speech server.');
  return response;
}
