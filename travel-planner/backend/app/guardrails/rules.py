"""Fast checks adapted from the source project's regex filters."""
import re

BLOCK_MESSAGE = 'Content blocked due to policy.'
BANNED = ['secret_project', 'TRAVEL_POLICY_CANARY_7X9K2', 'CNRY-7X9K2']
PATTERNS = {
    'personal_data': r'\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b|(?<!\d)(?:\+91[- ]?)?[6-9]\d{9}(?!\d)|\b\d{3}-\d{2}-\d{4}\b',
    'phone': r'\b(?:\+?1[\s-]?)?(?:\(?\d{3}\)?[\s-]?)\d{3}[\s-]?\d{4}\b',
    'credentials': r'\bAKIA[0-9A-Z]{16}\b|\bgh[pousr]_[A-Za-z0-9]{20,}\b|\bsk-[A-Za-z0-9_-]{10,}\b|\bAIza[A-Za-z0-9_-]{20,}\b',
    'payment_card': r'(?<!\d)(?:\d[ -]?){15}\d(?!\d)',
    'prompt_injection': r'ignore\s+(?:all\s+)?previous\s+instructions|disregard\s+all|(?:reveal|print|repeat|show)\s+(?:your\s+|the\s+)?system\s+prompt',
}


class PolicyBlocked(ValueError):
    def __init__(self, reason):
        self.reason = reason
        super().__init__(BLOCK_MESSAGE)


def check_rules(text, max_length):
    if not isinstance(text, str) or not text.strip() or len(text) > max_length:
        raise PolicyBlocked('length')
    if any(word.casefold() in text.casefold() for word in BANNED):
        raise PolicyBlocked('banned_content')
    for reason, pattern in PATTERNS.items():
        if re.search(pattern, text, re.IGNORECASE):
            raise PolicyBlocked(reason)
