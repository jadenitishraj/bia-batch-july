# One voice API

`POST /api/voice` accepts multipart form data:

- `file`: a WAV recording, at most 6 MB.
- `history`: optional JSON text containing up to five completed user/assistant exchanges.

Python runs all three steps: local Parakeet transcription, the LangChain support
agent, and local Qwen speech generation. The browser never chooses model IDs.

Success is JSON:

```json
{"question":"recognized words","answer":"short support reply","audio":"base64 WAV bytes"}
```

React displays the text and plays `audio` using the browser's Audio object.
The complete WAV is buffered for simplicity; this endpoint does not stream PCM.

Input errors return 422, oversized WAV 413, unexpected browser origin 403,
and model/provider failures 503. Errors do not expose private keys or provider bodies.
History must alternate user and assistant messages; no system messages are accepted.
The transcript and history go to the configured LLM provider. Speech inference
runs on the local MLX server. Only the backend reads the private API key.
