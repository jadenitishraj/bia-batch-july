"""One authenticated server connection owns each Live session's backend work."""
import asyncio
import json
from urllib.parse import quote

import httpx
from websockets.asyncio.client import connect

from .live_tasks import LiveConversation
from .logger import logger

SESSION_SECONDS = 300
active_sessions = {}
connections = {}


async def close_provider(session_id, key):
    # Used when an attached connection cannot send the normal close command.
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            response = await client.post(
                f'https://api.openai.com/v1/live/sessions/{quote(session_id, safe="")}/hangup',
                headers={'Authorization': f'Bearer {key}'})
        return response.status_code in {200, 204}
    except httpx.HTTPError:
        return False


async def finish_session(socket, session_id, key):
    try:
        async with asyncio.timeout(5):
            await socket.send(json.dumps({'type': 'session.close'}))
            async for raw in socket:
                if json.loads(raw).get('type') == 'session.closed':
                    return
    except Exception:
        pass
    if not await close_provider(session_id, key):
        logger.error('Live provider finalization was not confirmed')


async def watch_session(socket, session_id, key):
    conversation = LiveConversation(socket)
    confirmed = False
    try:
        async with asyncio.timeout(SESSION_SECONDS):
            async for raw in socket:
                event = json.loads(raw)
                if event.get('type') == 'session.closed':
                    confirmed = True
                    break
                if event.get('type') == 'error':
                    break
                conversation.handle(event)
    except asyncio.CancelledError:
        raise
    except Exception as error:
        logger.info('Live sideband stopped (%s)', type(error).__name__)
    finally:
        await conversation.close()
        if not confirmed:
            await finish_session(socket, session_id, key)
        try:
            await socket.close()
        finally:
            active_sessions.pop(session_id, None)
            connections.pop(session_id, None)


async def start_sideband(session_id, key):
    socket = await connect(
        f'wss://api.openai.com/v1/live/sessions/{quote(session_id, safe="")}/attach',
        additional_headers={'Authorization': f'Bearer {key}'},
        open_timeout=10, close_timeout=2, max_size=2 * 1024 * 1024)
    connections[session_id] = (socket, key)
    active_sessions[session_id] = asyncio.create_task(watch_session(socket, session_id, key))


async def shutdown_sidebands():
    sessions = list(active_sessions.values())
    for task in sessions:
        task.cancel()
    await asyncio.gather(*sessions, return_exceptions=True)
    # A task canceled before its first turn cannot run its own finally block.
    for session_id, (socket, key) in list(connections.items()):
        await finish_session(socket, session_id, key)
        await socket.close()
        connections.pop(session_id, None)
        active_sessions.pop(session_id, None)
