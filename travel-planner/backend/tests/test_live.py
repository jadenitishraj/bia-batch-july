"""Live signaling stays local; only the server can use the OpenAI API key."""
import os
import unittest
from unittest.mock import AsyncMock, patch

import httpx
from fastapi.testclient import TestClient

from app.main import app
from app.shared.live import session_config

OFFER = {'sdp': 'v=0\r\nm=audio 9 UDP/TLS/RTP/SAVPF 111\r\n'}
ORIGIN = {'Origin': 'http://127.0.0.1:5174'}


class LiveTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_untrusted_origin_never_calls_provider(self):
        with patch('app.shared.live.httpx.AsyncClient') as client:
            response = self.client.post('/api/live/session', json=OFFER,
                                        headers={'Origin': 'https://unknown.example'})
        self.assertEqual(response.status_code, 403)
        client.assert_not_called()

    def test_invalid_or_large_offer_is_rejected(self):
        for payload in [{}, {'sdp': 12}, {'sdp': 'not audio'}, {'sdp': 'v=0'}]:
            response = self.client.post('/api/live/session', json=payload, headers=ORIGIN)
            self.assertEqual(response.status_code, 422)
        response = self.client.post('/api/live/session', content=b'x' * 65537, headers=ORIGIN)
        self.assertEqual(response.status_code, 413)

    def test_missing_key_is_actionable(self):
        with patch.dict(os.environ, {'OPENAI_API_KEY': ''}):
            response = self.client.post('/api/live/session', json=OFFER, headers=ORIGIN)
        self.assertEqual(response.status_code, 503)
        self.assertIn('backend environment', response.text)

    def test_only_sdp_and_session_id_reach_browser(self):
        provider = httpx.Response(201, json={
            'session': {'id': 'live_test', 'private_metadata': 'hidden'},
            'transport': {'type': 'webrtc', 'sdp': 'answer'}, 'private': 'not returned'})
        remote = AsyncMock()
        remote.post.return_value = provider
        with patch.dict(os.environ, {'OPENAI_API_KEY': 'test-server-secret'}), \
                patch('app.shared.live.start_sideband', new_callable=AsyncMock) as sideband, \
                patch('app.shared.live.httpx.AsyncClient') as client:
            client.return_value.__aenter__.return_value = remote
            response = self.client.post('/api/live/session', json=OFFER, headers=ORIGIN)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json(), {'session': {'id': 'live_test'},
                                          'transport': {'type': 'webrtc', 'sdp': 'answer'}})
        self.assertNotIn('secret', response.text)
        body = remote.post.call_args.kwargs['json']
        self.assertEqual(body['session']['delegation'], {'type': 'client'})
        self.assertFalse(body['session']['store'])
        self.assertEqual(body['transport']['sdp'], OFFER['sdp'])
        sideband.assert_awaited_once_with('live_test', 'test-server-secret')

    def test_attach_failure_closes_provider_and_never_returns_sdp(self):
        remote = AsyncMock()
        remote.post.return_value = httpx.Response(201, json={
            'session': {'id': 'live_test'}, 'transport': {'sdp': 'private answer'}})
        with patch('app.shared.live.httpx.AsyncClient') as client, \
                patch('app.shared.live.start_sideband', side_effect=RuntimeError('private socket error')), \
                patch('app.shared.live.close_provider', new_callable=AsyncMock) as close:
            client.return_value.__aenter__.return_value = remote
            response = self.client.post('/api/live/session', json=OFFER, headers=ORIGIN)
        self.assertEqual(response.status_code, 503)
        self.assertNotIn('private', response.text)
        close.assert_awaited_once()

    def test_provider_errors_never_leak_provider_body(self):
        for status in [400, 401, 403, 404, 429, 500]:
            remote = AsyncMock()
            remote.post.return_value = httpx.Response(status, json={'error': 'private provider payload'})
            with patch('app.shared.live.httpx.AsyncClient') as client:
                client.return_value.__aenter__.return_value = remote
                response = self.client.post('/api/live/session', json=OFFER, headers=ORIGIN)
            self.assertEqual(response.status_code, 503)
            self.assertNotIn('private provider payload', response.text)

    def test_session_configuration_retains_tools_and_short_voice_style(self):
        config = session_config()
        self.assertEqual(config['wake_policy'], {'type': 'speech'})
        self.assertIn('at most 30 words', config['instructions'])
        self.assertIn('searching uploaded documents', config['instructions'])
        self.assertEqual(config['client']['data_channel']['allowed_client_events'], ['session.close'])

    def test_application_shutdown_cleans_up_attached_sessions(self):
        with patch('app.shared.live.shutdown_sidebands', new_callable=AsyncMock) as shutdown:
            with TestClient(app) as client:
                self.assertEqual(client.get('/api/health').status_code, 200)
        shutdown.assert_awaited_once()
