"""HTTP APIs for Trip Planner and the conversational Travel Assistant."""
import json
import re
from typing import Annotated
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, StringConstraints
from starlette.concurrency import run_in_threadpool

load_dotenv(Path(__file__).resolve().parents[2] / '.env')
from .shared.logger import logger
from .shared.metrics import setup_metrics
from .shared.models import configured
from .shared.guardrails import BLOCK_MESSAGE, PolicyBlocked, validate, validate_input, validate_output
from .travel_planner_agent.planning import create_plan
app = FastAPI(title='Travel Planner')
setup_metrics(app)
from .shared.documents import router as documents_router
from .travel_planner_agent.document_answers import classify_request, answer_documents
app.include_router(documents_router)
from .travel_planner_chatbot.agent import chat_reply
from .travel_planner_chatbot.schemas import ChatRequest
from .shared.live import router as live_router
app.include_router(live_router)


@app.middleware('http')
async def log_request(request, call_next):
    response = await call_next(request)
    logger.info('HTTP %s %s %s', request.method, getattr(request.scope.get('route'), 'path', 'unmatched'), response.status_code)
    return response


class TripRequest(BaseModel):
    request: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]


@app.post('/api/plan/guarded')
def plan_guarded(payload: TripRequest):
    try:
        # INPUT GUARDRAILS: reject before planning starts.
        validated_request = validate_input(payload.request)
        answer = create_plan(validated_request)

        # OUTPUT GUARDRAILS: reject before the answer reaches the browser.
        validate_output(answer)
        return {'answer': answer, 'guardrails': {'allowed': True}}
    except PolicyBlocked as error:
        logger.info('Guardrails blocked content (%s)', error.reason)
        raise HTTPException(400, BLOCK_MESSAGE) from None
    except Exception as error:
        logger.error('Guarded planning failed (%s)', type(error).__name__)
        raise HTTPException(503, 'Planning or policy validation could not finish. Please try again.') from None


@app.post('/api/chat')
def chat(payload: ChatRequest):
    try:
        # Check the new question before the agent can call tools.
        validate_input(payload.message)
        for item in payload.history:
            validate(item.content, 60000)
        answer = (chat_reply(payload.message, payload.history, voice=True)
                  if payload.voice else chat_reply(payload.message, payload.history))
        # Only return the completed, approved answer.
        validate_output(answer)
        return {'answer': answer, 'guardrails': {'allowed': True}}
    except PolicyBlocked as error:
        logger.info('Assistant blocked content (%s)', error.reason)
        raise HTTPException(400, BLOCK_MESSAGE) from None
    except Exception as error:
        logger.error('Assistant failed (%s)', type(error).__name__)
        raise HTTPException(503, 'The assistant could not reply. Please try again.') from None


@app.get('/api/health')
def health():
    return {'status': 'ok', 'configured': configured}


@app.post('/api/plan')
async def plan(payload: TripRequest):
    greeting = re.sub(r'[^a-z ]', '', payload.request.lower()).strip()
    if greeting in {'hi', 'hello', 'hey', 'hi there', 'hello there', 'good morning', 'good afternoon', 'good evening', 'thanks', 'thank you'}:
        answer = "Hi! I can help plan your trip or answer questions about your uploaded documents. Where would you like to start?"
        events = [{'type': 'started'}, {'type': 'result', 'answer': answer}, {'type': 'done'}]
        return StreamingResponse(iter(json.dumps(event) + '\n' for event in events), media_type='application/x-ndjson')
    if not configured:

        raise HTTPException(503, 'Configure the selected AI provider and its API key in the project .env, then restart the backend.')
    from .travel_planner_agent.graph import travel_planner

    def event(data):
        return json.dumps(data) + '\n'

    async def stream():
        yield event({'type': 'started'})
        try:
            intent = await run_in_threadpool(classify_request, payload.request)
            logger.info("Request classified")
            final_plan = ''
            if not intent.travel and not intent.documents:
                yield event({'type': 'result', 'answer': 'I can help with travel plans and your uploaded documents. Tell me a destination or ask a document question.'})
            if intent.travel:
                async for update in travel_planner.astream(
                    {'request': payload.request.strip()},
                    config={'recursion_limit': 50}, stream_mode='updates',
                ):
                    for node, state in update.items():
                        yield event({'type': 'step', 'node': node, 'state': state})
                        if 'final_plan' in state:
                            final_plan = state['final_plan']
                            yield event({'type': 'result', 'answer': final_plan})
            if intent.documents:
                yield event({'type': 'status', 'message': 'Searching your documents…'})
                try:
                    document = await run_in_threadpool(answer_documents, payload.request)
                    yield event({'type': 'step', 'node': 'documents',
                                 'state': {'retrieved_excerpts': document['context']}})
                    final_plan += ('\n\n---\n\n' if final_plan else '') + '## From your documents\n\n' + document['answer']
                    yield event({'type': 'result', 'answer': final_plan})
                except Exception:
                    yield event({'type': 'error', 'message': 'Document retrieval failed in the original RAG pipeline. Any trip answer above is still available. The RAG code has not been changed; check the backend output.'})
            yield event({'type': 'done'})
        except Exception as error:
            # Never return provider payloads, credentials, or tracebacks to the browser.
            name = type(error).__name__
            logger.error('Planning failed (%s)', name)
            messages = {
                'AuthenticationError': 'The API key was rejected. Update the project .env and restart the backend.',
                'RateLimitError': 'The AI provider rate limit or quota was reached. Check your API billing and try again.',
                'APIConnectionError': 'Could not reach the AI provider. Check your connection and try again.',
                'GoogleAuthenticationError': 'The Gemini key was rejected. Check the project .env.',
                'GooglePermissionDeniedError': 'Gemini access was denied. Check the key and model access.',
                'GoogleRateLimitError': 'Gemini quota or rate limit reached. Please try again later.',
                'GoogleAPIError': 'Gemini is temporarily unavailable. Please try again later.',
            }
            yield event({'type': 'error', 'message': messages.get(name, 'Planning could not finish. Please try again with a more specific trip request.')})

    return StreamingResponse(stream(), media_type='application/x-ndjson', headers={'Cache-Control': 'no-cache'})
