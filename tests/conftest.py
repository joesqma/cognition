import copy
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
EXAMPLES = json.loads((ROOT / "examples.json").read_text())


@pytest.fixture
def jacket():
    e = copy.deepcopy(EXAMPLES[0])
    return e["problem"], e["chat"]


@pytest.fixture(params=EXAMPLES, ids=lambda e: e["name"])
def example(request):
    e = copy.deepcopy(request.param)
    return e["problem"], e["chat"]
