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

## OpenAI Live connection

`POST /api/live/session` takes JSON `{"sdp": "<WebRTC audio offer>"}`.
It accepts browser origins `http://127.0.0.1:5174` and `http://localhost:5174`.
The actual request body is limited to 64 KiB, and invalid offers return 422.

The backend uses its existing `OPENAI_API_KEY` to call OpenAI's
`POST /v1/live/sessions`. `OPENAI_LIVE_MODEL` optionally overrides the default
`gpt-live-1.1`. Model, instructions, storage, and delegation settings are server-owned.
The browser receives only a session ID and SDP answer, with status 201.
It never receives the permanent API key. Upstream access/billing failures return
a safe 503 message, and network/response failures return 502.

The WebRTC media tracks carry audio directly between the browser and OpenAI.
The data channel receives `session.input_transcript.delta`,
`session.output_transcript.delta`, and `session.delegation.created`.
The last event contains an ID and timing, not the question text. The app maintains
captions and conversation context, calls the existing guarded `/api/chat` API,
and sends an approved result using `session.commentary.append` and the matching
`delegation_id`. Duplicate and superseded requests do not speak stale results.

Stopping sends `session.close`, stops the microphone immediately, and waits for
`session.closed` before releasing the transport, with a timeout fallback. Sessions
also close after five minutes and when leaving or hiding the page.

Native Live speech follows the session policy and OpenAI's moderation. It is not
buffered through the text endpoint's output validator before playback. Delegated
tool answers still pass the existing input and output checks. Live can rephrase
the approved backend result rather than read it word for word.
