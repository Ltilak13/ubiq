"""The tracking proof: a records-only change leaves the README and Mermaid views stale, and `ubiq maps --write` refreshes them."""

import json

from test_ubiq import make_repo

from ubiq.cli import main

CONFIG = """\
glossary:
  - {glob: "features/*.md", term_field: name, ns: feature}
  - {glob: "plans/*.md", term_field: name, ns: plan}
docs: ["**/*.md"]
ref_fields: [requires]
maps:
  prerequisites: {select: plan-steps, owner: plan, edges: [requires]}
"""
README = ("# Demo\n\nSteps: [ship](plans/ship.md).\n\n<!-- ubiq:readme:start -->\n<!-- ubiq:readme:end -->\n\n"
          "<!-- ubiq:check record=Feature edges=\"Requires=requires\" complete=true -->\n"
          "| Feature | Requires |\n| --- | --- |\n"
          "| [parser](features/parser.md) | |\n| [reporter](features/reporter.md) | [parser](features/parser.md) |\n"
          "<!-- /ubiq:check -->\n")
PLAN = ("---\nname: ship\nsteps:\n  parse: {requires: []}\n  report: {requires: [parse]}\n  docs: {requires: [parse]}\n"
        "---\n\n# Ship\n\n<!-- ubiq:map preset=prerequisites -->\n<!-- /ubiq:map -->\n")


def feature(name, summary, requires=""):
    return f"---\nname: {name}\nreadme: root\nsummary: {summary}\nrequires: [{requires}]\n---\n"


def run(root, capsys, *argv):
    status = main([*argv, "--root", str(root)])
    return status, capsys.readouterr().out


def warnings(root, capsys):
    main(["check", "--root", str(root), "--json"])
    return sorted((d["code"], d["file"]) for d in json.loads(capsys.readouterr().out)["diagnostics"]
                  if d["severity"] in ("error", "warning"))


def test_a_records_only_change_is_flagged_in_both_views_and_one_command_refreshes_them(tmp_path, capsys):
    make_repo(tmp_path, {}, {"README.md": README, "plans/ship.md": PLAN,
                             "features/parser.md": feature("parser", "Reads the file."),
                             "features/reporter.md": feature("reporter", "Prints findings.", "parser")},
              config=CONFIG)
    assert run(tmp_path, capsys, "maps", "--write")[0] == 0
    assert warnings(tmp_path, capsys) == []
    # The change: a feature summary and a plan prerequisite, in records only.
    (tmp_path / "features/reporter.md").write_text(feature("reporter", "Prints findings with line numbers.", "parser"))
    plan = tmp_path / "plans/ship.md"
    plan.write_text(plan.read_text().replace("docs: {requires: [parse]}", "docs: {requires: [report]}"))
    assert warnings(tmp_path, capsys) == [("E013", "README.md"), ("W016", "plans/ship.md")]
    status, out = run(tmp_path, capsys, "maps")
    assert status == 1 and "+- **reporter**: [Prints findings with line numbers.]" in out
    assert run(tmp_path, capsys, "maps", "--write")[0] == 0
    assert warnings(tmp_path, capsys) == []
    assert "  step_3 --> step_1\n" in plan.read_text()  # report now comes before docs
