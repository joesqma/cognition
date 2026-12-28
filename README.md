# Cognition

AI Chatbot logs analysis for math understanding

Know it, or just followed it? Did a chatbot help you solve a math problem? Paste the chat, say which steps you could do alone, then prove it on the same problem with new numbers.

- **Claude Haiku 5.5** reads the chat: it finds the problem, the steps, and who did each one.
- **Python** does every calculation. If the steps don't reproduce the chat's answer, there is no quiz.
- **Nothing is saved.** No accounts, no database, and chats never go in the logs.

## Run it

```sh
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt pytest
echo 'ANTHROPIC_API_KEY=' > .env  # then paste your key after the =; the examples work without it
.venv/bin/python app.py          # http://localhost:5050
```

## How it fits together

| File | What it does |
|---|---|
| `public/` | The page. `mask.js` hides emails, phone numbers, links and handles before anything is sent |
| `app.py` | Two routes: `/api/split` reads a chat, `/api/check` grades one step |
| `splitter.py` | The prompt, the only call to Claude, and a phrase check for people who may need help |
| `models.py` | The exact shape Claude must answer in |
| `checker.py` | Safe formula reader, checks on Claude's reading, twin problems and grading |
| `examples.json` | Six example chats, written for the demo, each with Claude's real reading of it. `eval/save_examples.py` makes this file, and nothing in the readings is edited by hand |

`/api/check` works the answer out again from what the page sends, so the server has nothing to remember.

## Test it

```sh
.venv/bin/python -m pytest        # math and server, no key needed
node --test tests/mask.test.js    # masking
.venv/bin/python eval/samples.py  # the rest call Claude and need a key
.venv/bin/python eval/safety.py
.venv/bin/python eval/labels.py   # who did each step, against 15 labeled chats
.venv/bin/python eval/sat.py tune
```

The scripts that call Claude also print what each chat cost. The prices are in `eval/cost.py`.

## Put it online

Import the repo in Vercel and add `ANTHROPIC_API_KEY` under Environment Variables. Before sharing the link, set a spending limit in the Anthropic Console and add a Vercel Firewall rate limit on `/api/split`, because anyone with the link can use your key's budget.

## Limits

It handles problems with one number as the answer that take 2 to 8 steps. It relies on Claude to choose the right method, so it can still be wrong. Practice only, not for real doses, measurements or building work.
