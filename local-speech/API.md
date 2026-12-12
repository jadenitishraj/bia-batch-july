# Voice conversation contract

The existing `POST /api/chat` accepts one new optional field:

```json
{"message": "How are you?", "history": [], "voice": true}
```

`voice` is a strict boolean, defaulting to false. True requests a brief spoken
answer from the same agent and tools. It does not bypass validation or guardrails.
Existing text clients can omit it and retain their current behavior.

Success remains `{"answer": "...", "guardrails": {"allowed": true}}`.
Validation errors return 422, policy blocks return 400, and provider failures 503.
The voice browser sends only an approved answer to local TTS. It keeps the last
five completed exchanges in memory and clears them on refresh.

The browser calls the local MLX Audio API through Vite's `/speech` proxy:

- `POST /speech/v1/audio/transcriptions`: multipart WAV `file`, fixed Parakeet
  `model`, and `response_format=json`. Response: `{"text": "..."}`.
- `POST /speech/v1/audio/speech`: JSON fixed Qwen `model`, `input`, `voice=Ryan`,
  `lang_code=English`, `response_format=pcm`, `stream=true`,
  `streaming_interval=0.5`. Response: streamed 24 kHz mono signed 16-bit PCM.

The speech process binds to loopback only. No speech-provider key is required.
Only the existing travel agent calls its configured external LLM provider.
