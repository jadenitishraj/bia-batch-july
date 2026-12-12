# Local speech for Travel Planner

Parakeet listens. The existing travel agent writes a short answer. Qwen speaks.
The separate **Assistant Voice Local** panel has one start/stop button and a
visible transcript. The existing text assistant stays available.

## How a conversation works

1. Tap the orb and allow microphone access.
2. Speak. The browser shows periodic transcript previews below the orb.
3. About 600 milliseconds of silence sends the completed turn automatically.
4. The travel agent returns one or two short spoken sentences.
5. Qwen streams audio to the browser. Playback begins before generation finishes.
6. Listening resumes after the answer finishes. Tap the orb to end the session.

Leaving the voice panel, hiding the page, or closing it stops microphone capture
and playback. There is no input box or Send button in this panel.

## First setup

Use an Apple Silicon Mac, Python 3.12, and `uv`. From this folder:

```sh
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python download_models.py
```

The two model downloads total roughly 4.5 GB. Hugging Face stores them in its cache
in your home folder, outside Git. Downloads are only needed once.

## Start

```sh
sh start.sh
```

One FastAPI server runs both models at `http://127.0.0.1:8765`, bound only to the
local computer. MLX Audio uses Apple's MLX framework for inference. No vLLM,
Docker, NVIDIA GPU, or cloud speech key is needed. The launcher enables offline
Hub mode after download. Stop this server with Control-C when finished.

Start the existing travel planner backend on port 8002 and Vite frontend on port
5174 as usual. Open `http://127.0.0.1:5174` and choose **Assistant Voice Local**.
The travel agent still uses its existing configured LLM provider and API key.
Its requests can require internet access and incur the usual provider charges.

## Models and licenses

- STT: `mlx-community/parakeet-tdt-0.6b-v3`. Original NVIDIA weights use CC BY 4.0.
- TTS: `mlx-community/Qwen3-TTS-12Hz-0.6B-CustomVoice-8bit`, Apache 2.0.
- Qwen uses the built-in Ryan voice, not a cloned personal voice.

The smaller Qwen model is named 0.6B even though its Hub card reports roughly
0.9B total parameters. Parameter counts do not directly measure runtime RAM.

Sources: [Parakeet model card](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3),
[Qwen3-TTS](https://github.com/QwenLM/Qwen3-TTS),
[MLX Audio](https://github.com/Neywa-Labs/mlx-audio).

## API and small files

Vite forwards `/speech` to the local speech server, removing that prefix.
See [API.md](API.md) for the request and response contracts.

| File | Responsibility |
|---|---|
| `frontend/src/voice.js` | Conversation states, transcript, and history |
| `frontend/src/voice-recorder.js` | Microphone, silence detection, and previews |
| `frontend/src/voice-capture.js` | AudioWorklet collects microphone samples |
| `frontend/src/speech-audio.js` | Encode microphone samples as WAV |
| `frontend/src/voice-api.js` | STT, agent, and TTS HTTP requests |
| `frontend/src/voice-player.js` | Play streamed 24 kHz mono PCM |

These frontend paths are relative to the sibling `travel-planner` project.
The optional chat `voice` flag changes response style while retaining the same
agent, tools, input checks, history validation, and output guardrails.

## Verification

With the speech server running, check real TTS followed by real STT:

```sh
.venv/bin/python check_models.py
```

Run this once before class to load both models and warm their inference kernels
before the first microphone conversation.

Frontend tests normally use isolated synthetic audio and mocked APIs:

```sh
npm --prefix ../travel-planner/frontend test
```

An opt-in browser check uses real capture, transcription, the configured LLM,
streaming Qwen speech, playback, and resumed listening. It needs a synthetic WAV
containing a greeting followed by silence, plus all three running local servers.
It sends that synthetic greeting to the configured LLM provider:

```sh
cd ../travel-planner/frontend
VOICE_LIVE_AUDIO=/absolute/path/to/greeting.wav npm test -- tests/voice-live.spec.js
```

## Practical limits

The first request loads models and is slower than warm requests. One warm test
generated its first streamed speech chunk in about 1.1 seconds. A real browser
greeting took roughly 3.8 seconds in the LLM stage, in addition to capture,
transcription, and TTS. These are measurements of a small sample, not guarantees.

Silence detection uses a simple audio energy threshold for teaching. A pause can
end a sentence early, and noisy rooms can delay turn completion. Turns are capped
at 30 seconds. Transcript previews are periodic partial re-transcriptions, not
token-level streaming recognition. The microphone pauses during playback, so
speaking over the assistant is not supported. Use the stop button to interrupt.

This is a local classroom demo. The speech API is not a public authenticated
service, and Vite's proxy is for local development only.
