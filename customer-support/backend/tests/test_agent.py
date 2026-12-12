import unittest
from types import SimpleNamespace
from unittest.mock import patch

from agent import reply


class AgentTests(unittest.TestCase):
    def test_short_support_agent_has_no_travel_tools_or_claimed_account_access(self):
        with patch.dict('os.environ', {'OPENAI_API_KEY': 'test-only'}), \
                patch('agent.ChatOpenAI'), patch('agent.create_agent') as factory:
            factory.return_value.invoke.return_value = {'messages': [SimpleNamespace(text='How can I help?')]}
            self.assertEqual(reply('Hello', []), 'How can I help?')
        self.assertEqual(factory.call_args.kwargs['tools'], [])
        self.assertIn('at most 30 words', factory.call_args.kwargs['system_prompt'])
        self.assertIn('Never invent policies', factory.call_args.kwargs['system_prompt'])

    def test_unconfigured_agent_does_not_attempt_a_model_call(self):
        with patch.dict('os.environ', {'OPENAI_API_KEY': ''}), patch('agent.ChatOpenAI') as model, \
                self.assertRaises(RuntimeError):
            reply('Hello', [])
        model.assert_not_called()
