"""Working out who wrote what from the shape of a chat, in any language.

In each test Claude's reading credits the student with both steps. The student
wrote the first and the chatbot wrote the second, so only the first may stand.
"""
import copy

import pytest

from checker import verify

MINE, BOTS = "3 x 8 = 24", "24 + 6 = 30"
TALK = [f"what is 3 x 8 plus 6? i got {MINE} so far",
        f"Nice start. Now add the 6 to what you have. {BOTS}, so the answer is 30.",
        "ok thx",
        "You're welcome! Do you want to try another one that works the same way?"]
PROBLEM = dict(
    status="ok", template="What is {a} times {b}, plus {c}?", chat_answer=30,
    quantities=[dict(name=n, value=v, kind="measure") for n, v in (("a", 3), ("b", 8), ("c", 6))],
    steps=[dict(title="Multiply", formula="a*b", result="p", kind="measure", unit="", done_by="student", evidence=MINE),
           dict(title="Add", formula="p+c", result="t", kind="measure", unit="", done_by="student", evidence=BOTS)])


def credit(chat, *quotes):
    problem = copy.deepcopy(PROBLEM)
    for step, quote in zip(problem["steps"], quotes):
        step["evidence"] = quote
    assert verify(problem, chat) == (True, "")
    return [s["done_by"] for s in problem["steps"]]


def chat_of(student, bot, talk=TALK, gap="\n"):
    return gap.join((bot if i % 2 else student).replace("~", str(i)) + " " + text for i, text in enumerate(talk))


@pytest.mark.parametrize("student,bot", [
    ("Me:", "ChatGPT:"), ("Student:", "AI:"), ("You said:\n", "ChatGPT said:\n"),
    # names and other languages, with a chatbot we know or one we don't
    ("Yo:", "ChatGPT:"), ("Joseph:", "Claude:"), ("Student 1:", "Tutor:"), ("Priya:", "Study Buddy:"),
    ("mathkid_09:", "bot:"), ("J:", "Gemini:"), ("Mary-Ann O'Neil:", "Copilot:"), ("Person 1:", "Person 2:"),
    ("我:", "ChatGPT:"), ("我：", "小老师："), ("你说：\n", "ChatGPT 说：\n"), ("Ученик:", "Помощник:"),
    ("أنا:", "المساعد:"), ("나:", "도우미:"), ("मैं:", "सहायक:"), ("Moi :", "Aide :"),
    ("Vous avez dit :\n", "ChatGPT a dit :\n"), ("Has dicho:\n", "ChatGPT ha dicho:\n"),
    # with times
    ("Me (2:1~ PM):", "ChatGPT (2:1~ PM):"), ("[09:4~] Léa:", "[09:4~] Prof Bot:"),
    ("12/28/26, 14:0~ - Omar:", "12/28/26, 14:0~ - Helper:"), ("[28/12/2026, 14:05:1~] Ana:", "[28/12/2026, 14:05:1~] Lumo:"),
    ("Kenji 2:1~ PM\n", "Homework Helper 2:1~ PM\n"), ("Sam — Today at 2:1~ PM\n", "Sparky — Today at 2:1~ PM\n"),
    ("下午2:1~ 我：", "下午2:1~ 助教："), ("Joseph 14:1~:", "Claude 14:1~:"),
    # styled, or a name alone on its line
    ("**Ana:**", "**Gemini:**"), ("**Ana**:", "**Lumo**:"), ("### Ravi:\n", "### Lumo:\n"), ("> Ravi:", "> Lumo:"),
    ("You\n", "ChatGPT\n"),
    # here "You" is the chatbot
    ("Me:", "You:"),
])
@pytest.mark.parametrize("gap", ["\n", "\n\n"], ids=["lines", "blank lines"])
def test_only_what_the_student_wrote_counts(student, bot, gap):
    assert credit(chat_of(student, bot, gap=gap), MINE, BOTS) == ["student", "unclear"]


@pytest.mark.parametrize("name", ["Me:", "Nadia:", "Yo (18:20):"])
def test_one_question_and_one_answer(name):
    assert credit(chat_of(name, "ChatGPT:", TALK[:2]), MINE, BOTS) == ["student", "unclear"]


@pytest.mark.parametrize("name", ["Me:", "Nadia:", "老王："])
def test_the_chatbot_may_speak_first(name):
    chat = "ChatGPT: Hi! What are you working on today?\n" + chat_of(name, "ChatGPT:")
    assert credit(chat, MINE, BOTS) == ["student", "unclear"]


@pytest.mark.parametrize("name", ["Me:", "Nadia:"])
def test_a_greeting_and_then_numbered_steps(name):
    chat = (f"ChatGPT: Hi! What are you working on?\n{name} 3 x 8 plus 6\nStep 1: {MINE}\nChatGPT: Good. Here is the rest.\n"
            f"Step 1: 3 x 8 is right\nStep 2: {BOTS}\n{name} ok\n{name} wait\nChatGPT: Take your time.\nStep 1: 3 x 8")
    assert credit(chat, MINE, BOTS) == ["student", "unclear"]


def test_a_quote_may_include_the_name():
    assert credit(chat_of("Yo:", "ChatGPT:"), "Yo: " + TALK[0], "ChatGPT: " + TALK[1]) == ["student", "unclear"]


# Lines inside one person's message that look like a name and a colon
@pytest.mark.parametrize("student,bot", [("Me:", "ChatGPT:"), ("Nadia:", "ChatGPT:"), ("Nadia:", "Lumo:"), ("我：", "小老师：")])
@pytest.mark.parametrize("one,two", [("Step 1:", "Step 2:"), ("Area:", "Total:"), ("Paso 1:", "Paso 2:"), ("第一步：", "答案："),
                                     ("Multiply first:", "So the answer is:"), ("Popcorn:", "Drinks:")])
def test_math_lines_are_not_speakers(student, bot, one, two):
    talk = [f"what is 3 x 8 plus 6?\n{one} {MINE}\n{two} not sure",
            f"Good so far, you are nearly there.\n{one} 3 x 8 is right\n{two} {BOTS}",
            "ok wait can u show me again", f"Sure, here it is one more time.\n{one} 3 x 8\n{two} {BOTS}"]
    assert credit(chat_of(student, bot, talk), MINE, BOTS) == ["student", "unclear"]


# When we can't tell who is who, Claude's reading is left alone
@pytest.mark.parametrize("chat", [
    "\n\n".join(TALK),
    f"what is 3 x 8 plus 6\n\nStep 1: {MINE}\nStep 2: {BOTS}\n\nok thx",
    f"Popcorn: {MINE}\nDrinks: 6\nTotal: {BOTS}\n\nis that right?",
    f"rectangle one and two\nArea: {MINE}\nPerimeter: 22\nArea: {BOTS}\nPerimeter: 26\nthx",
    f"{TALK[0]}\n\nChatGPT said:\n{TALK[1]}\n\nok thx\n\nChatGPT said:\n{TALK[3]}",       # only the chatbot is named
    f"Me: {TALK[0]}\n\n{TALK[1]}\n\nMe: ok thx\n\n{TALK[3]}",                             # only the student is named
    f"Lumo: Hello there, what are we working on together today?\nRui: {TALK[0]}\nLumo: {TALK[1]}\nRui: ok",
], ids=["no names", "steps", "items", "two shapes", "only the chatbot", "only the student", "unknown greeter"])
def test_no_credit_is_erased_when_we_cannot_tell(chat):
    assert credit(chat, MINE, BOTS) == ["student", "student"]


def test_two_friends_and_a_chatbot():
    chat = (f"Sam: {TALK[0]}\nKim: i got 24 too\nChatGPT: {TALK[1]}\n"
            "Sam: thx\nKim: same\nChatGPT: bye\nSam: bye\nKim: bye")
    assert credit(chat, MINE, BOTS) == ["student", "unclear"]


def test_a_students_own_heading_is_not_the_chatbot():
    """The chatbot has no name here, and "Check:" is part of the student's work."""
    chat = f"Me: 3 x 8 plus 6?\nCheck: {MINE}\n\n{TALK[1]}\n\nMe: ok thx\nCheck: {BOTS}\n\n{TALK[3]}\n\nMe: bye"
    assert credit(chat, MINE, BOTS)[0] == "student"


@pytest.mark.parametrize("student", ["Me:", "Nadia:", "Yo (18:20):"])
def test_repeating_the_chatbot_is_not_doing_it(student):
    talk = [TALK[0], TALK[1], f"oh ok {BOTS}", "Exactly right, that is the whole problem finished."]
    assert credit(chat_of(student, "ChatGPT:", talk), MINE, BOTS) == ["student", "unclear"]
    talk[2] = "30"
    assert credit(chat_of(student, "ChatGPT:", talk), MINE, "30") == ["student", "unclear"]


def test_a_number_the_chatbot_only_mentioned_can_still_be_the_students():
    talk = ["3 x 8 plus 6?", "Let's go. Is 3 x 8 more or less than 24 or 30, do you think?", "24", "Good, and then add the 6.",
            "30", "Exactly right, the final answer to this one is 30."]
    assert credit(chat_of("Nadia:", "ChatGPT:", talk), "24", "30") == ["student", "student"]
