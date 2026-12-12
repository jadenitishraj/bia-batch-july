"""One voice request: WAV -> Parakeet -> LangChain agent -> Qwen -> WAV."""
import base64
import json
import os
from pathlib import Path
from typing import Annotated

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from langchain.agents import create_agent
from langchain_openai import ChatOpenAI
from openai import OpenAIError

load_dotenv(Path(__file__).resolve().parents[1] / '.env')
app = FastAPI(title='Customer Support Voice')
SPEECH_URL = os.getenv('SPEECH_URL', 'http://127.0.0.1:8765')
STT = 'mlx-community/parakeet-tdt-0.6b-v3'
TTS = 'mlx-community/Qwen3-TTS-12Hz-0.6B-CustomVoice-8bit'
model = ChatOpenAI(model=os.getenv('OPENAI_MODEL', 'gpt-6-luna'),
    api_key=os.getenv('OPENAI_API_KEY') or 'not-configured', temperature=0,
    reasoning_effort='none', max_tokens=400, timeout=45, max_retries=0)
agent = create_agent(model=model, tools=[], system_prompt=(
    'You are a friendly customer-support assistant in a teaching demo. '
    'Reply in one or two short spoken sentences, at most 30 words. Ask at most one question. '
    'No company policy or customer account system is connected. Never invent policies, '
    'order status, refunds, or completed actions. Give general guidance. '
    'Do not ask for passwords, card details, or government identifiers. No markdown or URLs.'
))


@app.post('/api/voice')
async def voice(request: Request, file: Annotated[UploadFile, File()],
                history: Annotated[str, Form()] = '[]'):
    if request.headers.get('origin') not in {None, 'http://127.0.0.1:5177', 'http://localhost:5177'}:
        raise HTTPException(403, 'Use the local customer-support page.')
    wav = await file.read(6 * 1024 * 1024 + 1)
    await file.close()
    if len(wav) > 6 * 1024 * 1024:
        raise HTTPException(413, 'Recording is too long.')
    if len(wav) < 44 or wav[:4] != b'RIFF' or wav[8:12] != b'WAVE':
        raise HTTPException(422, 'Send a WAV recording.')
    try:
        turns = json.loads(history) if len(history) <= 45000 else None
        if not isinstance(turns, list) or len(turns) > 10 or len(turns) % 2:
            raise ValueError('Incomplete history')
        for index, turn in enumerate(turns):
            if (not isinstance(turn, dict) or set(turn) != {'role', 'content'}
                    or turn['role'] != ('user' if index % 2 == 0 else 'assistant')
                    or not isinstance(turn['content'], str) or not 0 < len(turn['content'].strip()) <= 4000):
                raise ValueError('Invalid history')
    except (ValueError, TypeError):
        raise HTTPException(422, 'History needs at most five complete user/assistant exchanges.') from None
    if not os.getenv('OPENAI_API_KEY'):
        raise HTTPException(503, 'Set the private backend API key before starting.')
    try:
        async with httpx.AsyncClient(timeout=90) as client:
            # 1. Turn the recording into words with local Parakeet.
            response = await client.post(f'{SPEECH_URL}/v1/audio/transcriptions',
                data={'model': STT, 'response_format': 'json'},
                files={'file': ('recording.wav', wav, 'audio/wav')})
            response.raise_for_status()
            question = response.json()['text']
            if not isinstance(question, str) or not 0 < len(question.strip()) <= 4000:
                raise ValueError('No usable transcript')
            question = question.strip()
            # 2. Ask our LangChain customer-support agent.
            result = await agent.ainvoke({'messages': turns + [{'role': 'user', 'content': question}]},
                                        config={'recursion_limit': 5})
            answer = result['messages'][-1].text.strip()
            if not answer or len(answer) > 4000:
                raise ValueError('No usable answer')
            # 3. Turn the answer into a complete WAV with local Qwen.
            response = await client.post(f'{SPEECH_URL}/v1/audio/speech', json={
                'model': TTS, 'input': answer, 'voice': 'Ryan', 'lang_code': 'English',
                'response_format': 'wav', 'max_tokens': 512})
            response.raise_for_status()
            audio = response.content
            if len(audio) < 44 or audio[:4] != b'RIFF' or audio[8:12] != b'WAVE':
                raise ValueError('No usable audio')
        return {'question': question, 'answer': answer, 'audio': base64.b64encode(audio).decode()}
    except (httpx.HTTPError, OpenAIError, RuntimeError, ValueError, KeyError, TypeError):
        raise HTTPException(503, 'Voice could not finish. Check the local speech server and LLM connection.') from None
