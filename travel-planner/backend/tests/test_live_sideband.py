"""Live sideband attachment, five-minute limit, and server shutdown cleanup."""
import asyncio
import json
import unittest
from unittest.mock import AsyncMock, patch

from app.shared import live_sideband


class Socket:
    def __init__(self):
        self.events = asyncio.Queue()
        self.sent = []
        self.closed = False

    def __aiter__(self):
        return self

    async def __anext__(self):
        return await self.events.get()

    async def send(self, raw):
        self.sent.append(json.loads(raw))
        if self.sent[-1]['type'] == 'session.close':
            self.events.put_nowait(json.dumps({'type': 'session.closed'}))

    async def close(self):
        self.closed = True


class SidebandTests(unittest.IsolatedAsyncioTestCase):
    async def asyncTearDown(self):
        await live_sideband.shutdown_sidebands()

    async def test_attach_uses_server_auth_and_native_close_releases_registry(self):
        socket = Socket()
        socket.events.put_nowait(json.dumps({'type': 'session.closed'}))
        with patch('app.shared.live_sideband.connect', new_callable=AsyncMock, return_value=socket) as connect:
            await live_sideband.start_sideband('live_test', 'server-key')
            task = live_sideband.active_sessions['live_test']
            await task
        self.assertEqual(connect.call_args.args[0], 'wss://api.openai.com/v1/live/sessions/live_test/attach')
        self.assertEqual(connect.call_args.kwargs['additional_headers'], {'Authorization': 'Bearer server-key'})
        self.assertTrue(socket.closed)
        self.assertEqual(live_sideband.active_sessions, {})
        self.assertEqual(socket.sent, [])

    async def test_lifetime_limit_requests_close_and_waits_for_confirmation(self):
        socket = Socket()
        with patch('app.shared.live_sideband.SESSION_SECONDS', 0.01), \
                patch('app.shared.live_sideband.close_provider', new_callable=AsyncMock) as hangup:
            await live_sideband.watch_session(socket, 'live_test', 'server-key')
        self.assertEqual(socket.sent, [{'type': 'session.close'}])
        hangup.assert_not_awaited()
        self.assertTrue(socket.closed)

    async def test_shutdown_stops_attached_sessions(self):
        socket = Socket()
        with patch('app.shared.live_sideband.connect', new_callable=AsyncMock, return_value=socket):
            await live_sideband.start_sideband('live_test', 'server-key')
            await asyncio.sleep(0)
            await live_sideband.shutdown_sidebands()
        self.assertTrue(socket.closed)
        self.assertEqual(socket.sent, [{'type': 'session.close'}])
        self.assertEqual(live_sideband.active_sessions, {})

    async def test_shutdown_immediately_after_attach_also_closes_unstarted_task(self):
        socket = Socket()
        with patch('app.shared.live_sideband.connect', new_callable=AsyncMock, return_value=socket):
            await live_sideband.start_sideband('live_test', 'server-key')
            await live_sideband.shutdown_sidebands()
        self.assertTrue(socket.closed)
        self.assertEqual(socket.sent, [{'type': 'session.close'}])
        self.assertEqual(live_sideband.connections, {})
        self.assertEqual(live_sideband.active_sessions, {})

    async def test_disconnected_sideband_uses_provider_hangup_fallback(self):
        class DisconnectedSocket(Socket):
            async def __anext__(self):
                raise StopAsyncIteration

            async def send(self, raw):
                raise ConnectionError('disconnected')

        socket = DisconnectedSocket()
        with patch('app.shared.live_sideband.close_provider', new_callable=AsyncMock, return_value=True) as hangup:
            await live_sideband.watch_session(socket, 'live_test', 'server-key')
        hangup.assert_awaited_once_with('live_test', 'server-key')
        self.assertTrue(socket.closed)
