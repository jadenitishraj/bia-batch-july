"""One LangChain customer-support agent. No travel project imports or tools."""
import os

from langchain.agents import create_agent
from langchain_openai import ChatOpenAI


def reply(question, history):
    key = os.getenv('OPENAI_API_KEY')
    if not key:
        raise RuntimeError('Customer support agent is not configured.')
    model = ChatOpenAI(
        model=os.getenv('OPENAI_MODEL', 'gpt-6-luna'), api_key=key,
        temperature=0, reasoning_effort='none', max_tokens=400,
        timeout=45, max_retries=0,
    )
    agent = create_agent(model=model, tools=[], system_prompt=(
        'You are a friendly customer-support assistant in a teaching demo. '
        'Reply in one or two short spoken sentences, at most 30 words. '
        'Ask at most one clarifying question. Do not use markdown, lists, or URLs. '
        'No company policy or customer account system is connected. '
        'Never invent policies, order status, refunds, or completed actions. '
        'Give general guidance and ask for the relevant non-sensitive details. '
        'Do not ask for passwords, payment-card details, or government identifiers.'
    ))
    messages = [message.model_dump() for message in history]
    messages.append({'role': 'user', 'content': question})
    result = agent.invoke({'messages': messages}, config={'recursion_limit': 5})
    answer = result['messages'][-1].text.strip()
    if not answer or len(answer) > 4000:
        raise RuntimeError('The agent could not produce a short answer.')
    return answer
