"""Same input/output guard pattern as Agents, with current public validators."""
from ..logger import logger
from .rules import BANNED, PolicyBlocked, check_rules

try:
    from guardrails import Guard
    from guardrails_ai.ban_list import BanList
    from guardrails_ai.secrets_present import SecretsPresent
    from guardrails_ai.valid_length import ValidLength
except ModuleNotFoundError:
    Guard = None
    logger.warning('Guardrails AI unavailable; deterministic policy filters remain active')


def build_guard(max_length):
    if Guard is None:
        return None
    guard = Guard(use_server=False, history_max_length=1).use(
        ValidLength(min=1, max=max_length, on_fail='exception'),
        BanList(banned_words=BANNED, max_l_dist=0, on_fail='exception'),
        SecretsPresent(on_fail='exception'),
    )
    guard.configure(allow_metrics_collection=False)
    return guard


input_guard = build_guard(4000)
output_guard = build_guard(60000)


def validate(guard, text, max_length):
    check_rules(text, max_length)
    if guard is not None:
        try:
            if not guard.validate(text).validation_passed:
                raise PolicyBlocked('validator')
        except Exception:  # noqa: BLE001 - Fail closed without exposing validator payloads.
            raise PolicyBlocked('validator') from None


def validate_input(text):
    validate(input_guard, text, 4000)


def validate_output(text):
    validate(output_guard, text, 60000)
