"""The file helpers live in files.py, so modules that build.py uses can share them."""

import ast
from pathlib import Path

from ubiq import files
from ubiq.config import load_config
from ubiq.globs import Glob
from ubiq.index import Index

SRC = Path(files.__file__).parent
HELPERS = {"ScanTrace", "_ignored", "expand", "close_docs", "installed"}


def _defined(module: str) -> set[str]:
    tree = ast.parse((SRC / module).read_text())
    return {node.name for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.ClassDef))}


def test_file_helpers_are_defined_in_files_and_not_in_build():
    assert HELPERS <= _defined("files.py")
    assert not HELPERS & _defined("build.py")
    assert "display_path" in _defined("base.py")
    assert not {"display_path"} & _defined("build.py")


def test_expand_and_close_docs_record_their_reasons_in_a_trace_through_the_index(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "a.md").write_text("[b](b.md)\n")
    (tmp_path / "docs" / "b.md").write_text("b\n")
    (tmp_path / "docs" / "skip.md").write_text("[a](a.md)\n")
    (tmp_path / "ubiq.yaml").write_text("ignore: [docs/skip.md]\n")
    index = Index(load_config(tmp_path))
    ignore = index.config.ignore
    trace = files.ScanTrace(tmp_path)
    globs = (Glob.parse("docs/a.md", tmp_path), *ignore)
    seeds = files.expand(globs, ignore, trace, index=index)
    assert seeds == [tmp_path / "docs" / "a.md"]
    closed = files.close_docs(seeds, trace, index=index)
    assert [path.name for path in closed] == ["a.md", "b.md"]
    result = {item["file"]: item for item in trace.result()["files"]}
    assert result["docs/skip.md"]["included"] is False
    assert result["docs/skip.md"]["reasons"] == [
        {"kind": "docs", "pattern": "docs/skip.md", "ignored_by": "docs/skip.md"}]
    assert result["docs/b.md"]["reasons"] == [{"kind": "link", "from": "docs/a.md"}]
