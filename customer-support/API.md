# Text agent API

`POST /api/chat` accepts JSON:

```json
{"message":"My package arrived damaged","history":[]}
```

Python runs its LangChain support agent and returns `{"answer":"short reply"}`.
Messages are nonempty text up to 4,000 characters. Optional history accepts at
most ten user/assistant messages. System roles are rejected. Invalid input returns
422, unexpected browser origins 403, and provider/configuration failures a safe503.
Private keys and raw provider errors are never returned.

## Local speech calls

The React voice package handles recording and pause detection. The browser's
OpenAI SDK calls MLX Audio through Vite's `/speech` proxy:

- `/speech/v1/audio/transcriptions`: WAV, Parakeet model, `response_format=json`.
- `/speech/v1/audio/speech`: answer text, Qwen model, and WAV output.

The SDK uses a dummy `local` key for this loopback server, never the backend's
real OpenAI key. Only the text/history goes to the backend LLM provider.
The four application files and three numbered frontend steps show this flow.
