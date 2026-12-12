"""Private settings live in the customer-support .env file."""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / '.env')
SPEECH_URL = os.getenv('SPEECH_URL', 'http://127.0.0.1:8765')
STT_MODEL = 'mlx-community/parakeet-tdt-0.6b-v3'
TTS_MODEL = 'mlx-community/Qwen3-TTS-12Hz-0.6B-CustomVoice-8bit'
