"""The scoring in eval/labels.py, and the math in eval/labels.json. No key needed."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "eval"))
import labels  # noqa: E402
from checker import evaluate  # noqa: E402

CHATS = json.loads((ROOT / "eval" / "labels.json").read_text())


@pytest.mark.parametrize("chat", CHATS, ids=lambda c: c["name"])
def test_every_step_is_worked_out_right(chat):
    assert 2 <= len(chat["steps"]) <= 8
    for step in chat["steps"]:
        assert evaluate(step["math"], {}) == pytest.approx(step["value"]), step["what"]


def test_the_mix_of_chats():
    assert [sum(c["level"] == x for c in CHATS) for x in ("easy", "medium", "hard")] == [4, 6, 5]
    assert [sum(c["length"] == x for c in CHATS) for x in ("short", "medium", "long")] == [3, 7, 5]
    assert all((c["messages"] >= 10) == (c["length"] == "long") for c in CHATS)


def test_steps_match_by_value_and_in_order():
    m = lambda *v: [(x, "measure") for x in v]
    assert labels.match([4, 9, 5], m(4, 7, 9, 5)) == [(0, 0), (1, 2), (2, 3)]
    assert labels.match([4, 9], m(9, 4)) in ([(0, 1)], [(1, 0)])        # out of order: only one can match
    assert labels.match([5, 5], m(5, 5)) == [(0, 0), (1, 1)]
    assert labels.match([-15], m(15)) == [(0, 0)]
    assert labels.match([.85], [(85, "percent")]) == [(0, 0)] and labels.match([.85], m(85)) == []
    assert labels.match([3], m()) == []


def test_the_report_counts_correctly():
    step = lambda value, who, name="who": {"what": "x", "title": "y", "kind": "measure", "value": value, name: who}
    chats = [dict(name="A", level="easy", steps=[step(1, "si"), step(2, "si")]),
             dict(name="B", level="hard", steps=[step(3, "student"), step(4, "si"), step(5, "unclear")]),
             dict(name="C", level="hard", steps=[step(6, "student")])]
    readings = [([step(1, "si", "done_by"), step(2, "si", "done_by")], ""),
                ([step(3, "student", "done_by"), step(4, "student", "done_by"), step(8, "si", "done_by")], ""),
                (None, "answer")]
    text = labels.summary(chats, readings)
    for line in ["3 chats, 6 labeled steps, 4 matched", "3 of 4 (75%)", "Without the 1 chats", "1 of 2 (50%)",
                 "easy:                         2 of 2 (100%)", "Labeled steps with no match: 1", "Cognition's steps with no match: 1",
                 "Chats refused: 1", "Disagreements: 1", "label: si, Cognition: student"]:
        assert line in text, line


def test_it_refuses_to_run_with_a_label_missing(tmp_path):
    chats = [dict(name="A", level="easy", chat="x", steps=[{"what": "x", "value": 1}, {"what": "y", "value": 2, "who": "si"}])]
    assert labels.missing(chats) == ["A, step 1"]
    code = (ROOT / "eval" / "labels.py").read_text()
    for name in ("labels.py", "common.py"):
        (tmp_path / name).write_text(code if name == "labels.py" else "raise SystemExit('Claude was called')")
    (tmp_path / "labels.json").write_text(json.dumps(chats))
    ran = subprocess.run([sys.executable, str(tmp_path / "labels.py")], capture_output=True, text=True)
    assert ran.returncode == 1 and "A, step 1" in ran.stderr and "Claude was called" not in ran.stderr
