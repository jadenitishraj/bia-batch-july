# Assistant Voice OpenAI Live

A complete voice interface around the existing travel agent. No local speech
models or MLX process are needed for this mode.

## Follow one request

1. Browser asks for microphone access and posts its WebRTC offer to Python.
2. Python creates an OpenAI Live session using its private API key and attaches
   a server WebSocket to that session before returning the connection answer.
3. Browser and OpenAI exchange audio directly through WebRTC.
4. Python receives transcript fragments and delegation events on its socket.
5. Python calls the existing travel agent, validates its answer, and returns the
   approved facts to the matching Live delegation. OpenAI speaks the result.

The browser displays captions. It never calls the chat route for Live work and
never decides which tools should run. The existing agent still owns its tools.
A greeting can be answered by OpenAI without agent delegation.

## API contract

`POST /api/live/session` accepts JSON `{"sdp": "<WebRTC audio offer>"}` from
`http://127.0.0.1:5174` or `http://localhost:5174`. Maximum body size: 64 KiB.
Success: 201 with `{"session":{"id":"..."},"transport":{"type":"webrtc","sdp":"..."}}`.
The response is returned only after the Python sideband is attached.

Invalid origin: 403. Invalid offer: 422. Too large: 413. Missing key or upstream
access failure: 503. Provider/network/sideband failure: a safe 502/503 message.
Neither provider bodies nor API keys are returned to the browser.

Session settings are server-owned: `OPENAI_API_KEY`, optional `OPENAI_LIVE_MODEL`
(default `gpt-live-1.1`), short replies, existing policy, and client delegation.
Here “client delegation” means our application handles the task; Python is the
executor, not the browser. The sideband uses the same session and project key.
It does not start a second voice session.

The browser sends `session.close` when stopped, hidden, or navigated away.
The microphone stops immediately. Python cleans up session work on closure,
and a five-minute server limit bounds abandoned sessions.

## Checks and limits

Delegated requests keep existing input and output guardrails. Duplicate replayed
events do not run the agent twice; superseded results must not be spoken.
Python sends only approved results back as commentary. Native OpenAI speech is
not buffered through the text agent's output validator before playback.

The browser tests verify captions and microphone cleanup, and explicitly verify
that Live never calls `/api/chat`. Backend tests cover delegation and lifecycle.
A real API session test is separate from deterministic regression tests and
uses paid OpenAI usage. No AWS deployment is required or triggered.

[OpenAI sideband documentation](https://developers.openai.com/api/docs/guides/voice-server-controls?api=live)

## Verified teaching checks

The isolated OpenAI-only branch passes 74 backend tests, nine browser tests,
frontend lint, and the production build. A real WebRTC greeting produced speech
and confirmed session closure while the browser made zero chat requests.
Unit tests separately exercise replay, corrections, policy checks, timeouts,
and disconnect/shutdown cleanup. Native audio testing is additional evidence,
not a replacement for those deterministic checks.

Canceling a delegated task discards its late result. Python cannot forcibly
stop a synchronous tool call already running in a worker thread. The existing
travel lookup tools do not perform bookings or account writes.

A real flight request also completed: native delegation reached Python, Python
returned commentary, OpenAI produced the spoken response, and session closure
was confirmed. The browser made zero `/api/chat` requests throughout that test.
