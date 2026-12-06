"""Pins the output of every "relative to root when inside it, else as given" call site.

The expected strings were recorded from the separate copies that the shared
`display_path` replaced, so the refactor is checked against the old output. The cases
are the ones where those copies disagreed: lexical `..`, a symlink inside root, and a
symlinked root.
"""

from pathlib import Path

import pytest

from ubiq import build, symbols
from ubiq.check import Diagnostic
from ubiq.files import display_path


def _cases(tmp_path: Path):
    """Each case maps to (path, root it is relative to, expected output per copy)."""
    root = (tmp_path / "root").resolve()
    root.mkdir()
    outside = (tmp_path / "outside").resolve()
    outside.mkdir()
    (root / "link").symlink_to(outside, target_is_directory=True)
    link_root = tmp_path / "link-root"
    link_root.symlink_to(root, target_is_directory=True)
    return {
        "inside": (root / "docs" / "a.md", root, {
            "build": "docs/a.md", "query": "docs/a.md", "coverage": "docs/a.md",
            "symbols": "docs/a.md", "diagnostic": "docs/a.md",
        }),
        "root-itself": (root, root, {
            "build": ".", "query": ".", "coverage": ".", "symbols": ".", "diagnostic": ".",
        }),
        # symbols._display is only ever given paths inside root (its callers resolve them first).
        "outside": (outside / "x.md", root, {
            "build": str(outside / "x.md"), "query": str(outside / "x.md"),
            "coverage": str(outside / "x.md"), "diagnostic": str(outside / "x.md"),
        }),
        "sibling-with-shared-prefix": (tmp_path / "root-two" / "y.md", root, {
            "build": str(tmp_path / "root-two" / "y.md"), "query": str(tmp_path / "root-two" / "y.md"),
            "coverage": str(tmp_path / "root-two" / "y.md"), "diagnostic": str(tmp_path / "root-two" / "y.md"),
        }),
        # Lexically inside root, so the copies that do not resolve keep the `..`.
        "lexical-dotdot": (root / ".." / "outside" / "x.md", root, {
            "build": "../outside/x.md", "query": "../outside/x.md",
            "coverage": str(outside / "x.md"), "symbols": "../outside/x.md",
            "diagnostic": "../outside/x.md",
        }),
        # Lexically inside root, but the file resolves outside it.
        "symlink-escapes-root": (root / "link" / "x.md", root, {
            "build": "link/x.md", "query": "link/x.md", "coverage": str(outside / "x.md"),
            "symbols": "link/x.md", "diagnostic": "link/x.md",
        }),
        # The root is reached through a symlink; only coverage resolves the path first.
        "root-through-symlink": (link_root / "a.md", link_root, {
            "build": "a.md", "query": "a.md", "coverage": str(root / "a.md"),
            "symbols": "a.md", "diagnostic": "a.md",
        }),
    }


def _via(func: str, path: Path, root: Path) -> str:
    if func == "build":
        return build.display_path(path, root)
    if func == "query":
        return display_path(path, root)
    if func == "coverage":
        return display_path(path, root, resolve=True)
    if func == "symbols":
        return symbols._display(path, root)
    if func == "diagnostic":
        return Diagnostic("E001", "message", path).as_json(root)["file"]
    raise AssertionError(func)


_FUNCS = ["build", "query", "coverage", "symbols", "diagnostic"]
_CASES = ["inside", "root-itself", "outside", "sibling-with-shared-prefix",
          "lexical-dotdot", "symlink-escapes-root", "root-through-symlink"]
# symbols._display is never given a path outside root, so those pairs are not cases. A
# skipped case would withhold the proof of the step that cites this test.
_OUTSIDE_ROOT = {"outside", "sibling-with-shared-prefix"}


@pytest.mark.parametrize("case, func", [(case, func) for case in _CASES for func in _FUNCS
                                        if not (func == "symbols" and case in _OUTSIDE_ROOT)])
def test_display_path_pins_current_output(tmp_path, case, func):
    path, root, answers = _cases(tmp_path)[case]
    assert _via(func, path, root) == answers[func]


@pytest.mark.parametrize("line, expected", [(0, "docs/a.md"), (7, "docs/a.md:7")])
def test_symbol_location_adds_line_only_when_given(tmp_path, line, expected):
    root = (tmp_path / "root").resolve()
    root.mkdir()
    assert symbols._display(root / "docs" / "a.md", root, line) == expected
