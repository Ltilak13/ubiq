"""A term named after a path keeps the path as written."""

import json

from test_ubiq import make_repo

from ubiq.cli import main

CONFIG = 'glossary: ["glossary/*.md"]\ndocs: ["doc.md"]\n'
PATH_RECORD = "---\nterm: scripts/run_tests.sh\nns: script\n---\n\nRuns the tests.\n"


def check_json(root, capsys):
    status = main(["check", "--root", str(root), "--json"])
    return status, json.loads(capsys.readouterr().out)


def test_path_term_keeps_its_underscores_in_its_name(tmp_path, capsys):
    make_repo(tmp_path, {"run.md": PATH_RECORD}, {"doc.md": "[[script:scripts/run_tests.sh]]\n"}, CONFIG)
    assert main(["terms", "--root", str(tmp_path)]) == 0
    assert capsys.readouterr().out.startswith("script:scripts/run_tests.sh — ")


def test_path_term_matches_only_its_own_separators(tmp_path, capsys):
    plain = "---\nterm: issue_tracker\n---\n\nTracks issues.\n"
    doc = "Run scripts/run-tests.sh against the issue-tracker.\n"
    make_repo(tmp_path, {"run.md": PATH_RECORD, "plain.md": plain}, {"doc.md": doc}, CONFIG)
    _, result = check_json(tmp_path, capsys)
    orphans = [d["message"] for d in result["diagnostics"] if d["code"] == "W001"]
    assert orphans == ["orphan term 'script:scripts/run_tests.sh' — defined but never used"]
