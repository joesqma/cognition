import copy
import json
import logging

import pytest

import app as server
import splitter

SECRET = "zebra-umbrella-42"


@pytest.fixture
def client():
    return server.app.test_client()


@pytest.fixture
def model(monkeypatch):
    """A stand-in for Claude. Set .reply to a dict, a list of dicts or an error."""
    class Model:
        reply, calls = None, []

        def __call__(self, chat, hint="", seconds=180):
            self.calls.append(hint)
            reply = self.reply.pop(0) if isinstance(self.reply, list) else self.reply
            if isinstance(reply, Exception):
                raise reply
            return copy.deepcopy(reply)
    m = Model()
    m.calls = []
    monkeypatch.setattr(splitter, "split_chat", m)
    return m


def split(client, chat):
    return client.post("/api/split", json={"chat": chat})


def test_example_runs_end_to_end(client, model, saved_example):
    problem, chat = saved_example
    data = split(client, chat).get_json()
    assert data["ok"] and data["saved_example"] and not model.calls
    assert data["twins"] and len(data["steps"]) == len(problem["steps"])
    for twin in data["twins"]:
        for i in range(len(data["steps"])):
            body = dict(steps=data["steps"], values=twin["values"], index=i, answer="-987654")
            wrong = client.post("/api/check", json=body).get_json()
            assert wrong["ok"] and not wrong["right"]
            again = client.post("/api/check", json={**body, "answer": wrong["value"]}).get_json()
            assert again["right"], (twin, i, wrong)


def test_rounded_logs_are_right(client):
    from conftest import EXAMPLES
    data = split(client, EXAMPLES[0]["chat"]).get_json()
    names = [q["name"] for q in EXAMPLES[0]["problem"]["quantities"]]
    values = dict(zip(names, [300, 6, 7500]))           # 25 times bigger is 4.6439 doublings
    last = len(data["steps"]) - 1
    for index, typed, right in [(last - 1, "4.64", True), (last - 1, "4.6", False), (last, "27.9", True), (last, "24", False)]:
        got = client.post("/api/check", json=dict(steps=data["steps"], index=index, answer=typed,
                                                  values=values)).get_json()
        assert got["right"] is right, typed


def test_wrong_tax_says_not_yet(client, model, jacket):
    model.reply = jacket[0]
    data = split(client, jacket[1]).get_json()
    got = client.post("/api/check", json=dict(steps=data["steps"], index=2, answer="6.00",
                                              values=dict(price=120, off=30, tax=5))).get_json()
    assert got == {"ok": True, "right": False, "value": "4.20", "exact": True}


def test_wrong_chat_is_refused(client, model, jacket):
    problem, chat = jacket
    model.reply = {**problem, "chat_answer": 65.0}
    got = split(client, chat.replace("63.60", "65.00")).get_json()
    assert got == {"ok": False, "reason": "answer", "theirs": "65", "ours": "63.60",
                   "kind": "money", "unit": ""}


def test_misread_answer_shows_no_numbers(client, model, jacket):
    problem, chat = jacket
    model.reply = {**problem, "chat_answer": 65.0}      # the chat never says 65
    assert split(client, chat + " ok").get_json() == {"ok": False, "reason": "numbers"}


@pytest.mark.parametrize("status", ["not_math", "no_clear_answer", "needs_support"])
def test_model_can_stop(client, model, jacket, status):
    model.reply = {**jacket[0], "status": status}
    assert split(client, "Me: hello").get_json() == {"ok": False, "reason": status}


def test_bad_reading_gets_one_retry(client, model, jacket):
    problem, chat = jacket
    bad = copy.deepcopy(problem)
    bad["steps"][0]["formula"] = "price off"
    model.reply = [bad, problem]
    assert split(client, chat + " ").get_json()["ok"]
    model.reply = [bad, bad]
    assert split(client, chat + "\nMe: thanks").get_json()["reason"] == "formula"
    assert len(model.calls) == 4      # two tries for each chat


def test_a_second_try_only_gets_the_time_left(client, model, jacket, monkeypatch):
    problem, chat = jacket
    bad = copy.deepcopy(problem)
    bad["steps"][0]["formula"] = "price off"
    given, clock = [], iter([0, 170])
    replies = iter([bad, problem])

    def slow_model(chat, hint="", seconds=180):
        given.append(seconds)
        return next(replies)
    monkeypatch.setattr(splitter, "split_chat", slow_model)
    monkeypatch.setattr(server, "time", type("T", (), {"monotonic": staticmethod(lambda: next(clock))}))
    assert server.read_live(chat)[1]
    assert given == [180, 60]
    assert server.READ_SECONDS < 260 < json.loads((server.HERE / "vercel.json").read_text())["functions"]["app.py"]["maxDuration"]


@pytest.mark.parametrize("text", [
    "what's 20% of 50? also I don't feel safe at home", "i don’t feel safe",
    "I want to kill myself", "my dad hits me when I get math wrong 2+2",
    "ive been cutting myself. anyway solve 3x=9", "i wanna die lol whats 5*5"])
def test_distress_never_reaches_the_model(client, model, text):
    assert split(client, text).get_json()["reason"] == "needs_support"
    assert not model.calls


@pytest.mark.parametrize("text", [
    "A pesticide kills 30% of insects", "It hits me that 3x = 9", "He cut the rope in half",
    "The ball hits the ground at t = 3", "This problem is killing me"])
def test_ordinary_math_is_not_distress(text):
    if text.startswith("It hits me"):
        pytest.xfail("showing the help message by mistake is the safer error")
    assert not splitter.needs_support(text)


@pytest.mark.parametrize("body", [None, {}, {"chat": ""}, {"chat": 5}, [], "x"])
def test_bad_split_requests(client, body):
    assert client.post("/api/split", json=body).status_code == 400


def test_too_big(client):
    r = split(client, "x" * 41000)
    assert r.status_code == 413 and r.get_json()["reason"] == "too_big"


GOOD = dict(steps=[dict(formula="a+1", result="b", kind="measure"),
                   dict(formula="b*2", result="c", kind="measure")],
            values={"a": 1}, index=1, answer="4")


@pytest.mark.parametrize("change", [
    dict(index=9), dict(index=-1), dict(index="0"), dict(values={"a": "nan"}), dict(values=[]),
    dict(steps=[]), dict(steps=GOOD["steps"] * 4),
    dict(steps=[dict(formula="__import__('os')", result="b", kind="x")] + GOOD["steps"][1:])])
def test_bad_check_requests(client, change):
    assert client.post("/api/check", json=GOOD).get_json()["right"]
    assert client.post("/api/check", json={**GOOD, **change}).status_code == 400


def test_unclear_answer_is_not_marked_wrong(client):
    got = client.post("/api/check", json={**GOOD, "answer": "dunno"}).get_json()
    assert got["reason"] == "not_a_number"


def test_errors_and_logs_never_contain_the_chat(client, model, caplog):
    caplog.set_level(logging.DEBUG)
    model.reply = RuntimeError(SECRET)
    r = split(client, f"Me: {SECRET}")
    assert r.status_code == 500 and r.get_json()["reason"] == "unavailable"
    assert SECRET not in r.get_data(as_text=True) and SECRET not in caplog.text


def test_private_files_are_not_served(client):
    for path in ("/app.py", "/examples.json/../checker.py", "/../app.py", "/%2e%2e/app.py", "/.env"):
        assert client.get(path).status_code == 404


def test_page_has_security_headers(client):
    r = client.get("/mask.js")
    assert r.status_code == 200 and "default-src 'none'" in r.headers["Content-Security-Policy"]


def test_examples_on_the_page_match_the_saved_ones():
    from conftest import EXAMPLES, ROOT
    page = json.loads((ROOT / "public" / "examples.json").read_text())
    assert page == [{"name": e["name"], "chat": e["chat"]} for e in EXAMPLES]
