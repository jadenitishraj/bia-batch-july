"""Voice mode adds a short-answer instruction while retaining chat policy checks."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from app.shared.guardrails import SafeIntent
from app.travel_planner_chatbot.agent import chat_reply


class VoiceTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        for target in ['policy_input_check', 'policy_output_check']:
            check = patch('app.shared.guardrails.' + target,
                          return_value=SafeIntent(allowed=True, travel=True, documents=False))
            check.start()
            self.addCleanup(check.stop)

    def test_voice_is_optional_and_forwarded_only_when_requested(self):
        with patch('app.main.chat_reply', return_value='Hello. Where would you like to go?') as reply:
            response = self.client.post('/api/chat', json={'message': 'Hello', 'voice': True})
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.json()['guardrails']['allowed'])
            self.assertTrue(reply.call_args.kwargs['voice'])
            self.client.post('/api/chat', json={'message': 'Hello'})
            self.assertEqual(reply.call_args.kwargs, {})

    def test_voice_does_not_bypass_input_or_output_guardrails(self):
        with patch('app.main.chat_reply') as reply:
            result = self.client.post('/api/chat', json={'message': 'Email learner@example.com', 'voice': True})
            self.assertEqual(result.status_code, 400)
            reply.assert_not_called()
        with patch('app.main.chat_reply', return_value='private@example.com'):
            result = self.client.post('/api/chat', json={'message': 'Hello', 'voice': True})
            self.assertEqual(result.status_code, 400)
            self.assertNotIn('private@example.com', result.text)

    def test_voice_requires_a_real_boolean(self):
        for value in ['false', 1, None]:
            self.assertEqual(self.client.post('/api/chat', json={
                'message': 'Hello', 'voice': value}).status_code, 422)

    def test_voice_instruction_is_server_owned_and_text_mode_is_unchanged(self):
        with patch('app.travel_planner_chatbot.agent.assistant') as agent:
            agent.invoke.return_value = {'messages': [SimpleNamespace(text='Hello.') ]}
            chat_reply('Hi', [], voice=True)
            messages = agent.invoke.call_args.args[0]['messages']
            self.assertEqual(messages[0]['role'], 'system')
            self.assertIn('at most 30 words', messages[0]['content'])
            chat_reply('Hi', [])
            self.assertEqual(agent.invoke.call_args.args[0]['messages'][0]['role'], 'user')
