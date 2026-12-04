"""Generate a complete travel/document answer; the API applies guardrails around it."""
import os

from ..shared.guardrails import GREETING_ANSWER


def create_plan(validated_request):
    question, intent = validated_request
    if not intent.travel and not intent.documents:
        return GREETING_ANSWER
    if not (os.getenv('GOOGLE_API_KEY') or os.getenv('GEMINI_API_KEY')):
        raise RuntimeError('AI provider is not configured')
    answer = ''
    if intent.travel:
        from .graph import travel_planner
        state = travel_planner.invoke({'request': question}, config={'recursion_limit': 50})
        answer = state.get('final_plan', '')
    if intent.documents:
        from .document_answers import answer_documents
        document = answer_documents(question)
        answer += ('\n\n---\n\n' if answer else '') + '## From your documents\n\n' + document['answer']
    return answer
