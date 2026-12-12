# Customer Support API

The React page calls this Python backend through Vite's `/api` proxy.
The backend binds to loopback. Browser origins are limited to the local Vite page.
This is a classroom demo with no customer account database or real order tools.

| Endpoint | Request | Successful response |
|---|---|---|
| GET `/api/health` | None | Server status and whether the private agent key is configured |
| POST `/api/transcribe` | Multipart `file`: mono WAV, at most 6 MB | `{"text":"recognized words"}` |
| POST `/api/chat` | JSON `message`, optional `history` | `{"answer":"short support reply"}` |
| POST `/api/speech` | JSON `text` | Streamed 24 kHz mono signed 16-bit PCM |

`message`, history content, and speech `text` must be nonempty strings, at most
4,000 characters each. History is at most ten messages in complete alternating
user/assistant pairs. No system role is accepted from the browser.

Errors: malformed input 422, oversized WAV 413, unexpected browser origin 403,
and unavailable model/provider 503. Errors do not include credentials or raw
provider responses. A failure after streamed audio begins ends the stream.

Python selects Parakeet and Qwen from `backend/settings.py`. It calls the MLX
server on port 8765. `backend/agent.py` uses LangChain and the private OpenAI key.
Only the transcript/history goes to the configured LLM provider; local audio
inference does not require a cloud speech key. LLM usage can incur charges.
