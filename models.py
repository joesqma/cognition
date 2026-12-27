"""The shape of the model's answer. Claude must fill in exactly these fields."""
from typing import Literal

from pydantic import BaseModel

Kind = Literal["money", "percent", "count", "measure"]


class Quantity(BaseModel):
    name: str
    value: float
    kind: Kind


class Step(BaseModel):
    title: str      # "Find the discount"
    formula: str    # "price*off/100"
    result: str     # "discount"
    kind: Kind      # "count" means the answer must be a whole number
    unit: str       # "miles", or "" when there is none
    done_by: Literal["student", "si", "unclear"]
    evidence: str   # exact words copied from the chat


class Problem(BaseModel):
    status: Literal["ok", "not_math", "no_clear_answer", "needs_support"]
    template: str   # "A ${price} jacket is {off}% off..."
    quantities: list[Quantity]
    steps: list[Step]
    chat_answer: float
