"""Backend-owned delegation, replay deduplication, and correction cancellation."""
import asyncio
import json
import unittest
from unittest.mock import AsyncMock, patch

from app.shared.guardrails import BLOCK_MESSAGE, PolicyBlocked
from app.shared.live_tasks import LiveConversation


class LiveTaskTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.socket = AsyncMock()
        self.live = LiveConversation(self.socket)
        self.addAsyncCleanup(self.live.close)

    def caption(self, text, event_id='caption-one', start=0):
        self.live.handle({'type': 'session.input_transcript.delta', 'event_id': event_id,
                          'delta': text, 'start_ms': start})

    def delegate(self, task_id='task-one', offset=1000):
        self.live.handle({'type': 'session.delegation.created', 'offset_ms': offset,
                          'delegation': {'id': task_id, 'target': 'client'}})

    async def test_replayed_events_and_delegations_run_the_agent_once(self):
        self.caption('Find Singapore flights.')
        self.caption('Find Singapore flights.')
        with patch('app.shared.live_tasks.guarded_voice_reply', return_value='Two sample flights.') as agent:
            self.delegate()
            await self.live.pending
            self.delegate()
        agent.assert_called_once_with('Find Singapore flights.', [])
        result = json.loads(self.socket.send.call_args.args[0])
        self.assertEqual(result, {'type': 'session.commentary.append',
                                 'delegation_id': 'task-one', 'content': 'Two sample flights.'})

    async def test_follow_up_gets_completed_history(self):
        self.caption('Singapore flights')
        with patch('app.shared.live_tasks.guarded_voice_reply', return_value='What budget?') as agent:
            self.delegate()
            await self.live.pending
            self.caption('Under thirty thousand', event_id='caption-two', start=2000)
            self.delegate('task-two', 2500)
            await self.live.pending
        history = agent.call_args.args[1]
        self.assertEqual([item.role for item in history], ['user', 'assistant'])
        self.assertEqual(history[0].content, 'Singapore flights')

    async def test_correction_keeps_original_question_and_discards_late_work(self):
        began = asyncio.Event()
        release = asyncio.Event()
        calls = []

        async def thread(function, question, history):
            calls.append(question)
            if len(calls) == 1:
                began.set()
                try:
                    await release.wait()
                except asyncio.CancelledError:
                    await release.wait()
                return 'Old Delhi result'
            return 'Mumbai result'

        self.caption('Find Delhi flights')
        with patch('app.shared.live_tasks.asyncio.to_thread', side_effect=thread):
            self.delegate()
            await began.wait()
            old_task = self.live.pending
            self.caption('Mumbai, not Delhi', event_id='caption-two', start=2000)
            self.delegate('task-two', 2500)
            await self.live.pending
            release.set()
            await old_task
        self.assertEqual(calls[1], 'Find Delhi flights\nMumbai, not Delhi')
        self.assertEqual(self.socket.send.await_count, 1)
        self.assertIn('Mumbai result', self.socket.send.call_args.args[0])

    async def test_policy_blocks_and_private_failures_are_not_relayed(self):
        for error, expected in [(PolicyBlocked('test'), BLOCK_MESSAGE),
                                (RuntimeError('private credential'), 'could not finish')]:
            live = LiveConversation(self.socket)
            live.handle({'type': 'session.input_transcript.delta', 'delta': 'A question'})
            with patch('app.shared.live_tasks.guarded_voice_reply', side_effect=error):
                live.handle({'type': 'session.delegation.created', 'offset_ms': 500,
                             'delegation': {'id': 'task', 'target': 'client'}})
                await live.pending
            content = json.loads(self.socket.send.call_args.args[0])['content']
            self.assertIn(expected, content)
            self.assertNotIn('private credential', content)
            await live.close()

    async def test_missing_caption_requests_repeat_and_closed_session_ignores_events(self):
        self.delegate()
        await self.live.pending
        self.assertIn('repeat', self.socket.send.call_args.args[0])
        await self.live.close()
        self.caption('Late question')
        self.delegate('late-task')
        self.assertEqual(self.socket.send.await_count, 1)
