"""Python calls the local MLX speech server. The browser never chooses models."""
import httpx
from settings import SPEECH_URL, STT_MODEL, TTS_MODEL


async def transcribe(wav):
    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.post(f'{SPEECH_URL}/v1/audio/transcriptions',
            data={'model': STT_MODEL, 'response_format': 'json'},
            files={'file': ('recording.wav', wav, 'audio/wav')})
        response.raise_for_status()
        text = response.json().get('text', '').strip()
        if not text or len(text) > 4000:
            raise ValueError('No usable transcript was returned.')
        return text


async def synthesize(text):
    client = httpx.AsyncClient(timeout=90)
    try:
        request = client.build_request('POST', f'{SPEECH_URL}/v1/audio/speech', json={
            'model': TTS_MODEL, 'input': text, 'voice': 'Ryan', 'lang_code': 'English',
            'response_format': 'pcm', 'stream': True, 'streaming_interval': 0.5,
            'max_tokens': 512,
        })
        response = await client.send(request, stream=True)
        response.raise_for_status()
    except Exception:
        await client.aclose()
        raise

    async def chunks():
        try:
            async for chunk in response.aiter_bytes():
                yield chunk
        finally:
            await response.aclose()
            await client.aclose()
    return chunks()
