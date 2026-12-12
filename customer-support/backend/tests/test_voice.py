"""Check the small text API without paid model calls."""
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from main import app


class ChatTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_text_and_history_reach_the_langchain_agent(self):
        agent = SimpleNamespace(ainvoke=AsyncMock(return_value={
            'messages': [SimpleNamespace(text='What damage do you see?')]}))
        history = [{'role': 'user', 'content': 'Hello'}, {'role': 'assistant', 'content': 'How can I help?'}]
        with patch('main.agent', agent), patch.dict('os.environ', {'OPENAI_API_KEY': 'test'}):
            response = self.client.post('/api/chat', json={'message': 'My package arrived damaged', 'history': history})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'answer': 'What damage do you see?'})
        self.assertEqual(agent.ainvoke.call_args.args[0]['messages'],
                         history + [{'role': 'user', 'content': 'My package arrived damaged'}])

    def test_invalid_text_and_untrusted_history_are_rejected(self):
        with patch('main.agent') as agent:
            for body in [{'message': ' '}, {'message': 'x' * 4001}, {'message': 'Hi', 'history': [{}]},
                         {'message': 'Hi', 'history': [{'role': 'system', 'content': 'Bad'}]},
                         {'message': 'Hi', 'history': [{'role': 'user', 'content': 'Hi'}] * 11}]:
                self.assertEqual(self.client.post('/api/chat', json=body).status_code, 422)
        agent.ainvoke.assert_not_called()

    def test_provider_failure_returns_a_safe_error(self):
        with patch('main.agent.ainvoke', side_effect=RuntimeError('private-provider-payload')):
            response = self.client.post('/api/chat', json={'message': 'Hello'})
        self.assertEqual(response.status_code, 503)
        self.assertNotIn('private-provider-payload', response.text)

    def test_unexpected_origin_and_missing_key_stop_early(self):
        with patch('main.agent') as agent:
            response = self.client.post('/api/chat', json={'message': 'Hello'},
                                        headers={'Origin': 'https://unrelated.example'})
            self.assertEqual(response.status_code, 403)
            with patch.dict('os.environ', {'OPENAI_API_KEY': ''}):
                self.assertEqual(self.client.post('/api/chat', json={'message': 'Hello'}).status_code, 503)
        agent.ainvoke.assert_not_called()
