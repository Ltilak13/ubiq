"""Executable prose in an existing agent-configuration repository."""

import json

import pytest

from ubiq.cli import main


@pytest.mark.parametrize("broken", ["AGENTS.md", ".cursor/rules/style.mdc", "skills/review/SKILL.md", "notes/memory.md"])
def test_agent_config_checks_each_reachable_source(tmp_path, capsys, broken):
    files = {
        "CLAUDE.md": "@AGENTS.md\n",
        "AGENTS.md": "Read [rules](.cursor/rules/style.mdc) and [review](skills/review/SKILL.md).\n",
        ".cursor/rules/style.mdc": "Use @../../notes/memory.md\n",
        "skills/review/SKILL.md": "---\nname: review\ndescription: Review edits\n---\n# Review\n",
        "notes/memory.md": "Back to @../AGENTS.md\n",
    }
    for name, content in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    assert main(["init", "--preset", "agent-config", "--root", str(tmp_path)]) == 0
    assert all((tmp_path / name).read_text() == content for name, content in files.items())
    check = ["check", "--root", str(tmp_path), "--json"]
    assert main(check) == 0
    capsys.readouterr()
    (tmp_path / broken).write_text(files[broken] + "\nUse @missing.md\n")
    assert main(check) == 1
    assert any(d["file"] == broken and d["line"] == len(files[broken].splitlines()) + 2
               and d["severity"] == "error" for d in json.loads(capsys.readouterr().out)["diagnostics"])


def test_agent_imports_skip_code_comments_and_ordinary_repos(tmp_path, capsys):
    path = tmp_path / "CLAUDE.md"
    path.write_text("`@missing.md`\n<!-- @missing.md -->\n```md\n@missing.md\n```\n")
    assert main(["init", "--preset", "agent-config", "--root", str(tmp_path)]) == 0
    assert main(["check", "--root", str(tmp_path)]) == 0
    (tmp_path / "ubiq.yaml").write_text("docs: [CLAUDE.md]\nreferences: {link: {severity: error}}\n")
    path.write_text("Use @missing.md\n")
    assert main(["check", "--root", str(tmp_path)]) == 0
