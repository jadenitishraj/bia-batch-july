"""React sends text; our LangChain agent returns a short support answer."""
import os
from pathlib import Path
from typing import Annotated, Literal

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from langchain.agents import create_agent
from langchain_openai import ChatOpenAI
from openai import OpenAIError
from pydantic import BaseModel, Field, StringConstraints

load_dotenv(Path(__file__).resolve().parents[1] / '.env')
app = FastAPI(title='Customer Support')
model = ChatOpenAI(model=os.getenv('OPENAI_MODEL', 'gpt-6-luna'),
    api_key=os.getenv('OPENAI_API_KEY') or 'not-configured', temperature=0,
    reasoning_effort='none', max_tokens=400, timeout=45, max_retries=0)
agent = create_agent(model=model, tools=[], system_prompt=(
    'You are a friendly customer-support assistant in a teaching demo. '
    'Reply in one or two short spoken sentences, at most 30 words. Ask at most one question. '
    'No company policy or customer account system is connected. Never invent policies, '
    'order status, refunds, or completed actions. Give general guidance. '
    'Do not ask for passwords, card details, or government identifiers. No markdown or URLs.'))
Text = Annotated[str, StringConstraints(strict=True, strip_whitespace=True, min_length=1, max_length=4000)]


class Message(BaseModel):
    role: Literal['user', 'assistant']
    content: Text


class ChatRequest(BaseModel):
    message: Text
    history: list[Message] = Field(default_factory=list, max_length=10)


@app.post('/api/chat')
async def chat(body: ChatRequest, request: Request):
    if request.headers.get('origin') not in {None, 'http://127.0.0.1:5177', 'http://localhost:5177'}:
        raise HTTPException(403, 'Use the local customer-support page.')
    if not os.getenv('OPENAI_API_KEY'):
        raise HTTPException(503, 'Set the private backend API key before starting.')
    # React handles speech. Python only gives the agent the conversation text.
    messages = [turn.model_dump() for turn in body.history]
    messages.append({'role': 'user', 'content': body.message})
    try:
        result = await agent.ainvoke({'messages': messages}, config={'recursion_limit': 5})
        answer = result['messages'][-1].text.strip()
        if not answer:
            raise ValueError('Empty answer')
        return {'answer': answer}
    except (OpenAIError, RuntimeError, ValueError, KeyError, TypeError):
        raise HTTPException(503, 'The assistant could not reply. Check the backend LLM connection.') from None
