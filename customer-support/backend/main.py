"""Three simple APIs: hear words, ask the agent, and speak the answer."""
import os
from typing import Annotated

import agent
import httpx
import settings  # Load private environment settings before creating the agent.
import speech
from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import StreamingResponse
from openai import OpenAIError
from schemas import ChatRequest, SpeechRequest

app = FastAPI(title='Customer Support Voice')
ORIGINS = {'http://127.0.0.1:5177', 'http://localhost:5177'}


@app.middleware('http')
async def local_browser_only(request: Request, call_next):
    # Browser requests come from our Vite page; terminal checks have no Origin.
    origin = request.headers.get('origin')
    if origin and origin not in ORIGINS:
        from fastapi.responses import JSONResponse
        return JSONResponse({'detail': 'Use the local customer-support page.'}, status_code=403)
    return await call_next(request)


@app.get('/api/health')
def health():
    return {'status': 'ok', 'agent_configured': bool(os.getenv('OPENAI_API_KEY')),
            'speech_server': settings.SPEECH_URL}


@app.post('/api/transcribe')
async def transcribe(file: Annotated[UploadFile, File()]):
    wav = await file.read(6 * 1024 * 1024 + 1)
    await file.close()
    if len(wav) > 6 * 1024 * 1024:
        raise HTTPException(413, 'Recording is too long. Please use a shorter turn.')
    if len(wav) < 44 or wav[:4] != b'RIFF' or wav[8:12] != b'WAVE':
        raise HTTPException(422, 'Send a WAV recording.')
    try:
        return {'text': await speech.transcribe(wav)}
    except (httpx.HTTPError, ValueError):
        raise HTTPException(503, 'Transcription unavailable. Check the local speech server.') from None


@app.post('/api/chat')
def chat(body: ChatRequest):
    try:
        return {'answer': agent.reply(body.message, body.history)}
    except (OpenAIError, RuntimeError, ValueError):
        raise HTTPException(503, 'The support agent could not reply. Check its API key or connection.') from None


@app.post('/api/speech')
async def speak(body: SpeechRequest):
    try:
        chunks = await speech.synthesize(body.text)
        return StreamingResponse(chunks, media_type='audio/pcm', headers={'Cache-Control': 'no-store'})
    except (httpx.HTTPError, ValueError):
        raise HTTPException(503, 'Voice generation unavailable. Check the local speech server.') from None
