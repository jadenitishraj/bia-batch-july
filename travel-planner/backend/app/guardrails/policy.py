"""One shared content policy, adapted from Documents/agents."""
from html import escape
from pathlib import Path

POLICY = Path(__file__).with_name('content_policy.txt').read_text()


def with_policy(prompt):
    return POLICY + '\n' + prompt


def wrap_user_input(text):
    return '<user_input>\n' + escape(text) + '\n</user_input>'
