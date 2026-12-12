"""Check real local TTS, then transcribe its audio with real local STT."""
import io
import json
from time import perf_counter

import httpx
import soundfile as sf

from download_models import MODELS


def main():
    sentence = "Welcome to your travel planner. Where would you like to go?"
    with httpx.Client(base_url="http://127.0.0.1:8765", timeout=300) as client:
        started = perf_counter()
        speech = client.post("/v1/audio/speech", json={
            "model": MODELS[1], "input": sentence, "voice": "Ryan",
            "lang_code": "English", "response_format": "wav", "max_tokens": 512,
        })
        speech.raise_for_status()
        tts_seconds = perf_counter() - started
        audio, sample_rate = sf.read(io.BytesIO(speech.content))
        if len(audio) == 0:
            raise RuntimeError("TTS returned empty audio")

        started = perf_counter()
        transcript = client.post("/v1/audio/transcriptions", data={
            "model": MODELS[0], "response_format": "json",
        }, files={"file": ("sample.wav", speech.content, "audio/wav")})
        transcript.raise_for_status()
        text = transcript.json()["text"]
        if "travel planner" not in text.lower():
            raise RuntimeError(f"Unexpected transcription: {text}")
        print(json.dumps({
            "transcript": text, "audio_seconds": round(len(audio) / sample_rate, 2),
            "tts_seconds": round(tts_seconds, 2),
            "stt_seconds": round(perf_counter() - started, 2),
        }, indent=2))


if __name__ == "__main__":
    main()
