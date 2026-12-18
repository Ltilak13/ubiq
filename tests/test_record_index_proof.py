"""Step `record-index` of plan simplification-2 (#437) is proved when its seven steps are."""
from pathlib import Path

import pytest

from ubiq import proof
from ubiq.config import load_config
from ubiq.index import Index
from ubiq.schemas import record_files

ROOT = Path(__file__).resolve().parents[1]
# The steps that carry out decision 0017, in the order the plan lands them.
INDEX_STEPS = ("schema-check-once", "index-frontmatter", "index-vocabulary", "index-documents",
               "index-walk", "index-schemas", "index-query")


@pytest.mark.repo
def test_the_seven_record_index_steps_are_proved_through_the_index():
    # A step is proved by the tests it cites in `checks:`, each of which must exist, or, when
    # it cites none, by `status: done` with a complete review. Their own runs decide the tests.
    index = Index(load_config(ROOT))
    [plan] = [file for file in record_files(index, "plan") if file.data["name"] == "simplification-2"]
    steps = plan.data["steps"]
    for name in INDEX_STEPS:
        spec = steps[name]
        if proof.executable(spec):
            assert proof.cited(spec), f"{name} cites no test"
            assert all(proof.defined(node, index) == "" for node in proof.cited(spec)), name
        else:
            assert spec.get("status") == "done" and proof.review_text(spec), f"{name} has no signed review"
    assert "`record-index` is proved when its seven steps are." in plan.path.read_text(encoding="utf-8")
