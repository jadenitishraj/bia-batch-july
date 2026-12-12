const STT = 'mlx-community/parakeet-tdt-0.6b-v3';
const TTS = 'mlx-community/Qwen3-TTS-12Hz-0.6B-CustomVoice-8bit';

export async function transcribe(wav, signal) {
  const body = new FormData();
  body.append('file', wav, 'recording.wav');
  body.append('model', STT);
  body.append('response_format', 'json');
  const response = await fetch('/speech/v1/audio/transcriptions', { method: 'POST', body, signal });
  if (!response.ok) throw new Error('Transcription unavailable. Check the local speech server.');
  const { text } = await response.json();
  if (!text?.trim()) throw new Error('No speech detected. Please try again.');
  if (text.length > 4000) throw new Error('That turn was too long. Please try a shorter question.');
  return text.trim();
}

export async function askAssistant(message, history, signal) {
  const response = await fetch('/api/chat', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message, history, voice: true }), signal,
  });
  const data = await response.json();
  if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'The assistant could not reply.');
  if (data.guardrails?.allowed !== true || typeof data.answer !== 'string' || !data.answer.trim()) {
    throw new Error('The assistant could not provide an approved answer.');
  }
  return data.answer;
}

export async function synthesize(text, signal) {
  if (text.length > 4000) throw new Error('The spoken answer was too long. Please ask a narrower question.');
  const response = await fetch('/speech/v1/audio/speech', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ model: TTS, input: text, voice: 'Ryan', lang_code: 'English',
      response_format: 'pcm', stream: true, streaming_interval: 0.5, max_tokens: 512 }),
    signal,
  });
  if (!response.ok) throw new Error('Voice generation unavailable. Check the local speech server.');
  return response;
}
