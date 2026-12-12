# Assistant Voice Local

This complete lesson adds local speech to the existing Travel Assistant.

Microphone → Parakeet → text → guarded travel agent → approved answer → Qwen → speaker.

The browser detects a roughly 600 ms pause, shows transcription previews, asks the
existing agent for a short answer, and plays Qwen audio chunks. It resumes listening
after playback. Tap the orb to stop. No text input is needed.

## Run

Follow [local model setup](../local-speech/README.md). Start the app backend on
port 8002, frontend on 5174, and the local MLX Audio server on 8765.
Models download separately and are not committed. Speech runs on Apple Silicon;
the travel agent still uses its configured LLM provider.

## Read in this order

1. `frontend/src/voice.js`: conversation loop.
2. `frontend/src/voice-recorder.js`: microphone and silence detection.
3. `frontend/src/voice-api.js`: STT, existing chat API, and TTS.
4. `frontend/src/voice-player.js`: streamed PCM playback.
5. `backend/app/travel_planner_chatbot/agent.py`: optional short voice answers.

The same tools and input/output checks remain in place. The browser only sends
an approved answer to Qwen. See [API contract](../local-speech/API.md).

Run frontend lint, tests, and build with the npm scripts. Run backend unittest
discovery from `travel-planner` with `PYTHONPATH=backend`.
The real-model browser test is opt-in using `VOICE_LIVE_AUDIO`; normal tests need
no model downloads or paid API calls.
