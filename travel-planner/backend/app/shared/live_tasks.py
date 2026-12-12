"""Per-session transcripts, backend requests, and short approved results."""
import asyncio
import json

from ..travel_planner_chatbot.schemas import ChatMessage
from .guardrails import BLOCK_MESSAGE, PolicyBlocked
from .live_agent import guarded_voice_reply


class LiveConversation:
    def __init__(self, socket):
        self.socket = socket
        self.fragments = []
        self.event_ids = set()
        self.delegations = set()
        self.history = []
        self.pending = None
        self.question = ''
        self.generation = 0
        self.closed = False

    def handle(self, event):
        event_id = event.get('event_id')
        if event_id and event_id in self.event_ids:
            return
        if event_id:
            self.event_ids.add(event_id)
        if self.closed:
            return
        if event.get('type') == 'session.input_transcript.delta':
            text = event.get('delta', '')
            if isinstance(text, str):
                self.fragments.append({'text': text, 'start': event.get('start_ms', 0)})
        if event.get('type') == 'session.delegation.created':
            self.delegate(event)

    def delegate(self, event):
        delegation = event.get('delegation', {})
        task_id = delegation.get('id')
        if not task_id or delegation.get('target') != 'client' or task_id in self.delegations:
            return
        self.delegations.add(task_id)
        unfinished = self.question if self.pending and not self.pending.done() else ''
        if self.pending:
            self.pending.cancel()
        self.generation += 1
        offset = event.get('offset_ms', 0) + 250
        ready = [part for part in self.fragments if part['start'] <= offset]
        self.fragments = [part for part in self.fragments if part['start'] > offset]
        words = ''.join(part['text'] for part in ready).strip()
        self.question = '\n'.join(part for part in [unfinished, words] if part)
        self.pending = asyncio.create_task(self.reply(task_id, self.question, self.generation))

    async def reply(self, task_id, question, generation):
        try:
            if not question:
                answer = 'I could not capture the question. Please ask the user to repeat it.'
            else:
                answer = await asyncio.wait_for(
                    asyncio.to_thread(guarded_voice_reply, question, list(self.history)), 90)
                if self.closed or generation != self.generation:
                    return
                self.history = (self.history + [ChatMessage(role='user', content=question),
                    ChatMessage(role='assistant', content=answer)])[-10:]
        except PolicyBlocked:
            answer = BLOCK_MESSAGE
        except asyncio.CancelledError:
            return
        except Exception:
            answer = 'The travel backend could not finish this request. Ask the user to try again.'
        if self.closed or generation != self.generation:
            return
        self.question = ''
        await self.socket.send(json.dumps({'type': 'session.commentary.append',
                                          'delegation_id': task_id, 'content': answer}))

    async def close(self):
        self.closed = True
        self.generation += 1
        if self.pending:
            self.pending.cancel()
            await asyncio.gather(self.pending, return_exceptions=True)
