import asyncio
import json
import os
import httpx
from fastapi import APIRouter, Body, HTTPException, Request
from websockets.asyncio.client import connect
from .guardrails import with_policy
from ..travel_planner_chatbot.schemas import ChatRequest
router = APIRouter()
@router.post('/api/live/session', status_code=201)
async def create_live_session(request: Request, sdp: str = Body(embed=True, max_length=65536)):
    if request.headers.get('origin') not in {'http://localhost:5174', 'http://127.0.0.1:5174'}:
        raise HTTPException(403, 'Open Live from the local travel planner.')
    try:
        headers = {'Authorization': f"Bearer {os.environ['OPENAI_API_KEY']}"}
        settings = {
            'model': os.getenv('OPENAI_LIVE_MODEL', 'gpt-live-1.1'), 'store': False,
            'delegation': {'type': 'client'}, 'wake_policy': {'type': 'speech'},
            'client': {'data_channel': {'allowed_client_events': ['session.close']}},
            'instructions': with_policy('Speak briefly. Delegate travel and document requests to our backend. '
                                        'Relay its facts and never invent bookings.'),
        }
        async with httpx.AsyncClient(timeout=30, headers=headers) as client:
            response = await client.post('https://api.openai.com/v1/live/sessions',
                json={'session': settings, 'transport': {'type': 'webrtc', 'sdp': sdp}})
            response.raise_for_status()
            session = response.json()
        socket = await connect(f"wss://api.openai.com/v1/live/sessions/{session['session']['id']}/attach",
                               additional_headers=headers)
    except Exception:
        raise HTTPException(503, 'OpenAI Live could not connect. Check the backend API key and try again.') from None
    asyncio.create_task(answer_questions(socket))
    return {'transport': {'type': 'webrtc', 'sdp': session['transport']['sdp']}}

async def answer_questions(socket):
    from ..main import chat  # This is our existing guarded /api/chat function.
    question = ''
    history = []
    try:
        async with asyncio.timeout(300):
            async for message in socket:
                event = json.loads(message)
                if event['type'] == 'session.closed':
                    return
                if event['type'] == 'session.input_transcript.delta':
                    question += event['delta']
                if event['type'] == 'session.delegation.created':
                    try:
                        payload = ChatRequest(message=question, history=history[-10:], voice=True)
                        result = await asyncio.to_thread(chat, payload)
                        answer = result['answer']
                        history += [{'role': 'user', 'content': question},
                                    {'role': 'assistant', 'content': answer}]
                    except HTTPException as error:
                        answer = error.detail
                    question = ''
                    await socket.send(json.dumps({'type': 'session.commentary.append',
                        'delegation_id': event['delegation']['id'], 'content': answer}))
    finally:
        await socket.close()
