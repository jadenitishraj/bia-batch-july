# Customer Support: one voice request

A small React page and one Python backend file teach the whole flow:

**Record voice → Python → Parakeet → LangChain agent → Qwen → play the answer.**

## Read two files first

- `frontend/src/App.jsx`: record, send one request, display the transcript, play audio.
- `backend/main.py`: one agent and one `/api/voice` endpoint, with three numbered steps.

The remaining microphone files collect samples and encode a WAV. There is no
separate frontend agent coordinator, API wrapper, or streaming audio player.
There are no Travel Planner imports, tools, or deployment dependencies.

## Setup

Use an Apple Silicon Mac, Python 3.12, Node.js, and `uv`. From this folder:

```sh
uv venv --python 3.12 backend/.venv
uv pip install --python backend/.venv/bin/python -r backend/requirements.txt
cp .env.example .env
npm --prefix frontend ci
```

Put your authorized OpenAI key in `.env`. It stays in Python. The LangChain
support agent uses that configured LLM provider and can incur API charges.
Parakeet and Qwen inference run locally, without cloud speech-provider keys.

In `local-speech`, install and download the models:

```sh
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python download_models.py
sh start.sh
```

Weights total roughly 4.5 GB and stay in the Hugging Face cache outside Git.
Existing cached models are reused. Keep only one speech server on port 8765.
Run `.venv/bin/python check_models.py` in that folder to warm and check both models.

## Run

Start Python from `backend`:

```sh
.venv/bin/python -m uvicorn main:app --host 127.0.0.1 --port 8010
```

In another terminal, start React from `frontend` with `npm run dev`.
Open **http://127.0.0.1:5177**, click the orb, and allow microphone access.
Speak a short question and pause for about 600 milliseconds. Python returns
both transcript text and a complete WAV answer. The page plays it and listens again.
Tap the orb to stop. Hiding or leaving the page also stops capture and playback.

## Deliberate simplifications

This lesson buffers the answer audio instead of streaming PCM chunks. That makes
the frontend much shorter, but playback waits for the complete audio response.
The transcript appears when the request finishes; there are no partial previews.
Ask one question at a time. The microphone pauses during playback. Silence
recognition uses a basic audio-level threshold and a turn lasts at most 30 seconds.
The last five completed exchanges provide agent context until page refresh.

No customer account system, real policies, order lookup, or refund tools are
connected. The agent gives general guidance without claiming account actions.
See [API.md](API.md) for the single endpoint contract.

## Checks

Run backend unittest discovery from `backend` and the frontend npm lint, test,
and build scripts. The optional browser test uses `VOICE_LIVE_AUDIO` pointing
to a synthetic spoken WAV and calls the real running models and LLM provider.
No AWS deployment is involved.

Models: [Parakeet v3](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3)
(CC BY 4.0 weights), [Qwen3-TTS](https://github.com/QwenLM/Qwen3-TTS)
(Apache 2.0), and [MLX Audio](https://github.com/Neywa-Labs/mlx-audio).
