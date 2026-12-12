# Customer Support: four application files

**Speak → local transcription → text agent → local speech → listen again.**

Start with these four files:

| File | What students learn |
|---|---|
| `frontend/src/App.jsx` | Use voice packages, send text, and play the answer |
| `frontend/src/main.jsx` | Start React |
| `frontend/src/voice.css` | Style the page |
| `backend/main.py` | One LangChain agent and one text API |

There is no handwritten microphone recorder, WAV encoder, audio worker, or PCM
player. `@ricky0123/vad-react` captures speech, detects the pause, and encodes WAV.
The OpenAI JavaScript SDK calls **local MLX**, not OpenAI's cloud speech service.
The browser sends only text/history to Python. LangChain uses the backend's private
LLM key and returns a short text answer. The SDK asks local Qwen to speak it.

## Setup

Use an Apple Silicon Mac, Python 3.12, Node.js, and `uv`. From this folder:

```sh
uv venv --python 3.12 backend/.venv
uv pip install --python backend/.venv/bin/python -r backend/requirements.txt
cp .env.example .env
npm --prefix frontend ci
```

Put the authorized OpenAI key in `.env` for the LangChain agent. Keep it out of
React and Git. The frontend SDK uses a dummy `local` key only with the local
speech server. npm installs the voice package's browser assets automatically.
Package/config files and the small asset-copy setup script are setup, not lesson logic.

Install the speech runtime in `local-speech`:

```sh
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python download_models.py
sh start.sh
```

Parakeet and Qwen weights remain in the Hugging Face cache outside Git. Existing
cached weights are reused. Keep one MLX server on port 8765. Run
`.venv/bin/python check_models.py` from that folder to warm and check both models.

## Run

From `backend`, run `.venv/bin/python -m uvicorn main:app --host 127.0.0.1 --port 8010`.
From `frontend`, run `npm run dev`. Open **http://127.0.0.1:5177**.
Click the orb, allow the microphone, speak, and pause. After the answer plays,
listening resumes. Tap again to stop. Hiding or leaving the page also stops it.

The speech package detects a roughly 600 ms pause using a small Silero VAD model.
Parakeet recognizes the words; VAD only detects speech boundaries. The page keeps
the last five exchanges as text context. Ask one question at a time. This small
lesson buffers each WAV answer rather than implementing streamed PCM playback.
It shows the transcript after local transcription and the agent answer completes.

The support agent has no real account database, order tools, or refund access.
Its LLM provider can incur API charges; local speech inference uses laptop compute.
No AWS deployment or Travel Planner dependency is required.

See [API.md](API.md). Run backend unittest discovery and frontend lint, tests,
and build scripts. The optional `VOICE_LIVE_AUDIO` test uses a synthetic WAV and
real local speech models plus the configured LLM provider.

[React voice package](https://docs.vad.ricky0123.com/user-guide/react/),
[Parakeet v3](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3) (CC BY 4.0),
[Qwen3-TTS](https://github.com/QwenLM/Qwen3-TTS) (Apache 2.0).
