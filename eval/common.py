"""Shared by the live tests. These call Claude, so they need ANTHROPIC_API_KEY."""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

import app as server  # noqa: E402
import cost  # noqa: E402
import splitter  # noqa: E402

server.EXAMPLES = {}   # always read live, even for the saved examples
cost.start()


def read(chat):
    """Send a chat through the real server route."""
    with cost.one_chat():
        return server.app.test_client().post("/api/split", json={"chat": chat}).get_json()


def each(function, items, workers=6):
    def one(item):
        with cost.one_chat():
            return function(item)
    with ThreadPoolExecutor(workers) as pool:
        return list(pool.map(one, items))


def result(data):
    return "ok" if data["ok"] else data["reason"]


def stop_if_not_ready(data):
    if not data["ok"] and data["reason"] in ("setup", "unavailable", "busy"):
        sys.exit(f"Claude could not be reached ({data['reason']}). Check ANTHROPIC_API_KEY.")
