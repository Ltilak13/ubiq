"""A frontmatter value is never silently cut short by a ` #` that YAML reads as a comment."""

import re
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
# YAML ends a plain scalar at whitespace plus `#`. A deliberate trailing comment has a space after
# the `#`; text right after it ("#60") is cut-off prose.
CUT = re.compile(r"\s+#\S")


def cut_scalars(text):
    """Return (line, parsed value, dropped text) for each plain scalar that a ` #` comment cut short."""
    cuts = []
    lines = text.split("\n")

    def walk(node):
        if isinstance(node, yaml.ScalarNode):
            if node.style is None and node.start_mark.line == node.end_mark.line:
                rest = lines[node.end_mark.line][node.end_mark.column:]
                if CUT.match(rest):
                    cuts.append((node.end_mark.line + 1, node.value, rest.strip()))
        elif isinstance(node, yaml.SequenceNode):
            for child in node.value:
                walk(child)
        elif isinstance(node, yaml.MappingNode):
            for key, value in node.value:
                walk(key)
                walk(value)

    root = yaml.compose(text)
    if root is not None:
        walk(root)
    return cuts


def record_yaml(path, text):
    """The YAML of a record: the frontmatter of a Markdown file (with its line offset), or a whole YAML file."""
    if path.suffix == ".yaml":
        return text, 0
    match = re.match(r"---\n(.*?)\n---(\n|$)", text, re.DOTALL)
    return (match.group(1), 1) if match else (None, 0)


def tracked_records():
    names = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split("\n")
    for name in names:
        markdown = name.endswith((".md", ".mdc")) and not name.startswith("tests/")
        if markdown or (name.endswith(".yaml") and name.startswith(".ubiq/")):
            yield ROOT / name


def test_cut_scalars_finds_a_hash_that_ends_a_value_and_ignores_a_real_comment():
    text = "a:\n  gap: merged (PR #60) and more\n  ok: fine # a real comment\n  quoted: \"in #69 here\"\n"
    assert cut_scalars(text) == [(2, "merged (PR", "#60) and more")]


@pytest.mark.repo
def test_no_record_frontmatter_value_is_cut_by_a_hash_comment():
    problems = []
    for path in tracked_records():
        text, offset = record_yaml(path, path.read_text(encoding="utf-8"))
        if text is None:
            continue
        for line, value, dropped in cut_scalars(text):
            problems.append(f"{path.relative_to(ROOT)}:{line + offset}: parsed {value!r}, dropped {dropped!r}; quote the value")
    assert not problems, "\n".join(problems)
