# Customer Support Voice

A small teaching project: speak to a customer-support agent and hear its reply.
The frontend is React. The backend is Python and LangChain. There are no Travel
Planner imports, tools, or deployment dependencies.

## The flow

1. React records microphone samples and displays transcript previews.
2. After about 600 milliseconds of silence, it sends the completed WAV to Python.
3. Python asks local Parakeet for the transcript.
4. Python runs the LangChain customer-support agent for a short answer.
5. Python asks local Qwen TTS for speech and forwards its audio stream.
6. React plays the answer, then listens again.

There is one start/stop orb and no typing box. The microphone pauses while the
answer plays. Stop also cancels pending work. Hiding or leaving the page stops it.
The agent remembers the last five completed exchanges until refresh.

This demo has no real customer account system, order lookup, or refund tools.
The agent provides general guidance and asks clarifying questions. It should not
invent company policies or claim to perform account actions.

## Setup

Use an Apple Silicon Mac, Python 3.12, Node.js, and `uv`.
From the `customer-support` folder:

```sh
uv venv --python 3.12 backend/.venv
uv pip install --python backend/.venv/bin/python -r backend/requirements.txt
cp .env.example .env
npm --prefix frontend ci
```

Put your authorized OpenAI API key in `.env`. The backend reads it privately.
Do not put keys in React code or commit `.env`. The model name is configurable.
The LangChain agent calls that LLM provider, so it needs internet access and can
incur provider charges. The local speech models do not require cloud speech keys.

## Local speech models

In the `local-speech` folder:

```sh
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python download_models.py
sh start.sh
```

Parakeet STT and Qwen TTS share one MLX Audio server on port 8765. Model weights
stay in the standard Hugging Face cache in your home folder, outside Git. If they
are already downloaded, the setup reuses them. Downloads total roughly 4.5 GB.
Keep only one speech server on this port. It binds to the local computer.

Run `.venv/bin/python check_models.py` in another terminal after starting the
speech server to exercise both models and warm inference before class.

## Run the app

Backend, from `customer-support/backend`:

```sh
.venv/bin/python -m uvicorn main:app --host 127.0.0.1 --port 8010
```

Frontend, from `customer-support/frontend`, in another terminal:

```sh
npm run dev
```

Open **http://127.0.0.1:5177**. Click the orb and allow microphone access.
The frontend only calls Python APIs on port 8010 through Vite. Python chooses
and calls the speech models. The browser never receives the provider API key.
Stop the terminals with Control-C when finished. Nothing runs on AWS.

## Files to read

| File | Job |
|---|---|
| `frontend/src/App.jsx` | React state and the visible orb/transcript |
| `frontend/src/voice.js` | Conversation steps and cancellation |
| `frontend/src/voice-api.js` | Calls only our Python APIs |
| `frontend/src/voice-recorder.js` | Microphone samples and silence detection |
| `frontend/src/voice-capture.js` | AudioWorklet collects samples |
| `frontend/src/voice-player.js` | Plays streamed PCM |
| `backend/main.py` | The three Python API routes |
| `backend/speech.py` | Python calls local Parakeet and Qwen |
| `backend/agent.py` | One short LangChain support agent |
| `backend/schemas.py` | Validates messages and history |

See [API.md](API.md) for endpoint contracts.

## Checks

```sh
cd backend
.venv/bin/python -m unittest discover -s tests -v
cd ../frontend
npm run lint
npm test
npm run build
```

Normal tests use isolated synthetic audio and model replies. Live browser testing
needs the three running servers and a synthetic spoken WAV, followed by silence.
It sends the synthetic transcript to the configured LLM provider.

```sh
VOICE_LIVE_AUDIO=/absolute/path/to/greeting.wav npm test -- tests/live.spec.js
```

## Practical limits

The first model request is slower than warm requests. Silence detection uses a
simple audio-level threshold, so a quiet voice, noisy room, or mid-sentence pause
can affect it. A turn is limited to 30 seconds. Text previews are periodic
re-transcriptions, not native token streaming. Talking over playback is not
supported; use Stop to interrupt. This is a local classroom app, not a public
customer-account service.

Models: [NVIDIA Parakeet v3](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3)
(CC BY 4.0 weights, attribution required),
[Qwen3-TTS](https://github.com/QwenLM/Qwen3-TTS) (Apache 2.0), and
[MLX Audio](https://github.com/Neywa-Labs/mlx-audio).
