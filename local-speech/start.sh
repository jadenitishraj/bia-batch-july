#!/bin/sh
# One speech server loads both models when they are first requested.
set -eu
cd "$(dirname "$0")"
export HF_HUB_OFFLINE=1
exec .venv/bin/python -m mlx_audio.server --host 127.0.0.1 --port 8765 --allowed-origins http://127.0.0.1:5174 http://localhost:5174
