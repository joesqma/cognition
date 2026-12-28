import json
import math
import random
from pathlib import Path

import pytest

from checker import (MathError, close, evaluate, fill, make_twin, make_twins, numbers_in,
                     parse_answer, retitle, show, solve, verify)


def test_jacket(jacket):
    steps = jacket[0]["steps"]
    assert solve(steps, dict(price=80, off=25, tax=6)) == [20, 60, 3.6, 63.6]
    assert solve(steps, dict(price=120, off=30, tax=5)) == [36, 84, 4.2, 88.2]


def test_taxing_the_full_price_is_wrong():
    assert not close(6.00, 4.20, "money")


def test_good_examples_pass(example):
    problem, chat = example
    labels = [s["done_by"] for s in problem["steps"]]
    assert verify(problem, chat) == (True, "")
    assert [s["done_by"] for s in problem["steps"]] == labels


def test_wrong_chat_answer_refused(jacket):
    problem, chat = jacket
    problem["chat_answer"] = 65.0
    assert verify(problem, chat.replace("63.60", "65.00")) == (False, "answer")


@pytest.mark.parametrize("wrong", ["63.59", "63.50", "64", "84.80"])
def test_near_misses_refused(jacket, wrong):
    problem, chat = jacket
    problem["chat_answer"] = float(wrong)
    assert verify(problem, chat.replace("63.60", wrong)) == (False, "answer")


def test_answer_the_chat_never_gave_refused(jacket):
    problem, chat = jacket
    assert verify(problem, chat.replace("63.60", "65.00")) == (False, "numbers")


def test_wrong_number_refused(jacket):
    problem, chat = jacket
    problem["quantities"][0]["value"] = 81
    assert verify(problem, chat) == (False, "numbers")


def test_missing_quote_becomes_unclear(jacket):
    problem, chat = jacket
    problem["steps"][0]["evidence"] = "I worked out the discount myself"
    assert verify(problem, chat)[0]
    assert problem["steps"][0]["done_by"] == "unclear"


def test_student_credit_needs_a_student_line(jacket):
    problem, chat = jacket
    problem["steps"][0]["done_by"] = "student"   # but the quote is the SI's
    assert verify(problem, chat)[0]
    assert problem["steps"][0]["done_by"] == "unclear"


@pytest.mark.parametrize("count", [0, 1, 9])
def test_step_count(jacket, count):
    problem, chat = jacket
    problem["steps"] = (problem["steps"] * 3)[:count]
    assert verify(problem, chat) == (False, "steps")


def test_template_must_use_every_number(jacket):
    problem, chat = jacket
    problem["template"] = "A ${price} jacket is {off}% off."
    assert verify(problem, chat) == (False, "template")


@pytest.mark.parametrize("formula", [
    "__import__('os')", "price.__class__", "9**9**9", "1/0", "sqrt(-1)", "(-8)**0.5",
    "price[0]", "lambda: 1", "'a'*9", "True+1", "sqrt(1, 2)", "sqrt(x=1)", "unknown+1",
    "[1][0]", "1 if 1 else 2", "10**99", "1j", "", "price;1",
    "+".join("1" * 60), "tan(90)", "log(0)", "1" * 300, "price:=3", "exec('1')"])
def test_unsafe_formulas(formula):
    with pytest.raises(MathError):
        evaluate(formula, {"price": 80})


@pytest.mark.parametrize("formula,want", [
    ("b**2-4*c", 9), ("(b+3)/2", 5), ("2*pi*b", 14 * math.pi), ("sin(30)", .5),
    ("log(1000)", 3), ("ln(1)", 0), ("0.1+0.2", .3), ("-b", -7), ("b^2", 49), ("atan(1)", 45)])
def test_formulas(formula, want):
    assert evaluate(formula, {"b": 7, "c": 10}) == pytest.approx(want, abs=1e-10)


@pytest.mark.parametrize("answer,right,kind,ok", [
    (1.04, 1.05, "", False), (0.0313, 0.03125, "", True), (201, 200, "", False),
    (88.00, 88.20, "money", False), (88.20, 88.20, "money", True), (88.19, 88.20, "money", False),
    (1687.30, 1687.296, "money", True), (0.333, 1 / 3, "", True), (0.3, 1 / 3, "", False)])
def test_close(answer, right, kind, ok):
    assert close(answer, right, kind) is ok


@pytest.mark.parametrize("typed,want", [
    ("3/4", .75), ("-2", -2), ("\u22122", -2), ("$1,200.50", 1200.5), ("25%", 25), ("x = 8", 8),
    ("1 1/2", 1.5), ("5pi", 5 * math.pi), ("5π", 5 * math.pi), (".5", .5), ("-3/4", -.75),
    ("-$5", -5), ("$-5", -5), ("½", .5), ("abc", None), ("", None), ("1/0", None), ("3+4", None),
    ("1,2", None), ("1e5", None)])
def test_parse_answer(typed, want):
    got = parse_answer(typed)
    assert got == (want if want is None else pytest.approx(want))


def test_numbers_in_pasted_text():
    found = numbers_in("It's $1,500 at 4.5%, 2/3 of it, \u22127, \\frac{3}{8} and 1 1/2")
    for n in (1500, 4.5, 2 / 3, 7, 3 / 8, 1.5):
        assert any(abs(n - f) < 1e-9 for f in found)


@pytest.mark.parametrize("value,kind,want", [
    (88.2, "money", "88.20"), (1500, "money", "1,500"), (1 / 3, "measure", "1/3"),
    (.25, "measure", "0.25"), (8, "count", "8"), (2010, "measure", "2010"),
    (3.14159265, "measure", "3.1416"), (-2.5, "measure", "-2.5")])
def test_show(value, kind, want):
    assert show(value, kind) == want


def problem_of(template, quantities, steps, answer):
    return {"status": "ok", "template": template, "chat_answer": answer,
            "quantities": [dict(name=n, value=v, kind=k) for n, v, k in quantities],
            "steps": [dict(title="t", formula=f, result=r, kind=k, unit="", done_by="unclear",
                           evidence="") for f, r, k in steps]}


def test_multiple_choice_letter():
    p = problem_of("If {a}x = {b}, what is x + 1?", [("a", 4, "measure"), ("b", 20, "measure")],
                   [("b/a", "x", "measure"), ("x+1", "y", "measure")], 6)
    assert verify(p, "User: If 4x = 20, what is x+1? A) 4 B) 6 C) 8\nAI: The answer is B.")[0]


def test_pi_and_root_answers():
    p = problem_of("Radius {r}. Area?", [("r", 5, "measure")],
                   [("r**2", "s", "measure"), ("pi*s", "a", "measure")], 78.54)
    assert verify(p, "Me: radius 5, area? SI: r^2 = 25 so the area is 25π.")[0]


def test_100_random_jacket_twins(jacket):
    problem = jacket[0]
    old = {q["name"]: q["value"] for q in problem["quantities"]}
    for seed in range(100):
        values, answers = make_twin(problem, random.Random(seed))
        assert answers == solve(problem["steps"], values)
        assert all(values[n] != old[n] for n in old)
        price, off, tax = values["price"], values["off"], values["tax"]
        assert 0 < off < 100 and off % 5 == 0 and 1 <= tax < 100 and price % 5 == 0
        assert answers[-1] == pytest.approx(price * (1 - off / 100) * (1 + tax / 100))


def test_ticket_stories_stay_possible():
    from conftest import BASIC
    problem = BASIC[3]["problem"]
    for seed in range(60):
        twin = make_twin(problem, random.Random(seed))
        if twin:
            values, answers = twin
            assert 0 < answers[-1] < values["n"] and float(answers[-1]).is_integer()
            assert values["adult"] > values["child"]


def test_examples_always_get_new_numbers(example):
    problem = example[0]
    for _ in range(8):
        twins = make_twins(problem)
        assert twins
        for values, answers in twins:
            assert answers == solve(problem["steps"], values)


@pytest.mark.parametrize("cosine", ["cos(c)", "cos(c*pi/180)", "cos(c * (pi / 180))", "cos(pi/180*c)", "cos((pi/180)*c)"])
def test_angles_are_not_converted_twice(cosine):
    p = problem_of("Sides {a} and {b} with a {c} degree angle between them. Third side?",
                   [("a", 5, "measure"), ("b", 8, "measure"), ("c", 60, "measure")],
                   [("a**2+b**2", "s", "measure"), (cosine, "k", "measure"),
                    ("2*a*b*k", "t", "measure"), ("sqrt(s-t)", "x", "measure")], 7)
    assert verify(p, "Me: sides 5 and 8, 60 degrees\nSI: 7") == (True, "")
    assert p["steps"][1]["formula"] == "cos(c)"


def test_angles_found_with_an_inverse_are_not_converted_twice():
    p = problem_of("Legs {a} and {b}. Angle opposite the first?", [("a", 5, "measure"), ("b", 5, "measure")],
                   [("a/b", "r", "measure"), ("atan(r)*180/pi", "x", "measure")], 45)
    assert verify(p, "Me: legs 5 and 5\nSI: 45 degrees") == (True, "")


def test_dollar_signs_only_on_money():
    p = problem_of("Start with ${n} bacteria, sold at ${cost} each. Total?",
                   [("n", 500, "count"), ("cost", 3, "measure")],
                   [("n*cost", "t", "measure"), ("t+0", "u", "measure")], 1500)
    assert verify(p, "Me: 500 bacteria at $3 each? SI: 1500")[0]
    assert p["template"] == "Start with {n} bacteria, sold at ${cost} each. Total?"


def test_titles_follow_the_new_numbers():
    given = [dict(name="shift", value=6, kind="measure"), dict(name="right", value=4, kind="measure")]
    new = dict(shift=14, right=5)
    assert retitle("Find the product x(x - 6)", given, new) == "Find the product x(x - 14)"
    for same in ("Find x^4", "Find 16 plus x", "Find x4", "Find 6.5 more", "Find the root"):
        assert retitle(same, given, new) == same


def test_titles_never_show_our_own_names():
    given = [dict(name="bound", value=3, kind="measure"), dict(name="rate", value=4, kind="measure"),
             dict(name="exp_k", value=7, kind="measure")]
    new = dict(bound=5, rate=2, exp_k=8)
    for title, now, later in [
            ("Find e^x at x = ln(bound)", "Find e^x at x = ln(3)", "Find e^x at x = ln(5)"),
            ("Find e^(-rate times ln(bound))", "Find e^(-4 times ln(3))", "Find e^(-2 times ln(5))"),
            ("Divide by exp_k", "Divide by 7", "Divide by 8"),
            ("Find e^(ln bound) and 1/rate", "Find e^(ln 3) and 1/4", "Find e^(ln 5) and 1/2"),
            ("Find 1 divided by rate", "Find 1 divided by 4", "Find 1 divided by 2"), ("Find 2^{rate}", "Find 2^4", "Find 2^2"),
            *[(t, t, t) for t in ("Find the growth rate", "Find the total (rate included)",
                                  "Find the flat-rate price", "Find the upper bound")]]:
        assert retitle(title, given, {q["name"]: q["value"] for q in given}) == now
        assert retitle(title, given, new) == later


def test_new_numbers_avoid_tiny_answers():
    p = problem_of("Find {b} to the power of -{k}, divided by {k}.", [("b", 3, "measure"), ("k", 4, "measure")],
                   [("b**(-k)", "p", "measure"), ("p/k", "x", "measure")], 1 / 324)
    for seed in range(40):
        _, answers = make_twin(p, random.Random(seed))
        assert min(answers) >= .001
    assert show(.000064) == "0.000064" and show(-.00032) == "-0.00032"


def test_only_real_fractions_are_shown_as_fractions():
    assert [show(v) for v in (5.7004397, 1 / 3, 0.333333, 5 / 6)] == ["5.7004", "1/3", "1/3", "5/6"]


TYPES = {
    "compound interest": ([("P", 1500, "money"), ("r", 4, "percent"), ("n", 3, "measure")],
                          [("1+r/100", "g", "measure"), ("g**n", "m", "measure"), ("P*m", "A", "money")]),
    "quadratic": ([("b", 7, "measure"), ("c", 10, "measure")],
                  [("b**2-4*c", "D", "measure"), ("sqrt(D)", "s", "measure"), ("(b+s)/2", "x", "measure")]),
    "height": ([("d", 40, "measure"), ("angle", 35, "measure")],
               [("tan(angle)", "t", "measure"), ("d*t", "h", "measure")]),
    "slope": ([("x1", 2, "measure"), ("y1", 5, "measure"), ("x2", 6, "measure"), ("y2", 17, "measure")],
              [("y2-y1", "dy", "measure"), ("x2-x1", "dx", "measure"), ("dy/dx", "m", "measure")]),
    "half-life": ([("A", 200, "measure"), ("h", 6, "measure"), ("t", 18, "measure")],
                  [("t/h", "n", "measure"), ("0.5**n", "f", "measure"), ("A*f", "L", "measure")]),
    "average speed": ([("d1", 120, "measure"), ("t1", 2, "measure"), ("d2", 90, "measure"), ("t2", 3, "measure")],
                      [("d1+d2", "D", "measure"), ("t1+t2", "T", "measure"), ("D/T", "v", "measure")]),
}


@pytest.mark.parametrize("name", TYPES)
def test_other_problem_types_get_twins(name):
    quantities, steps = TYPES[name]
    p = problem_of(" ".join("{%s}" % q[0] for q in quantities), quantities, steps, 0)
    twins = make_twins(p)
    assert len(twins) == 3
    assert "".join(x["text"] for x in fill(p["template"], p["quantities"], twins[0][0]))


def test_seven_and_eight_steps_are_allowed():
    for count in (7, 8):
        steps = [("a+1", "s0", "measure")] + [(f"s{i - 1}+1", f"s{i}", "measure") for i in range(1, count)]
        problem = problem_of("Start at {a}. Where do you end?", [("a", 5, "measure")], steps, 5 + count)
        assert verify(problem, f"Me: start at 5\nSI: {5 + count}") == (True, "")


def test_completing_the_square_keeps_tidy_numbers():
    """The chat's own method gives six steps, and new numbers must stay friendly."""
    problem = problem_of(
        "f(x) = {a}x^2 - {b}x + {c}. For what value of x does f(x) reach its minimum?",
        [("a", 2, "measure"), ("b", 28, "measure"), ("c", 45, "measure")],
        [("b/a", "p", "measure"), ("p/2", "half", "measure"), ("half**2", "square", "measure"),
         ("a*square", "taken", "measure"), ("c-taken", "low", "measure"), ("half", "x", "measure")], 7)
    assert verify(problem, "f(x)=2x2-28x+45 so x = 7") == (True, "")
    for seed in range(40):
        _, answers = make_twin(problem, random.Random(seed))
        assert all(abs(a - round(a, 2)) < 1e-9 for a in answers)


def test_a_step_made_of_fixed_numbers_still_gets_new_versions():
    problem = problem_of(
        "A right triangle has another angle of {a} degrees. Find the third angle.",
        [("a", 35, "measure")], [("180-90", "rest", "measure"), ("rest-a", "x", "measure")], 55)
    assert verify(problem, "a right triangle with a 35 degree angle, so 55") == (True, "")
    twins = make_twins(problem)
    assert len(twins) == 3
    assert all(answers[0] == 90 and answers[1] != 55 for _, answers in twins)


def test_a_step_that_is_always_zero_still_gets_new_versions():
    """Where y = e^x meets y = e^(-kx): always 0, though the formula uses k."""
    problem = problem_of("Find the area between y = e^x and y = e^(-{k}x), up to x = ln {b}.",
                         [("k", 4, "measure"), ("b", 3, "measure")],
                         [("0/(1+k)", "meet", "measure"), ("b**(-k)", "p", "measure"), ("p/k", "q", "measure"),
                          ("b+q", "top", "measure"), ("1+1/k", "low", "measure"), ("top-low", "x", "measure")], 142 / 81)
    for seed in range(20):
        values, answers = make_twin(problem, random.Random(seed))
        assert answers[0] == 0 and values["k"] != 4 and values["b"] != 3


def test_the_final_answer_must_change():
    problem = problem_of("Start with {a}. Double it, then find 180 minus 90.", [("a", 5, "measure")],
                         [("a*2", "twice", "measure"), ("180-90", "x", "measure")], 90)
    assert make_twin(problem, random.Random(1)) is None


def test_a_problem_with_only_fixed_numbers_has_no_new_version():
    problem = problem_of("What is the square root of the square of 3?", [],
                         [("3*3", "s", "measure"), ("sqrt(s)", "x", "measure")], 3)
    assert verify(problem, "Me: 3 squared, then the root?\nSI: 3") == (False, "no_twin")


# ------------------------------------------- numbers that turn into 1

EXAMPLES = json.loads((Path(__file__).parent.parent / "examples.json").read_text())


def one_number(value, formula="n*7+40", kind="measure"):
    return dict(quantities=[dict(name="n", value=value, kind=kind)],
                steps=[dict(title="Work it out", formula=formula, result="r", kind="measure", unit="")])


@pytest.mark.parametrize("example", EXAMPLES, ids=[e["name"] for e in EXAMPLES])
def test_an_example_never_gets_a_new_1(example):
    was = {q["name"]: q["value"] for q in example["problem"]["quantities"]}
    for seed in range(40):
        twin = make_twin(example["problem"], random.Random(seed))
        assert twin, "no twin"
        assert not [n for n, v in twin[0].items() if abs(v) == 1 and abs(was[n]) != 1]


@pytest.mark.parametrize("value,kind", [(2.0, "measure"), (-2.0, "measure"), (0.5, "measure"), (-0.5, "measure"),
                                        (1.2, "measure"), (2.0, "percent"), (2.0, "count")])
def test_no_number_turns_into_1(value, kind):
    twins = [make_twin(one_number(value, kind=kind), random.Random(seed)) for seed in range(200)]
    assert all(twins)
    assert not [t for t in twins if abs(t[0]["n"]) == 1]


@pytest.mark.parametrize("value", [1.0, -1.0])
def test_a_number_that_was_already_1_still_gets_a_twin(value):
    assert all(make_twin(one_number(value), random.Random(seed)) for seed in range(50))
