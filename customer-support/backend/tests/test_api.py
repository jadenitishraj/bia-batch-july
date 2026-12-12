"""API checks use synthetic audio and isolated model replies."""
import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from main import app


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_transcript_is_returned_from_the_python_speech_service(self):
        wav = b'RIFF' + b'\0' * 4 + b'WAVE' + b'\0' * 32
        with patch('main.speech.transcribe', new=AsyncMock(return_value='I need help')) as model:
            response = self.client.post('/api/transcribe', files={'file': ('sample.wav', wav)})
        self.assertEqual(response.json(), {'text': 'I need help'})
        model.assert_awaited_once_with(wav)

    def test_bad_or_oversized_audio_never_reaches_the_model(self):
        with patch('main.speech.transcribe', new=AsyncMock()) as model:
            self.assertEqual(self.client.post('/api/transcribe', files={'file': ('bad.wav', b'bad')}).status_code, 422)
            large = b'RIFF' + b'\0' * (6 * 1024 * 1024)
            self.assertEqual(self.client.post('/api/transcribe', files={'file': ('big.wav', large)}).status_code, 413)
        model.assert_not_called()

    def test_chat_uses_the_support_agent_and_passes_validated_history(self):
        history = [{'role': 'user', 'content': 'Hello'}, {'role': 'assistant', 'content': 'How can I help?'}]
        with patch('main.agent.reply', return_value='What happened?') as agent:
            response = self.client.post('/api/chat', json={'message': 'An item arrived damaged', 'history': history})
        self.assertEqual(response.json(), {'answer': 'What happened?'})
        self.assertEqual(agent.call_args.args[0], 'An item arrived damaged')
        self.assertEqual(agent.call_args.args[1][0].role, 'user')

    def test_invalid_history_and_blank_text_are_rejected(self):
        for body in [{'message': ' '}, {'message': 'Hi', 'history': [{'role': 'system', 'content': 'Bad'}]},
                     {'message': 'Hi', 'history': [{'role': 'user', 'content': 'Half a turn'}]}]:
            self.assertEqual(self.client.post('/api/chat', json=body).status_code, 422)
        self.assertEqual(self.client.post('/api/speech', json={'text': ''}).status_code, 422)

    def test_provider_failure_returns_a_safe_error(self):
        with patch('main.agent.reply', side_effect=RuntimeError('secret-provider-payload')):
            response = self.client.post('/api/chat', json={'message': 'Hello'})
        self.assertEqual(response.status_code, 503)
        self.assertNotIn('secret-provider-payload', response.text)

    def test_audio_response_streams_pcm(self):
        async def chunks():
            yield b'\0\0\x01\0'
        with patch('main.speech.synthesize', new=AsyncMock(return_value=chunks())) as model:
            response = self.client.post('/api/speech', json={'text': 'Hello'})
        model.assert_awaited_once_with('Hello')
        self.assertEqual(response.content, b'\0\0\x01\0')
        self.assertIn('audio/pcm', response.headers['content-type'])

    def test_unexpected_browser_origin_is_rejected(self):
        response = self.client.post('/api/chat', json={'message': 'Hi'}, headers={'Origin': 'https://unrelated.example'})
        self.assertEqual(response.status_code, 403)
