"""Each shared job has one owner: git calls, path display, and the schema-file walk."""
from __future__ import annotations

import ast
import inspect
from pathlib import Path

import ubiq
from ubiq import advances, cycles, schemas
from ubiq.revision import run_git

SRC = Path(ubiq.__file__).parent


def test_run_git_returns_the_process_for_any_exit_code(tmp_path):
    done = run_git(tmp_path, "rev-parse", "--is-inside-work-tree")
    assert done.returncode != 0 or done.stdout.strip() == b"false"


def test_only_revision_starts_git():
    starters = []
    for path in sorted(SRC.glob("*.py")):
        if path.name in {"revision.py", "sync.py"}:  # sync.py's git calls are step split-sync-module's
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "run" and isinstance(node.func.value, ast.Name)
                    and node.func.value.id == "subprocess"):
                starters.append(path.name)
    assert starters == []


def test_no_module_writes_the_relative_path_display_again():
    copies = [p.name for p in sorted(SRC.glob("*.py"))
              if p.name != "base.py" and ".resolve().relative_to(root.resolve()).as_posix()" in p.read_text(encoding="utf-8")]
    assert copies == []


def test_the_names_other_modules_import_are_public():
    assert callable(schemas.readable_annotations) and callable(schemas.in_namespace)
    assert callable(schemas.spec_paths)
    assert not hasattr(schemas, "_readable_annotations") and not hasattr(schemas, "_in_namespace")
    assert "spec_paths" in inspect.getsource(advances) and not hasattr(advances, "_files")
    assert cycles.in_namespace is schemas.in_namespace
