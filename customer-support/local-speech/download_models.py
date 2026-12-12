"""Download both speech models once. Hugging Face reuses its local cache."""
from huggingface_hub import snapshot_download

MODELS = [
    "mlx-community/parakeet-tdt-0.6b-v3",
    "mlx-community/Qwen3-TTS-12Hz-0.6B-CustomVoice-8bit",
]

if __name__ == "__main__":
    for name in MODELS:
        print(f"Downloading {name}", flush=True)
        print(snapshot_download(name, max_workers=4), flush=True)
