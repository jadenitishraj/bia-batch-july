"""A synthetic WAV checks the entire API flow without paid model calls."""
import base64
import json
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import httpx
from fastapi.testclient import TestClient

from main import app

WAV = b'RIFF' + b'\0' * 4 + b'WAVE' + b'\0' * 36


class VoiceTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_one_request_calls_transcription_agent_and_speech_in_order(self):
        calls = []
        def model_server(request):
            calls.append(request.url.path)
            if request.url.path.endswith('transcriptions'):
                return httpx.Response(200, json={'text': 'My package arrived damaged'})
            self.assertEqual(json.loads(request.content)['input'], 'What damage do you see?')
            return httpx.Response(200, content=WAV)
        model_client = httpx.AsyncClient(transport=httpx.MockTransport(model_server))
        agent = SimpleNamespace(ainvoke=AsyncMock(return_value={
            'messages': [SimpleNamespace(text='What damage do you see?')]}))
        with patch('main.httpx.AsyncClient', return_value=model_client), patch('main.agent', agent):
            response = self.client.post('/api/voice', files={'file': ('sample.wav', WAV)}, data={'history': '[]'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {'question': 'My package arrived damaged',
            'answer': 'What damage do you see?', 'audio': base64.b64encode(WAV).decode()})
        self.assertEqual(calls, ['/v1/audio/transcriptions', '/v1/audio/speech'])
        self.assertEqual(agent.ainvoke.call_args.args[0]['messages'][0]['role'], 'user')

    def test_bad_audio_and_invalid_history_do_not_call_models(self):
        with patch('main.httpx.AsyncClient') as model:
            bad = self.client.post('/api/voice', files={'file': ('bad.wav', b'bad')})
            self.assertEqual(bad.status_code, 422)
            for history in ['invalid', '[{}]', json.dumps([{'role': 'system', 'content': 'bad'}]),
                            json.dumps([{'role': 'user', 'content': 'Hi'}])]:
                result = self.client.post('/api/voice', files={'file': ('a.wav', WAV)}, data={'history': history})
                self.assertEqual(result.status_code, 422)
        model.assert_not_called()

    def test_model_failure_returns_a_safe_error(self):
        model_client = httpx.AsyncClient(transport=httpx.MockTransport(
            lambda request: httpx.Response(500, text='private-provider-payload')))
        with patch('main.httpx.AsyncClient', return_value=model_client):
            response = self.client.post('/api/voice', files={'file': ('a.wav', WAV)})
        self.assertEqual(response.status_code, 503)
        self.assertNotIn('private-provider-payload', response.text)

    def test_unexpected_origin_and_unconfigured_key_stop_early(self):
        with patch('main.httpx.AsyncClient') as model:
            response = self.client.post('/api/voice', files={'file': ('a.wav', WAV)},
                                        headers={'Origin': 'https://unrelated.example'})
            self.assertEqual(response.status_code, 403)
            with patch.dict('os.environ', {'OPENAI_API_KEY': ''}):
                response = self.client.post('/api/voice', files={'file': ('a.wav', WAV)})
                self.assertEqual(response.status_code, 503)
        model.assert_not_called()
