# Two voice interfaces, one travel agent

The text Travel Assistant remains available. Two separate panels add speech:

- **Assistant Voice Local**: Parakeet transcribes, the existing agent answers,
  and Qwen TTS streams the approved answer as audio.
- **Assistant Voice OpenAI Live**: GPT-Live uses a continuous WebRTC audio
  connection and delegates travel/document tasks to the existing agent.

Both panels have a start/stop orb, visible captions, and no input box.
The same eight tools remain available through the existing travel backend.
Voice mode adds an optional `voice: true` chat field to request short answers.
It does not replace the agent, tools, or existing chat validation.

## Run the demo

Start the backend and frontend as described in the project README. Use port 8002
for the backend and port 5174 for Vite. The backend reads its existing `.env`.

For local speech, follow [the local setup](../local-speech/README.md), then run:

```sh
cd ../local-speech
sh start.sh
```

Warm the local models before class with `.venv/bin/python check_models.py` in that
folder. Local speech uses Apple Silicon and about 4.5 GB of downloaded models.
Only speech runs locally: the travel agent still calls its configured LLM provider.

OpenAI Live needs the backend's existing `OPENAI_API_KEY` with GPT-Live access and
API billing. No extra speech process is needed. The default model is
`gpt-live-1.1`; set `OPENAI_LIVE_MODEL` on the backend to change it.
Keep the server key out of browser code. The backend performs the SDP exchange.

Open `http://127.0.0.1:5174`, select a voice panel, and click its orb. Allow
microphone access. Use headphones when comparing the modes in class.

## Small files to explain in class

| File | Purpose |
|---|---|
| `frontend/src/voice.js` | Local conversation loop and visible transcript |
| `frontend/src/voice-recorder.js` | Microphone, silence threshold, and previews |
| `frontend/src/voice-api.js` | Call local STT, the existing agent, and local TTS |
| `frontend/src/voice-player.js` | Play PCM chunks as they arrive |
| `frontend/src/live.js` | Live panel and start/stop state |
| `frontend/src/live-connection.js` | WebRTC, audio, and connection lifecycle |
| `frontend/src/live-events.js` | Captions and delegation to the existing agent |
| `backend/app/shared/live.py` | Server-only OpenAI session creation |

For local mode, a roughly 600 ms pause ends a turn. Periodic local
re-transcriptions provide transcript previews. The microphone pauses during the
answer, then resumes. For Live, OpenAI handles turn-taking and interruptions;
its captions arrive over the data channel. A delegation request has an ID and
timing, so the app supplies the relevant transcript and context itself.

## Compare fairly

Measure from the end of the spoken question to the first audible answer. Keep
the question, tool requirements, network, and model warm-up comparable. Live may
acknowledge a task before the tool result is ready, so distinguish acknowledgment
latency from the time to a useful answer. Timings from different sample sentences
are not a head-to-head benchmark.

Local speech has no cloud speech fee but uses laptop compute. The agent's LLM
still has API usage. OpenAI Live sends audio to OpenAI and has additional usage
charges. It closes after five minutes, and the UI stops capture when hidden or
when navigating away. Its native speech is not the same buffered output-validation
pipeline as local mode; delegated tool results retain the existing guardrails.

See [the API contract](../local-speech/API.md) and the
[38-slide lesson](../presentations/Speech_Interfaces_Local_and_Live.html).

Official sources: [GPT-Live WebRTC](https://developers.openai.com/api/docs/guides/voice-webrtc?api=live),
[delegation](https://developers.openai.com/api/docs/guides/live-delegation), and
[session lifecycle](https://developers.openai.com/api/docs/guides/live-conversations).
