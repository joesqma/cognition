import copy
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
EXAMPLES = json.loads((ROOT / "examples.json").read_text())       # on the site
BASIC = json.loads((ROOT / "tests" / "basic.json").read_text())   # simpler ones, for tests


@pytest.fixture
def jacket():
    e = copy.deepcopy(BASIC[0])
    return e["problem"], e["chat"]


@pytest.fixture(params=EXAMPLES + BASIC, ids=lambda e: e["name"])
def example(request):
    e = copy.deepcopy(request.param)
    return e["problem"], e["chat"]


@pytest.fixture(params=EXAMPLES, ids=lambda e: e["name"])
def saved_example(request):
    e = copy.deepcopy(request.param)
    return e["problem"], e["chat"]
