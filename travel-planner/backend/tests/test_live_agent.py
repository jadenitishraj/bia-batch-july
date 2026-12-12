"""Sideband calls retain the same input, history, agent, and output checks."""
import unittest
from unittest.mock import patch

from app.shared.live_agent import guarded_voice_reply
from app.shared.guardrails import PolicyBlocked
from app.travel_planner_chatbot.schemas import ChatMessage


class LiveAgentTests(unittest.TestCase):
    def test_validated_request_uses_same_agent_and_checks_answer(self):
        history = [ChatMessage(role='user', content='Singapore'),
                   ChatMessage(role='assistant', content='What budget?')]
        with patch('app.shared.live_agent.validate_input') as incoming, \
                patch('app.shared.live_agent.validate') as history_check, \
                patch('app.shared.live_agent.chat_reply', return_value='Sample flight') as agent, \
                patch('app.shared.live_agent.validate_output') as outgoing:
            self.assertEqual(guarded_voice_reply('Under thirty thousand', history), 'Sample flight')
        incoming.assert_called_once_with('Under thirty thousand')
        self.assertEqual(history_check.call_count, 2)
        agent.assert_called_once_with('Under thirty thousand', history, voice=True)
        outgoing.assert_called_once_with('Sample flight')

    def test_input_block_never_calls_agent(self):
        with patch('app.shared.live_agent.validate_input', side_effect=PolicyBlocked('test')), \
                patch('app.shared.live_agent.chat_reply') as agent:
            with self.assertRaises(PolicyBlocked):
                guarded_voice_reply('Blocked question', [])
        agent.assert_not_called()
