"""How often Cognition credits the right person for a step.

eval/labels.json has 15 chats. For each step it holds the value, worked out by
hand, and who did it, decided by two labelers who never saw Cognition's code or
output (a third settled the steps where they disagreed).

Run: .venv/bin/python eval/labels.py
"""
import json
import math
import sys
from pathlib import Path

WHO = ("student", "si", "unclear")
FILE = Path(__file__).parent / "labels.json"


def missing(chats):
    """Steps nobody has labeled yet."""
    return [f"{c['name']}, step {n}" for c in chats for n, s in enumerate(c["steps"], 1) if s.get("who") not in WHO]


def same(mine, theirs, kind=""):
    """The same number. Signs are ignored, because "take away 15" and "-15" are
    one step, and a step Cognition marks as a percent may be 85 for 0.85."""
    near = lambda a, b: math.isclose(abs(a), abs(b), rel_tol=1e-4, abs_tol=1e-9)
    return near(mine, theirs) or (kind == "percent" and near(mine * 100, theirs))


def match(mine, theirs):
    """Pair up as many steps as possible by value, keeping both lists in order.
    mine: values. theirs: (value, kind). Returns pairs of positions."""
    best = [[[] for _ in range(len(theirs) + 1)] for _ in range(len(mine) + 1)]
    for i in reversed(range(len(mine))):
        for j in reversed(range(len(theirs))):
            skip = max(best[i + 1][j], best[i][j + 1], key=len)
            pair = [(i, j)] + best[i + 1][j + 1] if same(mine[i], *theirs[j]) else []
            best[i][j] = pair if len(pair) >= len(skip) and pair else skip
    return best[0][0]


def share(rows, guess=None):
    """"8 of 10 (80%)" for Cognition, or for always guessing one answer."""
    right = sum((guess or r["cognition"]) == r["label"] for r in rows)
    return f"{right} of {len(rows)} ({right / len(rows):.0%})" if rows else "no steps"


def summary(chats, readings):
    """The whole report as text. Each reading is (steps, reason), and steps is
    None for a refused chat."""
    rows, unmatched, extra, refused = [], [], [], []
    for chat, (steps, reason) in zip(chats, readings):
        if steps is None:
            refused.append(f"{chat['name']} ({reason}), {len(chat['steps'])} steps not scored")
            continue
        pairs = match([s["value"] for s in chat["steps"]], [(s["value"], s["kind"]) for s in steps])
        for i, j in pairs:
            mine, theirs = chat["steps"][i], steps[j]
            rows.append(dict(chat=chat["name"], level=chat["level"], step=i + 1, what=mine["what"], value=mine["value"],
                             label=mine["who"], cognition=theirs["done_by"]))
        used, taken = {i for i, _ in pairs}, {j for _, j in pairs}
        unmatched += [f"{chat['name']}, step {i + 1}: {s['what']} = {s['value']:g} (label: {s['who']})"
                      for i, s in enumerate(chat["steps"]) if i not in used]
        extra += [f"{chat['name']}: {s['title']} = {s['value']:g}" for j, s in enumerate(steps) if j not in taken]
    mixed = {c["name"] for c in chats if any(s["who"] != "si" for s in c["steps"])}
    some = [r for r in rows if r["chat"] in mixed]
    wrong = [r for r in rows if r["label"] != r["cognition"]]
    total = sum(len(c["steps"]) for c in chats)

    out = [f"{len(chats)} chats, {total} labeled steps, {len(rows)} matched", "",
           f"Accuracy:                     {share(rows)}",
           f'Always guessing "si":         {share(rows, "si")}', "",
           f"Without the {len(chats) - len(mixed)} chats where the chatbot did everything:",
           f"Accuracy:                     {share(some)}",
           f'Always guessing "si":         {share(some, "si")}', ""]
    out += [f"{level + ':':<30}{share([r for r in rows if r['level'] == level])}" for level in ("easy", "medium", "hard")]
    for title, items in [("Labeled steps with no match", unmatched), ("Cognition's steps with no match", extra),
                         ("Chats refused", refused),
                         ("Disagreements", [f"{r['chat']}, step {r['step']}: {r['what']} = {r['value']:g}   "
                                            f"label: {r['label']}, Cognition: {r['cognition']}" for r in wrong])]:
        out += ["", f"{title}: {len(items)}"] + [f"  {item}" for item in items]
    out += ["", "Each chat"]
    for c in chats:
        mine = [r for r in rows if r["chat"] == c["name"]]
        out.append(f"  {c['name'] + ' (' + c['level'] + ')':<38}{share(mine)}")
    return "\n".join(out)


def read_steps(chat):
    """Cognition's reading of a chat, with the value of every step."""
    from common import server, splitter
    import checker
    try:
        problem, ok, reason = server.read_live(chat["chat"])
    except splitter.Stopped as stop:
        return None, stop.reason
    if ok and not checker.make_twins(problem):
        ok, reason = False, "no_twin"
    if not ok:
        return None, reason
    values = checker.solve(problem["steps"], {q["name"]: q["value"] for q in problem["quantities"]})
    return [{**s, "value": v} for s, v in zip(problem["steps"], values)], ""


if __name__ == "__main__":
    chats = json.loads(FILE.read_text())
    if gaps := missing(chats):
        sys.exit(f"{len(gaps)} steps have no label yet, so there is nothing to score:\n  " + "\n  ".join(gaps))
    from common import each
    print(summary(chats, each(read_steps, chats, workers=8)))
