"""Read the example chats with Claude and save exactly what comes back.

Each chat goes through the same code as one pasted on the site. The first
reading that passes the checks is saved, with nothing edited by hand.
Run: .venv/bin/python eval/save_examples.py
"""
import datetime
import json
import sys

from common import ROOT, each, server, splitter


def reading(entry):
    try:
        problem, ok, reason = server.read_live(entry["chat"])
    except splitter.Stopped as stop:
        ok, reason = False, stop.reason
    if not ok:
        print("REFUSED", entry["name"], reason)
        return None
    print("saved", entry["name"], f"({len(problem['steps'])} steps)")
    return {**entry, "read_by": splitter.MODEL, "read_on": str(datetime.date.today()), "problem": problem}


if __name__ == "__main__":
    chats = json.loads((ROOT / "public" / "examples.json").read_text())
    saved = each(reading, chats)
    if not all(saved):
        sys.exit("Nothing was written, because at least one chat was refused.")
    (ROOT / "examples.json").write_text(json.dumps(saved, indent=1, ensure_ascii=False) + "\n")
