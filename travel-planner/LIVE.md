# OpenAI Live: a small teaching example

The new voice backend is one 60-line file: `backend/app/shared/live.py`.
The existing text agent, tools, and guardrails stay unchanged except for the
optional short-answer voice flag.

## Read top to bottom

1. `create_live_session` receives the browser's connection offer.
2. It creates an OpenAI Live session with the private backend API key.
3. It attaches Python to that same session and starts `answer_questions`.
4. `answer_questions` collects the spoken question from transcript events.
5. On delegation, it calls the existing guarded `/api/chat` Python function.
6. It sends the answer back to OpenAI, which speaks it through WebRTC.

There are no extra Live classes or agent-helper files. The import of `chat`
inside the listener runs after the app has started, avoiding a circular import.
Calling that Python function reuses the endpoint's validation and guardrails;
it does not make another HTTP request to our own server.

## Frontend

`live.js` is the panel. `live-connection.js` uses the official OpenAI
`OpenAILiveWebRTC` helper for connection setup and typed events; the app supplies
microphone input, speaker output, and the backend exchange callback.
`live-events.js` displays captions. The browser never calls `/api/chat` for
Live work. Python owns agent calls. Local models belong only to Customer Support.

## How the mouth moves

Tap the face to start or stop. In `live-connection.js` the assistant's incoming
audio goes to the speakers and to `animateMouth` in `live-avatar.js`. Each frame,
the browser measures the sound and stretches the smile vertically. Silence
returns it to a small smile. The microphone never drives the mouth. This uses
the existing Live audio, with no additional model or speech request.

## Run

Start the app backend on 8002 and frontend on 5174 as described in the README.
Set `OPENAI_API_KEY` privately on the backend. `OPENAI_LIVE_MODEL` defaults to
`gpt-live-1.1`. The existing agent uses its existing model configuration.
No local speech server and no AWS deployment are needed.

## Contract

`POST /api/live/session` accepts `{"sdp":"<WebRTC offer>"}` from localhost:5174
or 127.0.0.1:5174. The SDP string is limited to 64 KiB; invalid input returns 422.
Success is 201 with `{"transport":{"type":"webrtc","sdp":"<answer>"}}`.
The session ID stays in Python. Connection failures return a safe 503 message.
API keys and provider error bodies never reach the browser.

## Classroom scope

Ask one travel question and let its answer finish before the next. The listener
processes delegated questions in order and keeps the last five completed
exchanges as agent context. It preserves the existing chat input/output checks.

This small example deliberately omits replay recovery, correction cancellation,
reconnects, and a separate server-shutdown manager. It does not demonstrate those
production features. Tap the avatar again to end the provider session. The browser also
sends close when hidden, when leaving the panel, or after five minutes. Python's
listener releases its socket after five minutes or when the session ends.
Native OpenAI audio is not buffered through the text agent's output validator.

[OpenAI server connection documentation](https://developers.openai.com/api/docs/guides/voice-server-controls?api=live)

The browser helper is imported from `openai/live/webrtc` (OpenAI SDK 7.73.0).
It owns WebRTC negotiation and event decoding. We keep only application wiring
and the explicit provider-close command. No API key is supplied to the browser
helper: the existing Python endpoint performs the authenticated session setup.

[Official browser helper guide](https://github.com/openai/openai-node/blob/main/docs/webrtc.md)
