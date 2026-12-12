# OpenAI Live voice lesson

Start with [LIVE.md](LIVE.md). The new Python backend is one 60-line file,
`backend/app/shared/live.py`: create a session, receive a question, call the
existing guarded chat function, and return its answer to OpenAI.

Travel Planner has no local speech model code. The standalone Customer Support
project contains Parakeet, Qwen, its React interface, and its own Python backend.

The frontend uses the official `OpenAILiveWebRTC` SDK helper. It does not
manually negotiate SDP, manage ICE, or parse data-channel messages.
