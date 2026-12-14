"""Every command that writes files follows one rule (spec: Writing commands).

Without `--write` a command prints the unified diff that `--write` would apply, and exits 1
when there is one and 0 when there is none. `--write` changes only what differs, so a second
run changes nothing, and no command writes through a symlink that leaves the repository.
"""
import io
import re
import shutil
import subprocess
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest

from ubiq.cli import main, parser

ROOT = Path(__file__).resolve().parents[1]

# Each writing command, and the file in the fixture repository that its `--write` refreshes last.
# `ubiq maps` refreshes every generated block, in path order: the decision and plan lists, the
# support table, the record map and the reference block.
COMMANDS = {
    "maps": "ref.md",
    "adoption": "adoption.md",
    "sync": "plans/fork.md",
}
# Commands that create files and refuse to overwrite one, the rule's noted exception.
CREATORS = {"init", "new"}


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        status = main(list(argv))
    return status, out.getvalue(), err.getvalue()


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def repository(root: Path) -> Path:
    """A repository where each writing command has one stale generated block to refresh."""
    write(root / "ubiq.yaml", (
        "glossary:\n"
        "  - {glob: 'plans/*.md', term_field: name, ns: plan}\n"
        "  - {glob: 'd/[0-9]*.md', term_field: name, ns: decision}\n"
        "docs: ['*.md', 'd/*.md', 'plans/*.md']\n"
        "maps:\n  steps: {select: plan-steps, owner: plan}\n"
        "support:\n  records: '.ubiq/support/*.md'\n  table: guide.md\n"
        "adoption: {readme: adoption.md}\n"
        "sync:\n  repo: o/r\n  records:\n    - {glob: 'd/[0-9]*.md', kind: decision}\n"
        "    - {glob: 'plans/[a-z]*.md', kind: plan}\n"))
    write(root / "plans/fork.md", "---\nname: fork\nstatus: active\nissue: 9\nsteps:\n  a: {requires: []}\n  b: {requires: [a]}\n"
          "  c: {requires: [a]}\n---\n\n# Fork\n\n<!-- ubiq:map preset=steps -->\nstale\n<!-- /ubiq:map -->\n")
    write(root / ".ubiq/support/python-3.12.md", "---\nname: python-3.12\nruntime: python\nversion: '3.12'\n"
          "status: supported\neol: 2028-10-31\nreason: Current.\n---\n")
    write(root / "guide.md", "# Guide\n\n<!-- ubiq:support-table -->\nstale\n<!-- /ubiq:support-table -->\n")
    write(root / "adoption.md", "# Adoption\n\n<!-- ubiq:adoption:start -->\nstale\n<!-- ubiq:adoption:end -->\n")
    write(root / "d/0001-alpha.md", "---\nname: alpha\nquestion: 5\nstatus: accepted\ndecided: 2026-11-27\n"
          "by: me\noptions: [a, b]\noutcome:\n  - Use a.\n---\n\nWhy.\n")
    write(root / "plans/README.md", "# Plans\n\n<!-- ubiq-plans:start -->\nstale\n<!-- ubiq-plans:end -->\n")
    write(root / "d/README.md", "# Decisions\n\n<!-- ubiq-decisions:start -->\nstale\n<!-- ubiq-decisions:end -->\n")
    write(root / "ref.md", "# Ref\n\n<!-- ubiq:reference view=commands -->\nstale\n<!-- /ubiq:reference -->\n")
    return root


def snapshot(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


@pytest.mark.parametrize("command", sorted(COMMANDS))
def test_a_dry_run_prints_the_diff_that_write_applies_and_exits_1(tmp_path, command):
    root = repository(tmp_path / "repo")
    before = snapshot(root)
    status, out, err = run(command, "--root", str(root))
    assert status == 1, out + err
    assert snapshot(root) == before, "a dry run wrote a file"
    assert f"--- a/{COMMANDS[command]}\n+++ b/{COMMANDS[command]}\n" in out
    # The printed diff is exactly what `--write` does: applied to a copy, it gives the same bytes.
    copy = tmp_path / "copy"
    shutil.copytree(root, copy)
    patch = out[out.index("--- a/"):]
    subprocess.run(["git", "apply", "-p1", "-"], input=patch, text=True, cwd=copy, check=True)
    status, out, err = run(command, "--root", str(root), "--write")
    assert status == 0, out + err
    assert out.endswith(f"updated: {COMMANDS[command]}\n")
    assert snapshot(copy) == snapshot(root)


@pytest.mark.parametrize("command", sorted(COMMANDS))
def test_a_dry_run_exits_0_and_prints_no_diff_when_nothing_would_change(tmp_path, command):
    root = repository(tmp_path)
    assert run(command, "--root", str(root), "--write")[0] == 0
    status, out, err = run(command, "--root", str(root))
    assert status == 0, out + err
    assert "--- a/" not in out and "+++ b/" not in out


@pytest.mark.parametrize("command", sorted(COMMANDS))
def test_a_second_write_changes_nothing(tmp_path, command):
    root = repository(tmp_path)
    assert run(command, "--root", str(root), "--write")[0] == 0
    written = snapshot(root)
    status, out, err = run(command, "--root", str(root), "--write")
    assert status == 0, out + err
    assert "updated:" not in out
    assert snapshot(root) == written


@pytest.mark.parametrize("command", sorted(COMMANDS))
def test_no_command_writes_a_block_through_a_symlink_out_of_the_repository(tmp_path, command):
    root = repository(tmp_path / "repo")
    destination = root / COMMANDS[command]
    outside = tmp_path / "outside.md"
    outside.write_bytes(destination.read_bytes())
    destination.unlink()
    destination.symlink_to(outside)
    for argv in ((), ("--write",)):
        status, out, err = run(command, "--root", str(root), *argv)
        # `ubiq maps` still refreshes the other generated blocks, which stay inside.
        assert f"+++ b/{COMMANDS[command]}" not in out
        if command in ("maps", "sync"):
            # A record map's destination is its owner's file, and maps are generated only
            # for owners inside the repository, so the block outside is not looked at; a reference
            # block is read only in a document inside the repository. A dry run of `ubiq maps`
            # exits 1 for the other stale blocks inside.
            assert status == (1 if command == "maps" and not argv else 0), out + err
        else:
            # A configured destination outside the repository is an error.
            assert status == 2, out + err
            assert "outside the repository" in out + err
    assert "stale" in outside.read_text(encoding="utf-8")


def commands(command, prefix=""):
    """Each subcommand of `command` and its parser, nested ones named like `sync github`."""
    for action in command._actions:
        for name, sub in (action.choices or {}).items() if action.dest in ("cmd", "target") else ():
            yield f"{prefix}{name}", sub
            yield from commands(sub, f"{prefix}{name} ")


@pytest.mark.repo
def test_the_spec_names_every_command_that_writes_and_its_exceptions():
    section = re.search(r"^## Writing commands\n(.*?)^## ", (ROOT / "docs/spec.md").read_text(encoding="utf-8"),
                        re.DOTALL | re.MULTILINE)
    assert section, "docs/spec.md has no Writing commands section"
    writing = {name for name, sub in commands(parser())
               if any({"--write", "--apply"} & set(a.option_strings) for a in sub._actions)}
    assert writing == set(COMMANDS) | {"sync github"}
    for name in sorted(writing | CREATORS):
        assert f"`ubiq {name}" in section.group(1), name
