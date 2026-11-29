"""Generate privately, validate the entire answer, then return it once."""
import os

from ..document_answers import answer_documents
from ..logger import logger
from .pipeline import validate_input, validate_output
from .semantic import check_semantic_output, classify_guarded_request


def guarded_plan(question):
    validate_input(question)
    if question.lower().strip(' !.,') in {'hi', 'hello', 'hey', 'thanks', 'thank you'}:
        return {'answer': 'Hi! Tell me your destination or ask about an uploaded document.',
                'guardrails': {'allowed': True}}
    if not (os.getenv('GOOGLE_API_KEY') or os.getenv('GEMINI_API_KEY')):
        raise RuntimeError('AI provider is not configured')
    intent = classify_guarded_request(question)
    answer = ''
    if intent.travel:
        from ..graph import travel_planner
        state = travel_planner.invoke({'request': question}, config={'recursion_limit': 50})
        answer = state.get('final_plan', '')
    if intent.documents:
        document = answer_documents(question)
        answer += ('\n\n---\n\n' if answer else '') + '## From your documents\n\n' + document['answer']
    if not intent.travel and not intent.documents:
        answer = 'Tell me a destination or ask a question about your uploaded documents.'
    validate_output(answer)
    check_semantic_output(answer)
    logger.info('Guarded answer passed all policy checks')
    return {'answer': answer, 'guardrails': {'allowed': True}}
