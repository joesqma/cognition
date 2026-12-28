"""What each chat costs, from the token counts the API sends back.

Only the counts are kept, in memory, while a script runs. Chats are never kept.
"""
import atexit
import threading
from contextlib import contextmanager

import splitter

# Dollars per million tokens: (what we send, what comes back, thinking included).
# From platform.claude.com/docs/en/about-claude/pricing on 2026-12-28, for
# prompts up to 100,000 tokens. Ours are far smaller than that.
PRICES = {"claude-haiku-5-5": (0.10, 0.50)}

chats = []                     # the cost of each chat, in dollars
_now = threading.local()


def cost(usage, model=splitter.MODEL):
    sent, back = PRICES[model]
    return (usage.input_tokens * sent + usage.output_tokens * back) / 1e6


def _add(usage):
    if getattr(_now, "costs", None) is not None:
        _now.costs.append(cost(usage))


@contextmanager
def one_chat():
    """Everything Claude is sent inside this block counts as one chat."""
    if getattr(_now, "costs", None) is not None:
        yield                  # already inside a chat
        return
    _now.costs = []
    try:
        yield
    finally:
        if _now.costs:         # nothing, if the chat never reached Claude
            chats.append(sum(_now.costs))
        _now.costs = None


def report():
    if not chats:
        return "\nCost: nothing, because no chat reached Claude"
    average = sum(chats) / len(chats)
    return (f"\nCost of the {len(chats)} chats Claude read: average ${average:.5f}, "
            f"highest ${max(chats):.5f}, so 100 chats cost about ${average * 100:.2f}")


def start():
    """Count every call from here on, and print the cost when the script ends."""
    splitter.on_usage = _add
    atexit.register(lambda: print(report(), flush=True))
