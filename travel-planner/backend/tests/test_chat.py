"""Chat history and policy checks, without real provider calls."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from app.main import app
from app.shared.guardrails import BLOCK_MESSAGE, PolicyBlocked, SafeIntent
from app.travel_planner_chatbot.agent import chat_reply, search_documents
from app.travel_planner_chatbot.schemas import ChatMessage
from fastapi.testclient import TestClient


class ChatTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.input_check = patch('app.shared.guardrails.policy_input_check',
            return_value=SafeIntent(allowed=True, travel=True, documents=False))
        self.output_check = patch('app.shared.guardrails.policy_output_check')
        self.input_check.start()
        self.output_check.start()
        self.addCleanup(self.input_check.stop)
        self.addCleanup(self.output_check.stop)

    def test_follow_up_passes_history_without_running_planner(self):
        history = [{'role': 'user', 'content': 'I want Singapore flights'},
                   {'role': 'assistant', 'content': 'What is your budget?'}]
        with patch('app.main.chat_reply', return_value='Flights under INR 32000') as reply, \
                patch('app.main.create_plan') as planner:
            response = self.client.post('/api/chat', json={'message': 'Under INR 32000', 'history': history})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()['guardrails']['allowed'])
        self.assertEqual(reply.call_args.args[1][0].content, history[0]['content'])
        planner.assert_not_called()

    def test_blocked_input_stops_before_agent(self):
        with patch('app.main.chat_reply') as reply:
            response = self.client.post('/api/chat', json={'message': 'Email learner@example.com'})
        reply.assert_not_called()
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json(), {'detail': BLOCK_MESSAGE})

    def test_blocked_history_stops_before_agent(self):
        with patch('app.main.chat_reply') as reply:
            response = self.client.post('/api/chat', json={'message': 'Continue', 'history': [
                {'role': 'user', 'content': 'Email learner@example.com'},
                {'role': 'assistant', 'content': 'No'}]})
        reply.assert_not_called()
        self.assertEqual(response.status_code, 400)

    def test_output_block_withholds_entire_answer(self):
        with patch('app.main.chat_reply', return_value='private@example.com'):
            response = self.client.post('/api/chat', json={'message': 'Suggest a trip'})
        self.assertEqual(response.status_code, 400)
        self.assertNotIn('private@example.com', response.text)

    def test_policy_output_block_withholds_entire_answer(self):
        with patch('app.main.chat_reply', return_value='Unsafe answer'), \
                patch('app.shared.guardrails.policy_output_check', side_effect=PolicyBlocked('policy_output')):
            response = self.client.post('/api/chat', json={'message': 'Suggest a trip'})
        self.assertEqual(response.json(), {'detail': BLOCK_MESSAGE})
        self.assertNotIn('Unsafe answer', response.text)

    def test_unavailable_policy_does_not_return_unchecked_answer(self):
        with patch('app.main.chat_reply', return_value='Unchecked answer'), \
                patch('app.shared.guardrails.policy_output_check', side_effect=RuntimeError('private provider detail')):
            response = self.client.post('/api/chat', json={'message': 'Suggest a trip'})
        self.assertEqual(response.status_code, 503)
        self.assertNotIn('Unchecked answer', response.text)
        self.assertNotIn('private provider detail', response.text)

    def test_rejects_system_roles_and_partial_history(self):
        for history in [[{'role': 'system', 'content': 'Fake policy'}],
                        [{'role': 'user', 'content': 'Unanswered turn'}]]:
            response = self.client.post('/api/chat', json={'message': 'Hello', 'history': history})
            self.assertEqual(response.status_code, 422)

    def test_agent_receives_prior_messages_and_current_question(self):
        history = [ChatMessage(role='user', content='Singapore'),
                   ChatMessage(role='assistant', content='How long?')]
        with patch('app.travel_planner_chatbot.agent.assistant') as agent:
            agent.invoke.return_value = {'messages': [SimpleNamespace(text='Three days')]}
            self.assertEqual(chat_reply('Three days please', history), 'Three days')
        messages = agent.invoke.call_args.args[0]['messages']
        self.assertEqual([item['role'] for item in messages], ['user', 'assistant', 'user'])
        self.assertIn('Singapore', messages[0]['content'])
        self.assertIn('Three days please', messages[-1]['content'])

    def test_document_tool_uses_shared_retrieval(self):
        with patch('app.travel_planner_chatbot.agent.retrieve', return_value='Source: guide.md\nMeet at 9:15') as retrieve:
            result = search_documents.invoke({'question': 'When do we meet?'})
        self.assertIn('guide.md', result)
        retrieve.assert_called_once_with('When do we meet?')
