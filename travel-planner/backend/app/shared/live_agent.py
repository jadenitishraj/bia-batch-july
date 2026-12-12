"""The Live server calls the same travel agent with the same policy checks."""
from ..travel_planner_chatbot.agent import chat_reply
from ..travel_planner_chatbot.schemas import ChatRequest
from .guardrails import validate, validate_input, validate_output


def guarded_voice_reply(question, history):
    request = ChatRequest(message=question, history=history, voice=True)
    validate_input(request.message)
    for item in request.history:
        validate(item.content, 60000)
    answer = chat_reply(request.message, request.history, voice=True)
    validate_output(answer)
    return answer
