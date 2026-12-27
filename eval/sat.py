"""Test on SAT math questions with known answers.

Put them in eval/sat.json, which git ignores because the questions are copyrighted:
    [{"question": "If 4x = 20, what is x + 1? A) 4 B) 6 C) 8 D) 9", "answer": "6"}]
For multiple choice, give the number the right letter stands for.

Run: .venv/bin/python eval/sat.py tune     (every third question, for improving the prompt)
     .venv/bin/python eval/sat.py report   (the rest, for results you quote)
"""
import json
import sys
from collections import Counter

import anthropic

import common
import checker
import splitter


def chatbot(question):
    """Let Claude answer first, mistakes and all. Its reply becomes the chat."""
    reply = anthropic.Anthropic(timeout=40).messages.create(
        model=splitter.MODEL, max_tokens=4000, output_config={"effort": "low"},
        messages=[{"role": "user", "content": question}])
    return "".join(block.text for block in reply.content if block.type == "text")


def matches(known, final):
    return abs(known - final) <= max(1e-6, abs(final) * 0.002)


def test(item):
    known = checker.parse_answer(item["answer"])
    if known is None:
        return "skipped: answer isn't a number"
    try:
        chat = f"Me: {item['question']}\nSI: {chatbot(item['question'])}"
        problem = splitter.split_chat(chat)
    except splitter.Stopped as stop:
        return f"error: {stop.reason}"
    except anthropic.APIError as error:
        return f"error: {type(error).__name__}"
    ok, reason = common.server._judge(problem, chat)
    if not ok:
        return f"refused: {reason}"
    final = checker.solve(problem["steps"], {q["name"]: q["value"] for q in problem["quantities"]})[-1]
    if not matches(known, final):
        return "ACCEPTED WRONG"
    return "correct" if checker.make_twins(problem) else "refused: no_twin"


if __name__ == "__main__":
    part, file = (sys.argv[1:] or [""])[0], common.ROOT / "eval" / "sat.json"
    if part not in ("tune", "report") or not file.exists():
        sys.exit(__doc__)
    items = [q for i, q in enumerate(json.loads(file.read_text())) if (i % 3 == 0) == (part == "tune")]
    outcomes = common.each(test, items, workers=8)
    for number, (item, outcome) in enumerate(zip(items, outcomes), 1):
        if outcome != "correct":
            print(f"{number:3} {outcome}: {item['question'][:90]}")
    print(f"\n{len(items)} questions")
    for outcome, n in Counter(outcomes).most_common():
        print(f"{n:4}  {outcome}")
