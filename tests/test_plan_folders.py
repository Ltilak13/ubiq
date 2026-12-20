"""Finished plans live in `docs/plans/done/`, and a plan there is done and still a plan record."""
from pathlib import Path

import pytest

from ubiq.config import load_config
from ubiq.index import Index
from ubiq.plan_index import load_plans
from ubiq.schemas import record_files

ROOT = Path(__file__).resolve().parents[1]


def status_of(path: Path) -> str:
    return next(line.split(":", 1)[1].strip() for line in path.read_text().splitlines() if line.startswith("status:"))


@pytest.mark.repo
def test_a_plan_in_the_done_folder_is_done():
    done = sorted((ROOT / "docs/plans/done").glob("[a-z]*.md"))
    assert done
    assert [p.name for p in done if status_of(p) != "done"] == []


@pytest.mark.repo
def test_a_done_plan_is_still_a_plan_record_and_is_listed_in_the_plans_readme():
    index = Index(load_config(ROOT))
    records = {f.path.name for f in record_files(index, "plan")}
    done = {p.name for p in (ROOT / "docs/plans/done").glob("[a-z]*.md")}
    assert done and done <= records
    readme = (ROOT / "docs/plans/README.md").read_text()
    for name in sorted(done):
        assert f"](done/{name})" in readme
    assert {p["file"].name for p in load_plans(index)} >= done
