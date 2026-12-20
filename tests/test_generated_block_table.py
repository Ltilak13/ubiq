"""The README lists of goals, plans, and decisions are rows of one table, not three implementations."""
import inspect
import re

import pytest

from ubiq import decisions, goal_index, plan_index
from ubiq.config import load_config
from ubiq.index import Index
from ubiq.readme_lists import ReadmeList


@pytest.mark.parametrize("module", [goal_index, plan_index, decisions])
def test_each_readme_list_is_a_row_of_the_table_and_reads_no_block_itself(module):
    assert isinstance(module.LIST, ReadmeList) and module.LIST.pair is module.INDEX
    source = inspect.getsource(module)
    assert ".problem" not in source and not re.search(r"(?<![.\w])replace\(", source)


def test_a_list_without_a_block_opts_out_unless_the_table_row_requires_it(tmp_path):
    (tmp_path / "ubiq.yaml").write_text(
        "docs: ['**/*.md']\nsync:\n  repo: o/r\n  records:\n    - {glob: 'plans/*.md', kind: plan}\n")
    (tmp_path / "plans").mkdir()
    (tmp_path / "plans/a.md").write_text("---\nname: a\nstatus: active\n---\n")
    (tmp_path / "plans/README.md").write_text("# Plans\n")
    index = Index(load_config(tmp_path))
    items = plan_index.load_plans(index)
    assert [item["name"] for item in items] == ["a"]
    assert plan_index.LIST.generated(index, items, plan_index.index_rows) == []
    [(readme, rewrite)] = plan_index.LIST.generated(index, items, plan_index.index_rows, optional=False)
    assert readme == tmp_path / "plans/README.md" and rewrite("# Plans\n") is None
