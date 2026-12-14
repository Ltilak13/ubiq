"""An index carries its configuration, and one assessment of its schemas keeps every scan error."""
import errno
import json
import os
from pathlib import Path

from ubiq.cli import main


def test_check_reports_an_unscannable_schema_pattern_beside_the_other_diagnostics(tmp_path, monkeypatch, capsys):
    (tmp_path / "glossary").mkdir()
    (tmp_path / "glossary/session.md").write_text("---\nterm: session\n---\n\nA period.\n")
    (tmp_path / "doc.md").write_text("A [[session]] and a [[missing]].\n")
    data = tmp_path / "data"
    data.mkdir()
    (data / "a.md").write_text("---\nx: 1\n---\n")
    (tmp_path / "schema.json").write_text("{}")
    (tmp_path / "ubiq.yaml").write_text(json.dumps({
        "glossary": ["glossary/*.md"], "docs": ["doc.md"],
        "schemas": [{"schema": "schema.json", "files": ["data/**/*.md"]}]}))
    scandir = os.scandir

    def denied(path):
        if Path(path) == data:
            raise PermissionError(errno.EACCES, "Permission denied", str(path))
        return scandir(path)

    monkeypatch.setattr(os, "scandir", denied)
    status = main(["check", "--root", str(tmp_path), "--json"])
    result = json.loads(capsys.readouterr().out)
    assert status == 1
    assert [(d["code"], d["file"]) for d in result["diagnostics"]] == [("E002", "doc.md"), ("E005", "data")]
    assert result["diagnostics"][1]["message"].startswith(
        "cannot scan schema pattern data/**/*.md: [Errno 13] Permission denied")
