"""W008: a record body restates a configured frontmatter value."""

import json

from test_field_edits import run
from test_ubiq import make_repo

from ubiq.cli import main

CFG = 'glossary: ["glossary/**/*.md"]\ndocs: ["**/*.md"]\nrestated_values: [pct, label, flag, unit, name]\n'


def w008(tmp_path, capsys):
    status = main(["check", "--root", str(tmp_path), "--json"])
    out = json.loads(capsys.readouterr().out)
    return status, [(d["file"], d["line"], d["severity"]) for d in out["diagnostics"]
                    if d["code"] == "W008"]


def test_reports_each_restated_field_once_outside_code_and_links(tmp_path, capsys):
    record = ("---\nterm: discount\npct: 10\nlabel: Spring Sale\nflag: true\nunit: x\n"
              "name: discount\nother: 42\n---\n\n"
              "```\npct is 10 here\n```\n"          # 12: fenced, ignored
              "Inline `10` and [10](https://e.dev/10) are code and links.\n"  # 14
              "Prices drop 100 or 10.5 units on 2026-10-01 at 10:30 for 10,000 users "
              "(ISSUE-10, 1/10); 42 is unconfigured.\n"                      # 15: numbers
              "The discount is true at x.\n"        # 16: boolean, short value, term
              "It takes 10% off.\n"                  # 17: flagged
              "Again 10%. The spring\n"             # 18: wrapped label flagged, pct once
              "sale ends.\n")
    make_repo(tmp_path, {"d.md": record}, {}, config=CFG)
    status, found = w008(tmp_path, capsys)
    assert status == 0
    assert found == [("glossary/d.md", 17, "warning"), ("glossary/d.md", 18, "warning")]


def test_off_by_default(tmp_path, capsys):
    record = "---\nterm: discount\npct: 10\n---\n\nIt takes 10% off.\n"
    make_repo(tmp_path, {"d.md": record}, {})
    assert w008(tmp_path, capsys) == (0, [])


def test_rejects_invalid_setting(tmp_path, capsys):
    make_repo(tmp_path, {}, {}, config=CFG.replace("[pct, label, flag, unit, name]", "pct: 1"))
    status = main(["check", "--root", str(tmp_path), "--json"])
    out = json.loads(capsys.readouterr().out)
    assert status == 1 and out["diagnostics"][0]["code"] == "E008"


SYNC_CFG = 'glossary: ["glossary/**/*.md"]\ndocs: ["**/*.md"]\nrestated_values: [pct, label, other]\n'


def sync(tmp_path, *flags):
    return run("sync", "--root", str(tmp_path), *flags)


def sync_repo(tmp_path, record, config=SYNC_CFG):
    make_repo(tmp_path, {"d.md": record}, {}, config=config)
    return tmp_path / "glossary" / "d.md"


def test_sync_links_every_restatement_and_check_is_clean(tmp_path, capsys):
    path = sync_repo(tmp_path, "---\nterm: discount\npct: 10\nlabel: Spring Sale\n---\n\n"
                               "Save 10% on orders. Again 10%,\nand the spring\nsale ends.\n")
    before = path.read_text()
    status, out, _ = sync(tmp_path)
    assert status == 1 and path.read_text() == before  # a dry run prints the diff only
    assert "+Save [10](#pct)% on orders. Again [10](#pct)%," in out
    assert sync(tmp_path, "--write")[0] == 0
    assert "Save [10](#pct)% on orders. Again [10](#pct)%,\n" in path.read_text()
    assert "[Spring Sale](#label) ends." in path.read_text()
    assert sync(tmp_path)[0] == 0  # a second run changes nothing
    after = path.read_text()
    assert sync(tmp_path, "--write")[0] == 0 and path.read_text() == after
    capsys.readouterr()
    status = main(["check", "--root", str(tmp_path), "--json"])
    codes = {d["code"] for d in json.loads(capsys.readouterr().out)["diagnostics"]}
    assert status == 0 and not codes & {"W008", "E013"}


def test_sync_leaves_code_links_and_comments_alone(tmp_path):
    path = sync_repo(tmp_path, "---\nterm: discount\npct: 10\n---\n\n"
                               "Inline `10%`, [10 off](https://e.dev), <!-- 10% -->\n\n```\n10%\n```\n")
    before = path.read_text()
    assert sync(tmp_path, "--write")[0] == 0 and path.read_text() == before


def test_sync_does_nothing_unless_restated_values_is_configured(tmp_path):
    path = sync_repo(tmp_path, "---\nterm: discount\npct: 10\n---\n\nSave 10%.\n", config=SYNC_CFG.split("restated")[0] + "\n")
    before = path.read_text()
    assert sync(tmp_path, "--write")[0] == 0 and path.read_text() == before


def test_sync_reports_a_value_that_two_fields_share_and_writes_nothing(tmp_path):
    path = sync_repo(tmp_path, "---\nterm: discount\npct: 10\nother: 10\nlabel: Spring Sale\n---\n\n"
                               "Save 10% in the spring sale.\n")
    before = path.read_text()
    status, _, err = sync(tmp_path, "--write")
    assert status == 2 and "pct" in err and "other" in err and "nothing written" in err
    assert path.read_text() == before


def test_sync_applies_a_restatement_beside_a_stale_field_link_label(tmp_path):
    path = sync_repo(tmp_path, "---\nterm: discount\npct: 10\nlabel: Spring Sale\n---\n\n"
                               "A [12](#pct) stale label, and spring sale is on; save 10%.\n")
    assert sync(tmp_path, "--write")[0] == 0
    assert path.read_text().endswith("A [10](#pct) stale label, and [Spring Sale](#label) is on; "
                                     "save [10](#pct)%.\n")
