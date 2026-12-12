"""Step readme-line-edits of plan view-sync: a changed copy of a field in a README line updates it.

A composed README line is a field link inside a managed section (README composition, #65),
so `ubiq sync` carries it back the way it carries back any field link.
"""
import io
import subprocess
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import yaml

from ubiq.cli import main

START, END = "<!-- ubiq:readme:start -->\n", "<!-- ubiq:readme:end -->\n"


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        status = main(list(argv))
    return status, out.getvalue(), err.getvalue()


def repository(root: Path) -> tuple[Path, Path, Path]:
    """A skill listed in the root README and in its folder's README, committed."""
    record = root / "skills/closeout/SKILL.md"
    record.parent.mkdir(parents=True)
    record.write_text("---\nname: closeout\nreadme: [root, parent]\nsummary: Runs the audit.\n---\n\n# Closeout\n")
    parent = root / "skills/README.md"
    parent.write_text("# Skills\n\n" + START + "- [Runs the audit.](closeout/SKILL.md#summary)\n" + END)
    top = root / "README.md"
    top.write_text("# Tools\n\n" + START + "- [Runs the audit.](skills/closeout/SKILL.md#summary)\n" + END)
    (root / "ubiq.yaml").write_text('docs: ["README.md"]\nglossary: [{glob: "skills/**/SKILL.md", term_field: name}]\n')
    assert run("check", "--root", str(root))[0] == 0
    for args in (["init", "-q"], ["add", "."], ["commit", "-q", "-m", "baseline"]):
        subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                       check=True, capture_output=True)
    return record, parent, top


def summary(record: Path) -> str:
    return yaml.safe_load(record.read_text().split("---\n")[1])["summary"]


def test_a_changed_readme_line_updates_the_field_and_every_other_readme(tmp_path):
    record, parent, top = repository(tmp_path)
    top.write_text(top.read_text().replace("[Runs the audit.]", "[Runs the close-out audit: every task.]"))
    status, out, err = run("sync", "--root", str(tmp_path))
    assert status == 1, out + err
    assert "+++ b/skills/README.md" in out and "+++ b/skills/closeout/SKILL.md" in out
    assert run("sync", "--root", str(tmp_path), "--write")[0] == 0
    # A colon in the text needs quotes in YAML, and the value stays the same text.
    assert summary(record) == "Runs the close-out audit: every task."
    assert "- [Runs the close-out audit: every task.](closeout/SKILL.md#summary)\n" in parent.read_text()
    assert run("check", "--root", str(tmp_path))[0] == 0
    assert run("sync", "--root", str(tmp_path), "--write")[1] == ""


def test_a_changed_field_rewrites_each_readme_line(tmp_path):
    record, parent, top = repository(tmp_path)
    record.write_text(record.read_text().replace("summary: Runs the audit.", "summary: Audits each task."))
    assert run("sync", "--root", str(tmp_path), "--write")[0] == 0
    assert "- [Audits each task.](closeout/SKILL.md#summary)\n" in parent.read_text()
    assert "- [Audits each task.](skills/closeout/SKILL.md#summary)\n" in top.read_text()


def test_a_readme_line_and_its_field_that_both_changed_conflict(tmp_path):
    record, parent, top = repository(tmp_path)
    record.write_text(record.read_text().replace("summary: Runs the audit.", "summary: Audits each task."))
    parent.write_text(parent.read_text().replace("[Runs the audit.]", "[Checks the work.]"))
    before = [p.read_text() for p in (record, parent, top)]
    status, _, err = run("sync", "--root", str(tmp_path), "--write")
    assert status == 2
    assert "skills/README.md:4: conflict: the label 'Checks the work.' and summary 'Audits each task.'" in err
    assert [p.read_text() for p in (record, parent, top)] == before
