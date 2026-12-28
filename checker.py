"""All the math. The model never calculates anything the student sees.

Formulas come from pasted text, so they are read with `ast` and a short
allow-list. Nothing here ever calls eval().
"""
import ast
import math
import operator
import random
import re
from decimal import Decimal
from fractions import Fraction


class MathError(ValueError):
    """A formula that is unsafe, impossible or not understood."""


# ---------------------------------------------------------------- formulas

MAX_FORMULA = 200
MAX_NODES = 80
MAX_SIZE = 1e12

OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}
FUNCTIONS = {
    "sqrt": math.sqrt,
    "abs": abs,
    "log": math.log10,
    "ln": math.log,
    "sin": lambda d: math.sin(math.radians(d)),
    "cos": lambda d: math.cos(math.radians(d)),
    "tan": lambda d: math.tan(math.radians(d)),
    "asin": lambda x: math.degrees(math.asin(x)),
    "acos": lambda x: math.degrees(math.acos(x)),
    "atan": lambda x: math.degrees(math.atan(x)),
}
CONSTANTS = {"pi": math.pi}


def evaluate(formula: str, values: dict) -> float:
    """Work out one formula, or raise MathError."""
    if not isinstance(formula, str) or not 0 < len(formula) <= MAX_FORMULA:
        raise MathError("formula length")
    try:
        tree = ast.parse(formula.strip().replace("^", "**"), mode="eval")
        if sum(1 for _ in ast.walk(tree)) > MAX_NODES:
            raise MathError("formula too long")
        return _tidy(_walk(tree.body, values))
    except MathError:
        raise
    except (SyntaxError, ValueError, TypeError, ArithmeticError,
            RecursionError, MemoryError) as error:
        raise MathError(type(error).__name__) from None


def _walk(node, values):
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return _sized(node.value)
    if isinstance(node, ast.Name):
        if node.id in values:
            return _sized(values[node.id])
        if node.id in CONSTANTS:
            return CONSTANTS[node.id]
        raise MathError("unknown name")
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        value = _walk(node.operand, values)
        return -value if isinstance(node.op, ast.USub) else value
    if isinstance(node, ast.BinOp):
        left, right = _walk(node.left, values), _walk(node.right, values)
        if isinstance(node.op, ast.Pow):
            if abs(right) > 100:
                raise MathError("exponent too large")
            return _sized(float(left) ** right)
        if type(node.op) in OPERATORS:
            return _sized(OPERATORS[type(node.op)](left, right))
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            and node.func.id in FUNCTIONS and len(node.args) == 1
            and not node.keywords):
        return _sized(FUNCTIONS[node.func.id](_walk(node.args[0], values)))
    raise MathError("not allowed")


def _sized(value):
    if isinstance(value, complex) or not math.isfinite(value) or abs(value) > MAX_SIZE:
        raise MathError("not a usable number")
    return value


def _tidy(value):
    """Remove floating-point dust, so 0.1 + 0.2 gives 0.3."""
    value = float(f"{float(value):.12g}")
    return 0.0 if abs(value) < 1e-11 else value


def solve(steps: list, values: dict) -> list:
    """Each step's answer, in order. Later steps can use earlier results."""
    known, answers = dict(values), []
    for step in steps:
        name = step["result"]
        if (not isinstance(name, str) or not name.isidentifier() or name in known
                or name in FUNCTIONS or name in CONSTANTS):
            raise MathError("bad result name")
        known[name] = evaluate(step["formula"], known)
        answers.append(known[name])
    return answers


# ----------------------------------------------------------------- numbers

def whole(value) -> bool:
    return abs(value - round(value)) < 1e-9


def clean_cents(value) -> bool:
    return abs(value * 100 - round(value * 100)) < 1e-7


def close(answer: float, right: float, kind: str = "") -> bool:
    """Is the student's answer right?"""
    gap = abs(answer - right)
    if whole(right):
        return gap < 1e-9
    if kind == "money":
        # Exact to the cent. If the true value falls between two cents, the
        # cents on either side are both fair.
        return gap < (0.005 if clean_cents(right) else 0.01)
    return gap <= abs(right) * 0.005 + 1e-12


_NUMBER = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?|\.\d+"


def _plain(text: str) -> str:
    """Use one kind of minus sign, quote mark and space."""
    for old, new in (("\u2212", "-"), ("\u2013", "-"), ("\u2044", "/"),
                     ("\u2019", "'"), ("\u2018", "'"), ("\u201c", '"'),
                     ("\u201d", '"')):
        text = text.replace(old, new)
    for sign, value in (("½", "1/2"), ("¼", "1/4"), ("¾", "3/4"),
                        ("⅓", "1/3"), ("⅔", "2/3")):
        text = text.replace(sign, " " + value)
    # LaTeX fractions, which chatbots paste a lot
    return re.sub(r"\\[dt]?frac\{(-?[\d.]+)\}\{([\d.]+)\}", r" \1/\2 ", text)


def numbers_in(text: str) -> list:
    """Every number in the text, sign ignored. Fractions count too."""
    text = _plain(text)
    found = [float(n.replace(",", "")) for n in re.findall(_NUMBER, text)]
    for w, a, b in re.findall(rf"(?:(\d+)\s+)?({_NUMBER})\s*/\s*({_NUMBER})", text):
        bottom = float(b.replace(",", ""))
        if bottom:
            part = float(a.replace(",", "")) / bottom
            found += [part, part + float(w)] if w else [part]
    return found


def parse_answer(text: str):
    """Read what a student types: 3/4, -2, $1,200.50, 25%, 5pi. None if unclear."""
    text = _plain(str(text)).strip().lower().replace("π", "pi")
    text = re.sub(r"^[a-z]\w*\s*=\s*", "", text)         # "x = 8"
    sign = -1 if re.match(r"^\$?\s*-", text) else 1
    text = re.sub(r"^[-+$\s]+", "", text)
    times_pi = bool(re.search(r"\d\s*\*?\s*pi$", text))
    text = re.sub(r"(\s*\*?\s*pi|\s*%)$", "", text)
    if mixed := re.fullmatch(r"(\d+)\s+(\d+)/(\d+)", text):
        a, b, c = map(int, mixed.groups())
        value = a + b / c if c else None
    elif part := re.fullmatch(rf"({_NUMBER})\s*/\s*({_NUMBER})", text):
        a, b = (float(n.replace(",", "")) for n in part.groups())
        value = a / b if b else None
    elif re.fullmatch(_NUMBER, text):
        value = float(text.replace(",", ""))
    else:
        value = None
    if value is None or value > MAX_SIZE:
        return None
    return sign * value * (math.pi if times_pi else 1)


def show(value: float, kind: str = "measure") -> str:
    """A number the way a student would write it."""
    if kind == "money":
        return f"{value:,.0f}" if whole(value) else f"{value:,.2f}"
    if whole(value):
        return f"{value:.0f}" if abs(value) < 10000 else f"{value:,.0f}"
    if fraction := _simple_fraction(value, 2e-6):
        return f"{fraction.numerator}/{fraction.denominator}"
    return f"{value:.4f}".rstrip("0") if abs(value) >= 1 else f"{Decimal(f'{value:.4g}'):f}"


def _simple_fraction(value, gap=5e-4):
    """1/3 or 5/6, but not 0.25, which reads fine as a decimal. `gap` allows for
    a fraction that was rounded, such as 0.333333."""
    if clean_cents(value) or abs(value * 1000 - round(value * 1000)) < 1e-7:
        return None
    fraction = Fraction(value).limit_denominator(12)
    return fraction if abs(float(fraction) - value) < gap and abs(value) < 10 else None


# ------------------------------------------------------- checking the model

# Names we know. Anyone else is worked out from the shape of the chat.
_STUDENT = {"me", "you", "user", "student", "human"}
_CHATBOT = {"ai", "bot", "chatbot", "assistant", "tutor", "chatgpt", "gpt", "claude", "gemini", "copilot", "bard",
            "grok", "deepseek", "llama", "mistral", "perplexity", "khanmigo", "siri"}
_CLOCK = re.compile(r"""[\[(]?\s*(?:\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4},?\s*)?(?:[^\W\d]{2})?(?<!\d)\d{1,2}:\d{2}(?::\d{2})?(?!\d)
                        \s*(?:[ap]\.?\s?m\b\.?)?\s*[\])]?""", re.I | re.X)
_NAME = r"""[^\W\d_][^\n:\uff1a=+*/^<>(){}\[\]"?!,;|$%\u00d7\u00f7\u2212\u221a\u2014]{0,31}"""
_LABEL = re.compile(rf"({_NAME}?)\s*[*_]{{0,2}}\s*[:\uff1a](?!//)[*_]{{0,2}}")
_HEADINGS = set("""answer total area perimeter volume check work given find note hint solution example problem question
respuesta total comprobar solucion ejemplo problema pregunta""".split())


def _squash(text: str) -> str:
    return re.sub(r"\s+", " ", _plain(text)).strip().lower()


def _labels(chat: str) -> list:
    """Every line that starts with something like a name: (position, name, has
    a time, comes after a blank line). Names can be "Yo:", "Me (2:14 PM):",
    "[14:05] Ana:" or "Sam 2:14 PM" on a line of its own."""
    found, at, blank = [], 0, False
    for line in chat.splitlines(keepends=True):
        text = line.strip().lstrip(">#*_-\u2022 \t")
        name, timed = None, False
        clock = _CLOCK.search(text[:70])
        if clock:
            before = re.split(r"[\u2014|,]|\s-\s", text[:clock.start()])[0].strip(" -*_")
            after = text[clock.end():].lstrip(" -\u2013\u2014*_")
            if not before:
                label = _LABEL.match(after)
                name = label[1] if label else after if re.fullmatch(_NAME, after) else None
            elif re.fullmatch(_NAME, before) and (not after or after[0] in ":\uff1a"):
                name = before
            timed = name is not None
        if name is None and (label := _LABEL.match(text)) and not re.match(r"\d:\d", text[label.end(1) - 1:]):
            name = label[1]
        if name is None and _side(text) and len(text.split()) == 1:
            name = text + "\n"                 # "You" or "ChatGPT" alone on a line
        if name and len(name.split()) <= 5:
            found.append((at, name.strip(" *_").lower() if name[-1] != "\n" else name.lower(), timed, blank))
        blank, at = not line.strip(), at + len(line)
    alone = {_side(name) for _, name, _, _ in found if name[-1] == "\n"}
    return [(p, n.strip(), t, b) for p, n, t, b in found if n[-1] != "\n" or len(alone) == 2]


def _side(name: str) -> str:
    """Who a name belongs to, if it is one we know."""
    words = [w for w in re.findall(r"[^\W\d_]+", name.lower()) if w not in ("said", "says")]
    if _CHATBOT & set(words) or words == ["si"]:
        return "si"
    return "student" if len(words) == 1 and words[0] in _STUDENT else ""


def _stem(name: str) -> str:
    return re.sub(r"\d+$", "", name).strip()


def _turn_taking(names: list, name: str, anchor: set) -> float:
    """0 to 1: how steadily `name` and `anchor` take turns, if `name` also
    speaks in most of the gaps between them."""
    order = [n == name for n in names if n == name or n in anchor]
    gaps = "".join("x" if x else "a" for x in order).split("a")[1:-1]
    if gaps and sum(map(bool, gaps)) / len(gaps) < .6:
        return 0
    return sum(x != y for x, y in zip(order, order[1:])) / max(len(order) - 1, 1)


def _partners(names: list, spaced: dict, anchor: set, least: int) -> list:
    """Unknown names that take turns with `anchor`. "Step 1" and "Step 2" are a
    count, and "Area" is a heading, so neither can be a speaker."""
    stems = [_stem(n) for n in set(names)]
    found = []
    for name in dict.fromkeys(names):
        counted = stems.count(_stem(name)) > 1 and _stem(name) not in map(_stem, anchor)
        # If the known speaker always follows a blank line, so should this one.
        placed = spaced[name] or not all(spaced[a] for a in anchor)
        if (name not in anchor and not _side(name) and not counted and _stem(name) not in _HEADINGS and placed
                and names.count(name) >= least and _turn_taking(names, name, anchor) >= .6):
            found.append(name)
    return found


def _speakers(chat: str, labels: list):
    """({student names}, {chatbot names}), or None when we can't tell."""
    names = [n for _, n, _, _ in labels]
    first = names[0]
    spaced = {n: all(b for p, m, _, b in labels if m == n and p > labels[0][0]) for n in names}
    students, bots = ({n for n in names if _side(n) == side} for side in ("student", "si"))

    def replier(anchor):
        """Of those who take turns with `anchor`, whoever answers it most directly."""
        after = lambda name: sum(x in anchor and y == name for x, y in zip(names, names[1:]))
        return max(_partners(names, spaced, anchor, 2), default=None,
                   key=lambda name: (_turn_taking(names, name, anchor), after(name)))

    if students and not bots and {"me", "you"} <= students:
        students, bots = {"me"}, {"you"}           # someone who calls the chatbot "you"
    elif bots and not students:
        # Whoever opens the chat, or else the first to take turns with the chatbot.
        opens = first not in bots and (sum(n in bots for n in names) == 1
                                       or names.count(first) > 1 and _turn_taking(names, first, bots) >= .6)
        students = {first} if opens else set(_partners(names, spaced, bots, 1)[:1])
    elif students:
        bots = bots or {replier(students)} - {None}
    elif names.count(first) > 1 and not chat[:labels[0][0]].strip() and (partner := replier({first})):
        # Two names we don't know. Students usually go first and write less.
        sizes = {first: [], partner: []}
        marks = [(p, n) for p, n, _, _ in labels if n in sizes]
        for (start, name), (end, _) in zip(marks, marks[1:] + [(len(chat), "")]):
            sizes[name].append(end - start)
        mine, theirs = sizes[first][1:], sizes[partner]
        if sum(mine) / len(mine) < sum(theirs) / len(theirs):
            students, bots = {first}, {partner}
    return (students, bots) if students and bots else None


def _turns(chat: str):
    """The chat as [(who, text)], or None if it has no speakers we can tell
    apart. `who` is "" for anything before the first name."""
    labels = _labels(chat)
    timed = [label for label in labels if label[2]]
    if len({n for _, n, _, _ in timed}) > 1 and not any(_side(n) and not t for _, n, t, _ in labels):
        labels = timed                             # only real messages have a time
    found = _speakers(chat, labels) if labels else None
    if not found:
        return None
    students, bots = found
    marks = [(p, "student" if n in students else "si") for p, n, _, _ in labels if n in students | bots]
    ends = [p for p, _ in marks[1:]] + [len(chat)]
    return [("", chat[:marks[0][0]])] + [(who, chat[p:end]) for (p, who), end in zip(marks, ends)]


def _chatbot_wrote(quote: str, turns: list) -> bool:
    """Whether the chatbot was the first to write this."""
    bare = re.fullmatch(r"[-$]?[\d.,]+%?", quote)
    whole_words = (r"(?<![\w.])" if quote[0].isalnum() else "") + re.escape(quote) + (r"(?!\w|\.\d)" if quote[-1].isalnum() else "")
    for who, text in turns:
        text = _squash(text)
        if who != "si" and re.search(whole_words, text):
            return False
        # A number on its own only counts as the chatbot's if it was a result.
        if who == "si" and re.search((r"[=\u2248]\s*[*$]*" if bare else "") + whole_words, text):
            return True
    return not any(who != "si" and quote in _squash(text) for who, text in turns)


def _has(number: float, numbers: list) -> bool:
    return any(abs(abs(number) - n) <= max(1e-9, abs(n) * 1e-4)
               and (abs(abs(number) - n) < 1e-9 or not whole(n)) for n in numbers)


def _answer_in_chat(answer: float, numbers: list, chat: str) -> bool:
    if _has(answer, numbers):
        return True
    text = chat.lower()
    extra = []
    if "π" in text or "pi" in text:
        extra += [n * math.pi for n in numbers]
    if "√" in text or "sqrt" in text:
        roots = [math.sqrt(n) for n in numbers]
        extra += roots + [n * r for n in numbers[:60] for r in roots[:60]]
    return any(abs(abs(answer) - n) <= max(0.006, abs(n) * 1e-3) for n in extra)


def _same_answer(chat_answer: float, right: float, kind: str) -> bool:
    """Compare at the precision the chat used."""
    gap = abs(chat_answer - right)
    if gap <= max(1e-9, abs(right) * 1e-9):
        return True
    if whole(right) or kind == "count":
        return False
    if kind == "money":
        return gap < (0.005 if clean_cents(right) else 0.01)
    digits = repr(float(chat_answer))
    if "e" in digits:
        return gap <= abs(right) * 0.001
    places = 0 if whole(chat_answer) else len(digits.split(".")[1])
    unit = 10.0 ** -places
    return gap <= unit / 2 + 1e-9 or (places >= 3 and gap < unit)


def _use_degrees(problem: dict):
    """Our cos already takes degrees, but Claude sometimes writes
    cos(angle*pi/180) or acos(x)*180/pi, which would convert twice."""
    for step in problem["steps"]:
        f = re.sub(r"\b(sin|cos|tan)\(([^()]*?)\s*\*\s*(?:pi\s*/\s*180|\(\s*pi\s*/\s*180\s*\))\s*\)",
                   r"\1(\2)", step["formula"])
        f = re.sub(r"\b(sin|cos|tan)\(\s*\(?\s*pi\s*/\s*180\s*\)?\s*\*\s*([^()]*)\)", r"\1(\2)", f)
        step["formula"] = re.sub(r"\b((?:asin|acos|atan)\([^()]*\))\s*\*\s*"
                                 r"(?:180\s*/\s*pi|\(\s*180\s*/\s*pi\s*\))", r"\1", f)


def _drop_stray_dollars(problem: dict, chat: str):
    """Claude sometimes writes "${count} bacteria". Keep the dollar sign only
    for money, or where the chat has one in front of that number."""
    priced = [float(n.replace(",", "")) for n in re.findall(rf"\$\s*({_NUMBER})", chat)]
    for q in problem["quantities"]:
        if q["kind"] != "money" and abs(q["value"]) not in priced:
            problem["template"] = problem["template"].replace("${%s}" % q["name"], "{%s}" % q["name"])


def verify(problem: dict, chat: str) -> tuple:
    """(True, "") or (False, reason). Quotes that aren't in the chat lose
    their label, but don't stop the quiz."""
    steps, quantities = problem["steps"], problem["quantities"]
    if not 2 <= len(steps) <= 8:
        return False, "steps"

    numbers = numbers_in(chat)
    if not quantities:
        return False, "no_twin"          # nothing in this problem can change
    if not all(_has(q["value"], numbers) for q in quantities):
        return False, "numbers"

    values = {q["name"]: q["value"] for q in quantities}
    if len(values) != len(quantities) or len(values) > 12 or not all(
            n.isidentifier() and n not in FUNCTIONS and n not in CONSTANTS for n in values):
        return False, "formula"
    _use_degrees(problem)
    if set(re.findall(r"\{(\w+)\}", problem["template"])) != set(values):
        return False, "template"

    try:
        answers = solve(steps, values)
    except MathError:
        return False, "formula"
    if any(s["kind"] == "count" and not whole(a) for s, a in zip(steps, answers)):
        return False, "formula"

    if not _answer_in_chat(problem["chat_answer"], numbers, chat):
        return False, "numbers"          # the model misread it, not the chat's mistake
    if not _same_answer(problem["chat_answer"], answers[-1], steps[-1]["kind"]):
        return False, "answer"

    _drop_stray_dollars(problem, chat)
    everything, turns = _squash(chat), _turns(chat)
    for step in steps:
        quote = _squash(step["evidence"])
        if not quote or quote not in everything:
            step["done_by"], step["evidence"] = "unclear", ""
        elif step["done_by"] == "student" and turns and _chatbot_wrote(quote, turns):
            step["done_by"] = "unclear"
    return True, ""


# ------------------------------------------------------------- twin problems

def _new_number(q: dict, rng) -> float:
    old, size = q["value"], abs(q["value"])
    sign = -1 if old < 0 else 1
    if size == 0:
        return old
    if fraction := _simple_fraction(size):
        return sign * float(Fraction(rng.randint(1, 2 * fraction.numerator + 1),
                                     rng.randint(2, 12)))
    if q["kind"] == "percent" and size < 100:
        low, high = 0.4 * size, min(2.2 * size, 99)
        if size < 10:
            return sign * float(rng.randint(max(1, math.ceil(low)), max(2, int(high))))
        return sign * 5.0 * rng.randint(max(1, math.ceil(low / 5)), max(1, int(high / 5)))
    new = rng.uniform(0.6, 1.8) * size
    if whole(size):
        return sign * float(5 * round(new / 5) if size >= 20 else max(1, round(new)))
    places = min(len(repr(size).split(".")[-1]), 4)
    return sign * round(new, places)


def _never_changes(problem: dict, old: list, rng) -> list:
    """Which steps have the same answer whatever the numbers are, such as
    180-90 or 0/(rate+1). Those are allowed to stay the same."""
    fixed, tried = [True] * len(old), 0
    for _ in range(200):
        values = {q["name"]: _new_number(q, rng) for q in problem["quantities"]}
        try:
            answers = solve(problem["steps"], values)
        except MathError:
            continue
        fixed = [f and new == was for f, new, was in zip(fixed, answers, old)]
        tried += 1
        if tried == 40:
            break
    return fixed if tried else [False] * len(old)


def _as_short(new: float, old: float) -> bool:
    """No more decimal places than the original had. Two are always fine, and
    an original that never ends sets no limit."""
    places = next((p for p in range(7) if abs(round(old, p) - old) < 1e-9), None)
    return places is None or abs(round(new, max(places, 2)) - new) < 1e-9


def _twin_ok(problem, values, answers, old_answers, fixed, tidy) -> bool:
    quantities, steps = problem["quantities"], problem["steps"]
    if any(q["value"] and values[q["name"]] == q["value"] for q in quantities):
        return False
    # A new 1 breaks some problems: log base 1 doesn't exist, and "1x²" looks odd.
    if any(abs(values[q["name"]]) == 1 != abs(q["value"]) for q in quantities):
        return False
    if answers[-1] == old_answers[-1]:
        return False
    for i, (step, new, old) in enumerate(zip(steps, answers, old_answers)):
        if new == old and not fixed[i]:
            return False
        if (new > 0) != (old > 0) or (new < 0) != (old < 0):
            return False
        if step["kind"] == "count" and not whole(new):
            return False
        if 0 < abs(new) < .001 <= abs(old):      # too tiny to type comfortably
            return False
        if tidy and ((whole(old) and not whole(new)) or not _as_short(new, old)
                     or (step["kind"] == "money" and clean_cents(old) and not clean_cents(new))):
            return False
    # Keep the story possible: whatever was bigger stays bigger. This is what
    # stops a twin from having more adults than tickets.
    kinds = [q["kind"] for q in quantities] + [s["kind"] for s in steps]
    before = [q["value"] for q in quantities] + list(old_answers)
    after = [values[q["name"]] for q in quantities] + list(answers)
    return all(kinds[i] != kinds[j] or kinds[i] not in ("money", "count")
               or before[i] == before[j]
               or (before[i] < before[j]) == (after[i] < after[j]) and after[i] != after[j]
               for i in range(len(kinds)) for j in range(i))


def make_twin(problem: dict, rng=random, tries: int = 6000):
    """New numbers in the same formulas: (values, answers), or None."""
    steps = problem["steps"]
    old = solve(steps, {q["name"]: q["value"] for q in problem["quantities"]})
    fixed = _never_changes(problem, old, rng)
    for attempt in range(tries):
        values = {q["name"]: _new_number(q, rng) for q in problem["quantities"]}
        try:
            answers = solve(steps, values)
        except MathError:
            continue
        # Insist on friendly numbers first, then settle for possible ones.
        if _twin_ok(problem, values, answers, old, fixed, tidy=attempt < tries * 0.7):
            return values, answers
    return None


def make_twins(problem: dict, count: int = 3) -> list:
    """Up to `count` different twins."""
    twins = []
    for _ in range(count * 3):
        if len(twins) >= count:
            break
        twin = make_twin(problem)
        if twin is None:
            break
        if all(twin[0] != t[0] for t in twins):
            twins.append(twin)
    return twins


def retitle(title: str, quantities: list, values: dict) -> str:
    """A step title with the new numbers, for the few titles that mention a
    number from the problem, such as "Find x(x - 6)", or the name we gave it,
    such as "Find e^x at x = ln(bound)". A name that is also an ordinary word,
    as in "Find the growth rate", is left alone unless it sits inside math."""
    by_name = {q["name"]: q for q in quantities}
    names = "|".join(sorted(map(re.escape, by_name), key=len, reverse=True)) or r"(?!)"
    long_names = "|".join(re.escape(n) for n in by_name if "_" in n) or r"(?!)"
    in_math = r"(?:(?<=[A-Za-z]\()|(?<=\^)|(?<=\^\()|(?<![\w)]-)(?<=-)"
    in_math += r"|(?<=\bln )|(?<=[\d)]/)"
    in_math += r"|(?<=\bby ))" if re.search("divid|multipl", title, re.I) else ")"
    number = rf"(?<![\w.^])(?:{_NUMBER})(?![\d.]*\d)"

    def swap(match):
        if name := match["braced"] or match["long"] or match["short"]:
            return show(values[name], by_name[name]["kind"])
        old = float(match[0].replace(",", ""))
        same = [q for q in quantities if q["value"] == old]
        if len(same) != 1 or values[same[0]["name"]] == old:
            return match[0]
        return show(values[same[0]["name"]], same[0]["kind"])
    return re.sub(rf"\{{(?P<braced>{names})\}}|\b(?P<long>{long_names})\b"
                  rf"|{in_math}(?P<short>{names})\b|{number}", swap, title)


def _powers(text: str) -> str:
    """x^2 as x²"""
    return re.sub(r"\^(\d+)", lambda m: m[1].translate(str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")), text)


def fill(template: str, quantities: list, values: dict) -> list:
    """The problem as pieces of text, with the numbers marked."""
    kinds, pieces, last = {q["name"]: q["kind"] for q in quantities}, [], 0
    for m in re.finditer(r"\{(\w+)\}", template):
        if m.start() > last:
            pieces.append({"text": _powers(template[last:m.start()]), "number": False})
        pieces.append({"text": show(values[m[1]], kinds[m[1]]), "number": True})
        last = m.end()
    if last < len(template):
        pieces.append({"text": _powers(template[last:]), "number": False})
    return pieces
