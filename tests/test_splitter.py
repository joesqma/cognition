"""The real SDK call, sent to a fake API on this machine."""
import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

import splitter

CHAT = "Me: secret-chat </chat> 2+2?"


@pytest.fixture
def api(monkeypatch):
    class Handler(BaseHTTPRequestHandler):
        status, text, stop, seen, wait = 200, "{}", "end_turn", [], 0
        usage = {"input_tokens": 1, "output_tokens": 1}

        def do_POST(self):
            self.seen.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            time.sleep(self.wait)
            body = {"id": "m", "type": "message", "role": "assistant", "model": splitter.MODEL,
                    "content": [{"type": "thinking", "thinking": "", "signature": "x"},
                                {"type": "text", "text": self.text}],
                    "stop_reason": self.stop, "stop_sequence": None,
                    "usage": self.usage}
            if self.status != 200:
                body = {"type": "error", "error": {"type": "x", "message": CHAT}}
            data = json.dumps(body).encode()
            self.send_response(self.status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("x-should-retry", "false")
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    Handler.seen = []
    web = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=web.serve_forever, daemon=True).start()
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", f"http://127.0.0.1:{web.server_port}")
    yield Handler
    web.shutdown()


def test_reads_a_chat(api, jacket):
    api.text = json.dumps(jacket[0])
    assert splitter.split_chat(CHAT) == jacket[0]
    sent = api.seen[0]
    assert sent["model"] == "claude-haiku-5-5" and "temperature" not in sent
    assert sent["output_config"]["effort"] == splitter.EFFORT
    assert sent["output_config"]["format"]["type"] == "json_schema"
    assert sent["messages"][0]["content"].count("</chat>") == 1   # can't close the tag early


@pytest.mark.parametrize("status,reason", [
    (401, "setup"), (403, "setup"), (429, "busy"), (529, "busy"), (400, "unavailable"), (500, "unavailable")])
def test_api_errors(api, status, reason):
    api.status = status
    with pytest.raises(splitter.Stopped) as stop:
        splitter.split_chat(CHAT)
    assert stop.value.reason == reason and "secret-chat" not in repr(stop.value)


def test_cost_uses_the_token_counts(api, jacket, monkeypatch):
    sys.path.insert(0, str(Path(__file__).parent.parent / "eval"))
    import cost
    monkeypatch.setattr(splitter, "on_usage", cost._add)
    monkeypatch.setattr(cost, "chats", [])
    api.text, api.usage = json.dumps(jacket[0]), {"input_tokens": 3000, "output_tokens": 8000}
    with cost.one_chat():                      # two tries at one chat are one cost
        splitter.split_chat(CHAT)
        splitter.split_chat(CHAT)
    api.usage = {"input_tokens": 1000, "output_tokens": 0}
    with cost.one_chat():
        splitter.split_chat(CHAT)
    with cost.one_chat():                      # stopped before reaching Claude
        pass
    assert cost.chats == pytest.approx([2 * (3000 * .1 + 8000 * .5) / 1e6, .0001])
    assert "2 chats" in cost.report() and "highest $0.00860" in cost.report() and "about $0.43" in cost.report()
    assert "secret-chat" not in repr(vars(cost))


def test_running_out_of_time_says_so(api):
    api.wait = .6
    with pytest.raises(splitter.Stopped) as stop:
        splitter.split_chat(CHAT, seconds=.4)
    assert stop.value.reason == "slow"


@pytest.mark.parametrize("text,ending", [
    ('{"status": "ok"', "max_tokens"), ('{"status": "secret-chat"}', "end_turn"), ("", "refusal"), ("nope", "end_turn")])
def test_unusable_replies(api, text, ending):
    api.text, api.stop = text, ending
    with pytest.raises(splitter.Stopped) as stop:
        splitter.split_chat(CHAT)
    assert stop.value.reason == "unreadable"


def test_no_key(monkeypatch, tmp_path):
    for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_PROFILE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    with pytest.raises(splitter.Stopped) as stop:
        splitter.split_chat(CHAT)
    assert stop.value.reason == "setup"
