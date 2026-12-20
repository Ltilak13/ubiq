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
    for path in sorted(SRC.rglob("*.py")):
        if path.name == "revision.py":
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr == "run" and isinstance(node.func.value, ast.Name)
                    and node.func.value.id == "subprocess"):
                starters.append(path.name)
    assert starters == []


# The standard-library modules that open a network connection.
NETWORK = {"urllib.request", "http.client", "socket", "ssl"}


def test_only_the_github_adapter_opens_a_network_connection():
    openers = set()
    for path in sorted(SRC.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = ([alias.name for alias in node.names] if isinstance(node, ast.Import)
                     else [node.module, *(f"{node.module}.{alias.name}" for alias in node.names)]
                     if isinstance(node, ast.ImportFrom) and not node.level else [])
            if NETWORK & set(names):
                openers.add(path.relative_to(SRC).as_posix())
    assert openers == {"tracking/github.py"}


def test_no_module_writes_the_relative_path_display_again():
    copies = [p.name for p in sorted(SRC.rglob("*.py"))
              if p.name != "base.py" and ".resolve().relative_to(root.resolve()).as_posix()" in p.read_text(encoding="utf-8")]
    assert copies == []


def test_the_names_other_modules_import_are_public():
    assert callable(schemas.readable_annotations)
    assert callable(schemas.spec_paths)
    assert not hasattr(schemas, "_readable_annotations") and not hasattr(schemas, "_in_namespace")
    assert "spec_paths" in inspect.getsource(advances) and not hasattr(advances, "_files")
    assert cycles.IN_NAMESPACE is schemas.IN_NAMESPACE


def test_the_github_adapter_and_ubiq_next_have_their_own_modules():
    def imported(name):
        tree = ast.parse((SRC / "tracking" / f"{name}.py").read_text(encoding="utf-8"))
        defined = {node.name for node in tree.body if isinstance(node, (ast.FunctionDef, ast.ClassDef))}
        modules = {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.level}
        return defined, modules

    sync_defines, _ = imported("sync")
    github_defines, github_imports = imported("github")
    ready_defines, ready_imports = imported("ready")
    assert {"GitHub", "urllib_transport", "closing_numbers", "edited_steps"} <= github_defines
    assert {"ready_work", "cmd_next"} <= ready_defines
    assert not sync_defines & (github_defines | ready_defines)
    # The adapter reads no record and `ubiq next` sits above the sync: no import goes back up.
    assert not {"sync", "ready"} & github_imports
    assert "sync" in ready_imports


def _imports_authored(path: Path) -> bool:
    """Whether the module at `path` imports the marker reader `ubiq.checked.authored`."""
    inside = path.parent.name == "checked"
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if not isinstance(node, ast.ImportFrom):
            continue
        module, names = node.module or "", [alias.name for alias in node.names]
        if inside and node.level == 1 and (module == "authored" or (not module and "authored" in names)):
            return True
        if not inside and node.level == 1 and (module == "checked.authored" or (module == "checked" and "authored" in names)):
            return True
    return False


def test_the_checked_package_holds_exactly_the_modules_that_read_the_check_marker():
    """Decision 0043: a module is in `ubiq.checked` when it reads the marker through `authored`."""
    package = SRC / "checked"
    members = {path.stem for path in package.glob("*.py")} - {"__init__"}
    assert members == {"authored", "lists", "outlines", "tables", "task_lists", "table_keys"}
    readers = {path.relative_to(SRC).as_posix() for path in sorted(SRC.rglob("*.py")) if _imports_authored(path)}
    assert readers == {f"checked/{name}.py" for name in members - {"authored"}}
