"""Glossary rules that take a record's name from its file name (`term_from: stem`)."""

import json

from ubiq.cli import main


def check_json(root, capsys):
    status = main(["check", "--root", str(root), "--json"])
    return status, json.loads(capsys.readouterr().out)


def write(root, config, files):
    for name, body in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(body)
    (root / "ubiq.yaml").write_text(config)


COMMANDS = ('glossary:\n  - glob: "commands/*.md"\n    term_from: stem\n    ns: command\n'
            'docs: [README.md]\n')


def test_stem_names_a_record_without_a_name_field(tmp_path, capsys):
    write(tmp_path, COMMANDS, {
        "README.md": "Run [[web3-audit]] first.\n",
        "commands/web3-audit.md": "Audit the contracts.\n",
    })
    status, result = check_json(tmp_path, capsys)
    assert status == 0 and result["terms"] == 1 and result["errors"] == 0


def test_stem_record_takes_the_rule_namespace(tmp_path, capsys):
    write(tmp_path, COMMANDS, {
        "README.md": "Run [[command:web3-audit]] first.\n",
        "commands/web3-audit.md": "Audit the contracts.\n",
    })
    status, result = check_json(tmp_path, capsys)
    assert status == 0 and result["terms"] == 1


def test_term_from_with_term_field_is_e008_naming_the_rule(tmp_path, capsys):
    write(tmp_path, 'glossary:\n  - glob: "commands/*.md"\n    term_from: stem\n'
                    '    term_field: name\ndocs: [README.md]\n',
          {"README.md": "Ordinary.\n", "commands/web3-audit.md": "x\n"})
    status, result = check_json(tmp_path, capsys)
    diag = result["diagnostics"][0]
    assert status == 1 and diag["code"] == "E008"
    assert "glossary[0]" in diag["message"] and "commands/*.md" in diag["message"]


def test_unknown_term_from_value_is_e008(tmp_path, capsys):
    for value in ("file", "3", "[stem]"):
        write(tmp_path, f'glossary:\n  - glob: "commands/*.md"\n    term_from: {value}\n'
                        'docs: [README.md]\n',
              {"README.md": "Ordinary.\n", "commands/web3-audit.md": "x\n"})
        status, result = check_json(tmp_path, capsys)
        diag = result["diagnostics"][0]
        assert status == 1 and diag["code"] == "E008" and "term_from" in diag["message"], value


def test_frontmatter_aliases_and_overlay_aliases_apply_to_stem_records(tmp_path, capsys):
    write(tmp_path, COMMANDS, {
        "README.md": "Use [[audit]] and [[ship]].\n",
        "commands/web3-audit.md": "---\naliases: [audit]\nid: AUD-1\n---\nAudit.\n",
        ".ubiq/overlays/web3-audit.md": "---\nsource: commands/web3-audit.md\naliases: [ship]\n---\n",
    })
    status, result = check_json(tmp_path, capsys)
    assert status == 0 and result["terms"] == 1 and result["errors"] == 0


def test_ref_fields_in_stem_record_frontmatter_are_checked(tmp_path, capsys):
    config = ('glossary:\n  - {glob: "commands/*.md", term_from: stem, ns: command}\n'
              'docs: [README.md, "commands/*.md"]\nref_fields: [requires]\n')
    write(tmp_path, config, {
        "README.md": "Ordinary.\n",
        "commands/web3-audit.md": "Audit.\n",
        "commands/deploy.md": "---\nrequires: [ghost]\n---\nDeploy.\n",
    })
    status, result = check_json(tmp_path, capsys)
    assert status == 1 and result["diagnostics"][0]["code"] == "E006"
    (tmp_path / "commands/deploy.md").write_text("---\nrequires: [web3-audit]\n---\nDeploy.\n")
    status, result = check_json(tmp_path, capsys)
    assert status == 0 and result["terms"] == 2


def test_colliding_stems_in_one_namespace_are_e001(tmp_path, capsys):
    write(tmp_path, 'glossary:\n  - glob: "commands/**/*.md"\n    term_from: stem\n'
                    '    ns: command\ndocs: [README.md]\n', {
        "README.md": "Ordinary.\n",
        "commands/web3-audit.md": "x\n",
        "commands/nested/web3-audit.md": "y\n",
    })
    status, result = check_json(tmp_path, capsys)
    assert status == 1
    assert "E001" in [d["code"] for d in result["diagnostics"]]


def test_same_stem_in_different_namespaces_does_not_collide(tmp_path, capsys):
    write(tmp_path, 'glossary:\n  - {glob: "commands/*.md", term_from: stem, ns: command}\n'
                    '  - {glob: "skills/*.md", term_from: stem, ns: skill}\n'
                    'docs: [README.md]\n', {
        "README.md": "Ordinary.\n",
        "commands/web3-audit.md": "x\n",
        "skills/web3-audit.md": "y\n",
    })
    status, result = check_json(tmp_path, capsys)
    assert status == 0 and result["terms"] == 2


def test_stem_rule_and_plain_rule_on_one_file_conflict_as_e008(tmp_path, capsys):
    write(tmp_path, 'glossary:\n  - {glob: "commands/*.md", term_from: stem}\n'
                    '  - {glob: "commands/**/*.md"}\ndocs: [README.md]\n', {
        "README.md": "Ordinary.\n",
        "commands/web3-audit.md": "---\nterm: audit\n---\nx\n",
    })
    status, result = check_json(tmp_path, capsys)
    diag = result["diagnostics"][0]
    assert status == 1 and diag["code"] == "E008"
    assert "glossary[0]" in diag["message"] and "glossary[1]" in diag["message"]
