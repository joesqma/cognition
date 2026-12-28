"""Cognition's web server: one page and two small routes. It saves nothing."""
import json
import math
import re
import time
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify, request, send_from_directory
from werkzeug.exceptions import HTTPException

import checker
import splitter

HERE = Path(__file__).parent
PUBLIC = HERE / "public"
load_dotenv(HERE / ".env")   # local only; Vercel sets its own variables

app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = 40 * 1024

# Real readings of the example chats, saved by eval/save_examples.py, so trying
# one is instant and free.
EXAMPLES = {e["chat"].strip(): e["problem"]
            for e in json.loads((HERE / "examples.json").read_text())}

READ_SECONDS = 230   # for all tries together; Vercel stops a request at 300

# If the reading is malformed, the model gets one more go with a hint.
RETRY_HINTS = {
    "steps": "Use between 2 and 8 steps.",
    "formula": "Every formula may use only quantity names, earlier results, "
               "numbers and the allowed functions. Each result needs a new name.",
    "template": "Every quantity must appear in the template in braces, and "
                "every name in braces must be a quantity.",
}


def stopped(reason, status=200, **more):
    return jsonify(ok=False, reason=reason, **more), status


def both_answers(problem):
    """The chat's answer beside ours, for when they disagree."""
    values = {q["name"]: q["value"] for q in problem["quantities"]}
    last, ours = problem["steps"][-1], checker.solve(problem["steps"], values)[-1]
    return {"theirs": checker.show(problem["chat_answer"], last["kind"]),
            "ours": checker.show(ours, last["kind"]),
            "kind": last["kind"], "unit": last["unit"]}


@app.get("/")
def page():
    return send_from_directory(PUBLIC, "index.html")


@app.get("/<path:name>")
def files(name):
    return send_from_directory(PUBLIC, name)


@app.post("/api/split")
def split():
    body = request.get_json(silent=True)
    chat = body.get("chat") if isinstance(body, dict) else None
    if not isinstance(chat, str) or not chat.strip():
        return stopped("empty", 400)
    if splitter.needs_support(chat):
        return stopped("needs_support")

    example = EXAMPLES.get(chat.strip())
    try:
        problem, ok, reason = read_saved(example, chat) if example else read_live(chat)
    except splitter.Stopped as stop:
        return stopped(stop.reason)
    if not ok:
        return stopped(reason, **(both_answers(problem) if reason == "answer" else {}))

    twins = checker.make_twins(problem)
    if not twins:
        return stopped("no_twin")
    quantities = problem["quantities"]
    original = {q["name"]: q["value"] for q in quantities}
    return jsonify(
        ok=True,
        saved_example=bool(example),
        original=checker.fill(problem["template"], quantities, original),
        steps=[{**s, "title": checker.retitle(s["title"], quantities, original)} for s in problem["steps"]],
        twins=[{"values": values,
                "titles": [checker.retitle(s["title"], quantities, values) for s in problem["steps"]],
                "text": checker.fill(problem["template"], quantities, values)}
               for values, _ in twins],
    )


def read_live(chat):
    """Claude reads the chat, with one more go if the reading is malformed."""
    start = time.monotonic()
    problem = splitter.split_chat(chat)
    ok, reason = _judge(problem, chat)
    if not ok and reason in RETRY_HINTS:
        left = max(READ_SECONDS - (time.monotonic() - start), 10)
        problem = splitter.split_chat(chat, RETRY_HINTS[reason], min(left, 180))
        ok, reason = _judge(problem, chat)
    return problem, ok, reason


def read_saved(example, chat):
    """A saved reading goes through the same checks as a new one."""
    problem = json.loads(json.dumps(example))
    return problem, *_judge(problem, chat)


def _judge(problem, chat):
    if problem["status"] != "ok":
        return False, problem["status"]
    return checker.verify(problem, chat)


@app.post("/api/check")
def check():
    """Grade one step. The page sends the steps back, so nothing is stored."""
    body = request.get_json(silent=True)
    try:
        steps = [{"formula": s["formula"], "result": s["result"]} for s in body["steps"]]
        values = {k: float(v) for k, v in body["values"].items()}
        index, kind = body["index"], str(body["steps"][body["index"]]["kind"])
        if (not 2 <= len(steps) <= 8 or len(values) > 12 or type(index) is not int
                or not 0 <= index < len(steps)
                or not all(math.isfinite(v) for v in values.values())):
            return stopped("bad_request", 400)
        typed = str(body["answer"])[:40]
        right = checker.solve(steps, values)[index]
    except (KeyError, IndexError, TypeError, ValueError, AttributeError):
        return stopped("bad_request", 400)

    answer = checker.parse_answer(typed)
    if answer is None:
        return stopped("not_a_number")
    return jsonify(ok=True, right=checker.close(answer, right, kind),
                   value=checker.show(right, kind),
                   exact=checker.whole(right) or bool(re.search(r"/", checker.show(right, kind)))
                   or (kind == "money" and checker.clean_cents(right)))


@app.errorhandler(Exception)
def failed(error):
    """Plain messages only. A traceback could contain the student's chat."""
    if isinstance(error, HTTPException):
        return stopped("too_big" if error.code == 413 else "bad_request", error.code)
    app.logger.error("Request failed: %s", type(error).__name__)
    return stopped("unavailable", 500)


@app.after_request
def headers(response):
    if request.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    for name, value in SECURITY.items():
        response.headers[name] = value
    return response


SECURITY = {h["key"]: h["value"] for h in
            json.loads((HERE / "vercel.json").read_text())["headers"][0]["headers"]}

if __name__ == "__main__":
    # 5050, because macOS keeps 5000 for AirPlay.
    app.run(port=5050)
