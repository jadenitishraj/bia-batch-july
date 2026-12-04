import { marked } from 'marked';
import DOMPurify from 'dompurify';
import './assistant.css';

export function createAssistant() {
  const panel = document.createElement('section');
  panel.className = 'assistant-panel';
  panel.hidden = true;
  panel.innerHTML = `
    <div class="assistant-heading">
      <div><div class="eyebrow">A LITTLE HELP ALONG THE WAY</div>
      <h1>Travel Assistant</h1></div>
      <button id="new-chat" type="button">New chat</button>
    </div>
    <p class="assistant-intro">Ask about travel, explore ideas, or look something up in your documents.</p>
    <div id="chat-messages" role="log" aria-label="Conversation" aria-live="polite">
      <p id="chat-welcome">Where would you like to start? Try “Find flights from Delhi to Singapore.”</p>
    </div>
    <p id="chat-status" role="status"></p>
    <p id="chat-error" role="alert" hidden></p>
    <form id="chat-form">
      <label class="sr-only" for="chat-input">Message Travel Assistant</label>
      <textarea id="chat-input" rows="2" maxlength="4000" required placeholder="Ask a question…"></textarea>
      <button id="chat-send" type="submit">Send ↗</button>
    </form>
    <p class="chat-note">Remembers the last five exchanges until you refresh or start a new chat. Travel prices use sample data.</p>`;

  const find = selector => panel.querySelector(selector);
  let history = [];
  let busy = false;

  function showMessage(role, content) {
    const bubble = document.createElement('article');
    bubble.className = `chat-message chat-${role}`;
    const label = document.createElement('strong');
    label.textContent = role === 'user' ? 'You' : 'Travel Assistant';
    const body = document.createElement('div');
    if (role === 'user') body.textContent = content;
    else body.innerHTML = DOMPurify.sanitize(marked.parse(content));
    bubble.append(label, body);
    find('#chat-messages').append(bubble);
    return bubble;
  }

  function setBusy(value) {
    busy = value;
    for (const id of ['chat-send', 'chat-input', 'new-chat']) find(`#${id}`).disabled = value;
    find('#chat-status').textContent = value ? 'Travel Assistant is thinking…' : '';
  }

  find('#new-chat').onclick = () => {
    history = [];
    find('#chat-messages').replaceChildren();
    find('#chat-error').hidden = true;
    find('#chat-input').value = '';
    find('#chat-input').focus();
  };

  find('#chat-input').addEventListener('keydown', event => {
    if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      find('#chat-form').requestSubmit();
    }
  });

  find('#chat-form').onsubmit = async event => {
    event.preventDefault();
    const message = find('#chat-input').value.trim();
    if (busy || !message) return;
    find('#chat-welcome')?.remove();
    find('#chat-error').hidden = true;
    const bubble = showMessage('user', message);
    setBusy(true);
    try {
      const response = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message, history }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Please check your message.');
      if (data.guardrails?.allowed !== true || typeof data.answer !== 'string') {
        throw new Error('Content blocked due to policy.');
      }
      showMessage('assistant', data.answer);
      history = [...history, { role: 'user', content: message },
        { role: 'assistant', content: data.answer }].slice(-10);
      find('#chat-input').value = '';
    } catch (error) {
      bubble.remove();
      find('#chat-error').textContent = error.message || 'Could not connect. Please try again.';
      find('#chat-error').hidden = false;
    } finally {
      setBusy(false);
      find('#chat-input').focus();
    }
  };
  return panel;
}
