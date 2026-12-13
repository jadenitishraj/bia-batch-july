"""Check the small voice bridge without paid API calls."""
import json
import os
import unittest
from unittest.mock import AsyncMock, patch

import httpx
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.main import app
from app.shared.live import answer_questions

ORIGIN = {'Origin': 'http://127.0.0.1:5174'}
OFFER = {'sdp': 'v=0\r\nm=audio 9 UDP/TLS/RTP/SAVPF 111\r\n'}


class SessionTests(unittest.TestCase):
    def test_origin_and_offer_validation(self):
        client = TestClient(app)
        self.assertEqual(client.post('/api/live/session', json=OFFER).status_code, 403)
        for body in [{}, {'sdp': 12}, {'sdp': 'x' * 65537}]:
            self.assertEqual(client.post('/api/live/session', json=body, headers=ORIGIN).status_code, 422)

    def test_setup_attaches_python_and_returns_only_connection_answer(self):
        remote = AsyncMock()
        remote.post.return_value = httpx.Response(201, request=httpx.Request('POST', 'https://example.com'),
            json={'session': {'id': 'live_test'}, 'transport': {'sdp': 'answer', 'private': 'hidden'}})
        with patch.dict(os.environ, {'OPENAI_API_KEY': 'private-test-key'}), \
                patch('app.shared.live.httpx.AsyncClient') as client, \
                patch('app.shared.live.connect', new_callable=AsyncMock) as connect:
            client.return_value.__aenter__.return_value = remote
            response = TestClient(app).post('/api/live/session', json=OFFER, headers=ORIGIN)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json(), {'transport': {'type': 'webrtc', 'sdp': 'answer'}})
        self.assertNotIn('private', response.text)
        self.assertIn('/live_test/attach', connect.call_args.args[0])
        settings = remote.post.call_args.kwargs['json']['session']
        self.assertEqual(settings['client']['data_channel']['allowed_client_events'], ['session.close'])

    def test_provider_failure_never_exposes_details(self):
        with patch('app.shared.live.httpx.AsyncClient', side_effect=RuntimeError('private provider data')):
            response = TestClient(app).post('/api/live/session', json=OFFER, headers=ORIGIN)
        self.assertEqual(response.status_code, 503)
        self.assertNotIn('private provider data', response.text)


class VoiceBridgeTests(unittest.IsolatedAsyncioTestCase):
    def socket(self, question='Find Singapore flights.'):
        socket = AsyncMock()
        events = [
            {'type': 'session.input_transcript.delta', 'delta': question},
            {'type': 'session.delegation.created', 'delegation': {'id': 'task-one'}},
            {'type': 'session.closed'},
        ]
        socket.__aiter__.return_value = [json.dumps(event) for event in events]
        return socket

    async def test_question_calls_existing_chat_and_returns_its_answer(self):
        socket = self.socket()
        with patch('app.main.chat', return_value={'answer': 'Two sample flights.'}) as chat:
            await answer_questions(socket)
        payload = chat.call_args.args[0]
        self.assertEqual(payload.message, 'Find Singapore flights.')
        self.assertTrue(payload.voice)
        self.assertEqual(json.loads(socket.send.call_args.args[0]), {
            'type': 'session.commentary.append', 'delegation_id': 'task-one', 'content': 'Two sample flights.'})
        socket.close.assert_awaited_once()

    async def test_safe_chat_error_is_returned_without_an_unapproved_answer(self):
        socket = self.socket()
        with patch('app.main.chat', side_effect=HTTPException(400, 'Content blocked due to policy.')):
            await answer_questions(socket)
        self.assertIn('Content blocked due to policy.', socket.send.call_args.args[0])
        socket.close.assert_awaited_once()

    async def test_follow_up_has_history_and_connection_closes_on_failure(self):
        socket = self.socket()
        first = list(socket.__aiter__.return_value)
        socket.__aiter__.return_value = first[:2] + first
        with patch('app.main.chat', return_value={'answer': 'A sample answer.'}) as chat:
            await answer_questions(socket)
        self.assertEqual(len(chat.call_args.args[0].history), 2)
        broken = self.socket()
        broken.__aiter__.return_value = ['invalid JSON']
        with self.assertRaises(json.JSONDecodeError):
            await answer_questions(broken)
        broken.close.assert_awaited_once()
