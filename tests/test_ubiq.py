import json
from pathlib import Path

import pytest

from ubiq.build import build
from ubiq.check import run_checks
from ubiq.cli import main
from ubiq.config import load_config
from ubiq.index import Index
from ubiq.records import parse_record

ROOT = Path(__file__).resolve().parents[1]


def make_repo(tmp_path: Path, records: dict[str, str], docs: dict[str, str],
              config: str | None = None) -> Path:
    (tmp_path / "glossary").mkdir(exist_ok=True)
    for name, body in records.items():
        (tmp_path / "glossary" / name).write_text(body)
    for name, body in docs.items():
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body)
    (tmp_path / "ubiq.yaml").write_text(config or
        'glossary: ["glossary/**/*.md"]\ndocs: ["**/*.md"]\n')
    return tmp_path


def diags_for(tmp_path, records, docs, id_patterns=(), ref_fields=(), external=()):
    """Run the production pipeline: config, discovery, scan, and checks."""
    config = {"glossary": ["glossary/*.md"], "docs": ["**/*.md"],
              "id_patterns": list(id_patterns), "ref_fields": list(ref_fields),
              "external_id_patterns": list(external)}
    root = make_repo(tmp_path, records, docs, json.dumps(config))
    built = build(root)
    return built.diagnostics + run_checks(built.glossary, built.refs,
                                          built.config.external_id_patterns)


REC_SESSION = "---\nterm: session\n---\n\nA period of play.\n"


def codes(diags):
    return [d.code for d in diags]


def test_parse_record(tmp_path):
    p = tmp_path / "r.md"
    p.write_text("---\nterm: At-Bat\nns: Game\naliases: [ab]\nid: T1\n---\n\nOne attempt.\n")
    t = parse_record(p, index=Index(load_config(p.parent)))
    assert t.term == "at bat" and t.ns == "game" and t.aliases == ["ab"] and t.id == "T1"
    assert t.definition == "One attempt."


def test_clean_repo_passes(tmp_path):
    d = diags_for(tmp_path, {"s.md": REC_SESSION}, {"doc.md": "Start a [[session]] now.\n"})
    assert codes(d) == []


def test_e001_duplicate(tmp_path):
    d = diags_for(tmp_path,
                  {"a.md": REC_SESSION, "b.md": "---\nterm: session\n---\n\nDupe.\n"},
                  {"doc.md": "A [[session]].\n"})
    assert "E001" in codes(d)


def test_e001_alias_collision(tmp_path):
    d = diags_for(tmp_path,
                  {"a.md": REC_SESSION,
                   "b.md": "---\nterm: meeting\naliases: [session]\n---\n\nAlias clash.\n"},
                  {"doc.md": "A [[meeting]] and a [[core:session]].\n"})
    assert "E001" in codes(d)


def test_e002_unresolved(tmp_path):
    d = diags_for(tmp_path, {"s.md": REC_SESSION}, {"doc.md": "See [[inning]].\n"})
    assert "E002" in codes(d)


def test_e003_ambiguous_and_qualified_ok(tmp_path):
    recs = {"a.md": "---\nterm: pitch\nns: game\n---\n\nA throw.\n",
            "b.md": "---\nterm: pitch\nns: sales\n---\n\nA spiel.\n"}
    d = diags_for(tmp_path, recs, {"doc.md": "Make a [[pitch]].\n"})
    assert "E003" in codes(d)
    d = diags_for(tmp_path, recs, {"doc.md": "Make a [[sales:pitch]] about a [[game:pitch]].\n"})
    assert not any(c.startswith("E") for c in codes(d))


def test_e004_unresolved_id(tmp_path):
    d = diags_for(tmp_path,
                  {"s.md": "---\nterm: session\nid: T1\n---\n\nPlay.\n"},
                  {"doc.md": "T1 is real but T9 is not.\n"},
                  id_patterns=[r"\bT\d+\b"])
    assert codes(d).count("E004") == 1


def test_e005_invalid_record(tmp_path):
    d = diags_for(tmp_path,
                  {"s.md": REC_SESSION,
                   "bad.md": "---\nterm: x\nnote: (meta: broken yaml)\n---\n\nOops.\n"},
                  {"doc.md": "A [[session]].\n"})
    assert "E005" in codes(d)


def test_explicit_ref_resolves_by_id(tmp_path):
    d = diags_for(tmp_path,
                  {"s.md": "---\nterm: initiation deficit\nid: T1\n---\n\nStarting costs.\n"},
                  {"doc.md": "See [[T1]] for why.\n"})
    assert codes(d) == []  # resolves by id, and the id ref satisfies the orphan check


def test_w001_orphan(tmp_path):
    d = diags_for(tmp_path,
                  {"s.md": REC_SESSION, "o.md": "---\nterm: dugout\n---\n\nUnused.\n"},
                  {"doc.md": "A [[session]].\n"})
    assert "W001" in codes(d)
    assert all(not x.is_error for x in d)


def test_mention_counts_for_orphan_but_never_errors(tmp_path):
    d = diags_for(tmp_path, {"s.md": REC_SESSION},
                  {"doc.md": "We had a good session yesterday.\n"})
    assert codes(d) == []  # mention satisfies orphan check, no explicit ref needed


def test_code_blocks_ignored(tmp_path):
    doc = "A [[session]].\n\n```\n[[not-a-term]] T99\n```\nAnd `[[also-not]]` inline.\n"
    d = diags_for(tmp_path, {"s.md": REC_SESSION}, {"doc.md": doc},
                  id_patterns=[r"\bT\d+\b"])
    assert codes(d) == []


def test_field_refs_resolve_and_credit_orphans(tmp_path):
    recs = {"t1.md": "---\nterm: initiation deficit\nid: T1\n---\n\nStarting.\n"}
    doc = "---\nid: widget-x\nsolves: [T1]\nserves: [R2]\n---\n\nBody.\n"
    # T1 resolves by id (and clears T1's orphan warning); R2 is E006 without allowlist
    d = diags_for(tmp_path, recs, {"w.md": doc}, ref_fields=["solves", "serves"])
    assert codes(d) == ["E006"] and "R2" in d[0].message
    d = diags_for(tmp_path, recs, {"w.md": doc}, ref_fields=["solves", "serves"],
                  external=[r"R\d"])
    assert codes(d) == []


def test_field_ref_placeholders_skipped(tmp_path):
    recs = {"t1.md": "---\nterm: thing\nid: T1\n---\n\nX.\n"}
    doc = "---\nsolves: [T1, na, —]\nbranch: none\n---\n\nBody.\n"
    d = diags_for(tmp_path, recs, {"w.md": doc}, ref_fields=["solves", "branch"])
    assert codes(d) == []


def test_cli_check_json_and_exit_codes(tmp_path, capsys):
    make_repo(tmp_path, {"s.md": REC_SESSION}, {"doc.md": "A [[session]].\n"})
    assert main(["check", "--root", str(tmp_path), "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["errors"] == 0 and out["terms"] == 1

    (tmp_path / "bad.md").write_text("See [[ghost]].\n")
    assert main(["check", "--root", str(tmp_path)]) == 1


def test_cli_refs(tmp_path, capsys):
    make_repo(tmp_path, {"s.md": REC_SESSION},
              {"doc.md": "A [[session]] and later another session.\n"})
    assert main(["terms", "--refs", "session", "--root", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "explicit" in out and "mention" in out


def test_init_scaffolds_and_passes_check(tmp_path, capsys):
    assert main(["init", "--root", str(tmp_path)]) == 0
    capsys.readouterr()
    assert main(["check", "--root", str(tmp_path)]) == 0
    # refuses to clobber an existing config
    assert main(["init", "--root", str(tmp_path)]) == 1


def test_init_first_check_is_silent_and_init_lists_candidates(tmp_path, capsys):
    (tmp_path / "README.md").write_text("Use `line-item` and `order`.\n")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "a.md").write_text("A `line-item` and `order`.\n")
    assert main(["init", "--root", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "1 candidate term: line-item" in out
    assert main(["check", "--root", str(tmp_path)]) == 0
    assert "W001" not in capsys.readouterr().out


def test_init_says_why_no_candidates(tmp_path, capsys):
    (tmp_path / "README.md").write_text("Use `order`.\n")
    assert main(["init", "--root", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "no candidate terms" in out and "hyphenated" in out


@pytest.mark.repo
def test_dogfood_ubiq_repo_is_clean(repo_check):
    assert repo_check[0] == 0


def test_delimiter_slash_resolves_including_inline_code(tmp_path, capsys):
    make_repo(tmp_path, {"s.md": REC_SESSION},
              {"doc.md": "Run `/session` then /session again.\n"},
              config='glossary: ["glossary/**/*.md"]\ndocs: ["**/*.md"]\ndelimiters: ["/"]\n')
    assert main(["check", "--root", str(tmp_path)]) == 0
    capsys.readouterr()
    assert main(["terms", "--refs", "session", "--root", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "explicit" in out


def test_delimiter_unresolved_is_e002(tmp_path):
    make_repo(tmp_path, {"s.md": REC_SESSION},
              {"doc.md": "Run /ghost now.\n"},
              config='glossary: ["glossary/**/*.md"]\ndocs: ["**/*.md"]\ndelimiters: ["/"]\n')
    assert main(["check", "--root", str(tmp_path)]) == 1


def test_delimiter_skips_html_relative_paths_and_urls(tmp_path):
    make_repo(tmp_path, {"s.md": REC_SESSION},
              {"doc.md": "</picture> [x](./MISSION-FORMAT.md) https://aihero.dev/x\n"
                         "`src/packages/<name>/index.ts`\n"
                         "Real ref: /session\n"},
              config='glossary: ["glossary/**/*.md"]\ndocs: ["**/*.md"]\ndelimiters: ["/"]\n')
    assert main(["check", "--root", str(tmp_path)]) == 0
    cfg = """
glossary: ["glossary/**/*.md"]
docs: ["**/*.md"]
delimiters:
  - pattern: "/"
    except: [clear]
"""
    make_repo(tmp_path, {"s.md": REC_SESSION},
              {"doc.md": "See [x](/skills/engineering/tdd) and /clear and /session.\n"
                         "Also mattpocock/skills is not a ref.\n"},
              config=cfg)
    assert main(["check", "--root", str(tmp_path)]) == 0


def test_glob_ns_without_editing_the_file(tmp_path, capsys):
    rec = "---\nname: tdd\n---\n\nThe loop.\n"
    cfg = """
glossary:
  - glob: "glossary/**/*.md"
    term_field: name
    ns: skill
docs: ["**/*.md"]
"""
    make_repo(tmp_path, {"t.md": rec}, {"doc.md": "Use [[tdd]] here.\n"}, config=cfg)
    assert main(["terms", "--root", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "skill:tdd" in out
    capsys.readouterr()
    assert main(["check", "--root", str(tmp_path)]) == 0


def test_overlay_on_key_yaml_boolean(tmp_path, capsys):
    """`on:` is True in YAML 1.1; the loader must still treat it as the source path."""
    rec = "---\nname: tdd\n---\n\nLoop.\n"
    overlay = "---\non: glossary/t.md\naliases: [tests]\n---\n\nSidecar.\n"
    cfg = """
glossary:
  - glob: "glossary/**/*.md"
    term_field: name
docs: ["**/*.md"]
overlays: [".ubiq/overlays/**/*.md"]
"""
    make_repo(tmp_path, {"t.md": rec}, {"doc.md": "See [[tdd]].\n"}, config=cfg)
    ov = tmp_path / ".ubiq" / "overlays"
    ov.mkdir(parents=True, exist_ok=True)
    (ov / "t.md").write_text(overlay)
    assert main(["terms", "--root", str(tmp_path)]) == 0
    assert "tests" in capsys.readouterr().out


def test_overlay_merges_uses_and_aliases(tmp_path, capsys):
    rec = "---\nname: implement\n---\n\nBuild it.\n"
    overlay = "---\nsource: glossary/i.md\nuses: [tdd]\naliases: [impl]\n---\n\nSidecar.\n"
    tdd = "---\nname: tdd\n---\n\nThe loop.\n"
    cfg = """
glossary:
  - glob: "glossary/**/*.md"
    term_field: name
    ns: skill
docs: ["**/*.md"]
overlays: [".ubiq/overlays/**/*.md"]
ref_fields: [uses]
"""
    make_repo(tmp_path, {"i.md": rec, "t.md": tdd}, {"doc.md": "See [[implement]].\n"},
              config=cfg)
    ov = tmp_path / ".ubiq" / "overlays"
    ov.mkdir(parents=True, exist_ok=True)
    (ov / "implement.md").write_text(overlay)
    assert main(["check", "--root", str(tmp_path)]) == 0
    capsys.readouterr()
    assert main(["terms", "--root", str(tmp_path)]) == 0
    assert "impl" in capsys.readouterr().out
    capsys.readouterr()
    assert main(["terms", "--refs", "tdd", "--root", str(tmp_path)]) == 0
    assert "field" in capsys.readouterr().out


def test_only_known_delimiter_skips_unknown(tmp_path):
    cfg = """
glossary: ["glossary/**/*.md"]
docs: ["**/*.md"]
delimiters:
  - pattern: "/"
    only_known: true
"""
    make_repo(tmp_path, {"s.md": REC_SESSION},
              {"doc.md": "Run /session and /ghost and /tmp.\n"}, config=cfg)
    assert main(["check", "--root", str(tmp_path)]) == 0


def test_only_known_false_still_errors_on_unknown(tmp_path):
    make_repo(tmp_path, {"s.md": REC_SESSION},
              {"doc.md": "Run /ghost now.\n"},
              config='glossary: ["glossary/**/*.md"]\ndocs: ["**/*.md"]\ndelimiters: ["/"]\n')
    assert main(["check", "--root", str(tmp_path)]) == 1


def test_historical_unresolved_does_not_fail(tmp_path, capsys):
    cfg = """
glossary: ["glossary/**/*.md"]
docs: ["README.md"]
historical: ["CHANGELOG.md"]
"""
    make_repo(tmp_path, {"s.md": REC_SESSION},
              {"README.md": "A [[session]].\n",
               "CHANGELOG.md": "Removed [[ghost]] and renamed /old-name.\n"},
              config=cfg)
    assert main(["check", "--root", str(tmp_path)]) == 0
    capsys.readouterr()
    assert main(["terms", "--refs", "session", "--root", str(tmp_path)]) == 0


def test_historical_does_not_hide_live_docs(tmp_path):
    cfg = """
glossary: ["glossary/**/*.md"]
docs: ["README.md"]
historical: ["CHANGELOG.md"]
"""
    make_repo(tmp_path, {"s.md": REC_SESSION},
              {"README.md": "See [[ghost]].\n",
               "CHANGELOG.md": "Removed [[ghost]].\n"},
              config=cfg)
    assert main(["check", "--root", str(tmp_path)]) == 1


def test_catalog_resolves_and_cover(tmp_path):
    rec = "---\nname: tdd\n---\n\nThe loop.\n"
    cfg = """
glossary:
  - glob: "glossary/**/*.md"
    term_field: name
docs: ["**/*.md"]
catalogs:
  - file: "plugin.json"
    items: skills
    term: basename
    cover: ["glossary/**/*.md"]
"""
    make_repo(tmp_path, {"tdd.md": rec}, {"doc.md": "See [[tdd]].\n"}, config=cfg)
    (tmp_path / "plugin.json").write_text(json.dumps({
        "skills": ["./skills/engineering/tdd"]
    }))
    assert main(["check", "--root", str(tmp_path)]) == 0


def test_catalog_unknown_entry_is_e006(tmp_path, capsys):
    rec = "---\nname: tdd\n---\n\nThe loop.\n"
    cfg = """
glossary:
  - glob: "glossary/**/*.md"
    term_field: name
docs: ["**/*.md"]
catalogs:
  - file: "plugin.json"
    items: skills
    term: basename
"""
    make_repo(tmp_path, {"tdd.md": rec}, {"doc.md": "See [[tdd]].\n"}, config=cfg)
    (tmp_path / "plugin.json").write_text(json.dumps({
        "skills": ["./skills/engineering/ghost"]
    }))
    assert main(["check", "--root", str(tmp_path), "--json"]) == 1
    out = json.loads(capsys.readouterr().out)
    assert any(d["code"] == "E006" for d in out["diagnostics"])


def test_catalog_cover_gap_is_e007(tmp_path, capsys):
    rec = "---\nname: tdd\n---\n\nThe loop.\n"
    extra = "---\nname: grilling\n---\n\nGrill.\n"
    cfg = """
glossary:
  - glob: "glossary/**/*.md"
    term_field: name
docs: ["**/*.md"]
catalogs:
  - file: "plugin.json"
    items: skills
    term: basename
    cover: ["glossary/**/*.md"]
"""
    make_repo(tmp_path, {"tdd.md": rec, "g.md": extra},
              {"doc.md": "See [[tdd]] and [[grilling]].\n"}, config=cfg)
    (tmp_path / "plugin.json").write_text(json.dumps({
        "skills": ["./skills/engineering/tdd"]
    }))
    assert main(["check", "--root", str(tmp_path), "--json"]) == 1
    out = json.loads(capsys.readouterr().out)
    assert any(d["code"] == "E007" for d in out["diagnostics"])


def test_terms_format_context(tmp_path, capsys):
    make_repo(tmp_path, {"s.md": REC_SESSION}, {"doc.md": "A [[session]].\n"})
    assert main(["terms", "--format", "context", "--root", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "## Language" in out and "**[[session]]**:" in out and "A period of play." in out


def test_wiki_link_filenames_are_not_unresolved_terms(tmp_path):
    make_repo(tmp_path, {"s.md": REC_SESSION},
              {"doc.md": "See [[GLOSSARY.md]] and [[./MISSION.md]] and [[dir/x.md]].\n"
                         "A [[session]].\n"})
    assert main(["check", "--root", str(tmp_path)]) == 0


def test_wiki_link_filename_that_is_a_term_still_resolves(tmp_path):
    rec = "---\nterm: SKILL.md\n---\n\nThe file.\n"
    make_repo(tmp_path, {"s.md": rec}, {"doc.md": "See [[SKILL.md]].\n"})
    assert main(["check", "--root", str(tmp_path)]) == 0


def test_path_wiki_link_follows_existing_file_into_scan(tmp_path):
    cfg = 'glossary: ["glossary/**/*.md"]\ndocs: ["README.md"]\n'
    make_repo(tmp_path, {"s.md": REC_SESSION},
              {"README.md": "See [[extra.md]].\nA [[session]].\n",
               "extra.md": "See [[ghost]].\n"},
              config=cfg)
    assert main(["check", "--root", str(tmp_path)]) == 1


def test_markdown_relative_link_is_followed(tmp_path):
    cfg = 'glossary: ["glossary/**/*.md"]\ndocs: ["README.md"]\n'
    make_repo(tmp_path, {"s.md": REC_SESSION},
              {"README.md": "See [x](./extra.md).\nA [[session]].\n",
               "extra.md": "See [[ghost]].\n"},
              config=cfg)
    assert main(["check", "--root", str(tmp_path)]) == 1


def test_dangling_path_wiki_link_is_not_an_error(tmp_path):
    cfg = 'glossary: ["glossary/**/*.md"]\ndocs: ["README.md"]\n'
    make_repo(tmp_path, {"s.md": REC_SESSION},
              {"README.md": "See [[MISSION.md]] and a [[session]].\n"},
              config=cfg)
    assert main(["check", "--root", str(tmp_path)]) == 0


def test_markdown_reference_resolves_by_destination_once(tmp_path, capsys):
    make_repo(tmp_path, {"s.md": REC_SESSION + "\n## Definition\n"},
              {"doc.md": "Start [playing](glossary/s.md#definition).\n"})
    assert main(["check", "--root", str(tmp_path)]) == 0
    capsys.readouterr()
    assert main(["terms", "--refs", "session", "--root", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "markdown '[playing](glossary/s.md#definition)'" in out
    assert "1 references" in out


def test_markdown_reference_remains_checked_after_deletion(tmp_path, capsys):
    make_repo(tmp_path, {"s.md": REC_SESSION},
              {"doc.md": "Start [playing](glossary/s.md).\n"})
    (tmp_path / "glossary/s.md").unlink()
    assert main(["check", "--root", str(tmp_path), "--json"]) == 1
    out = json.loads(capsys.readouterr().out)
    assert out["diagnostics"][0]["code"] == "E002"
    assert out["diagnostics"][0]["line"] == 1


def test_markdown_globs_match_zero_or_multiple_directories(tmp_path, capsys):
    cfg = 'glossary: ["glossary/**/*.md"]\ndocs: ["README.md"]\n'
    make_repo(tmp_path, {},
              {"README.md": "[a](glossary/missing.md)\n"
                            "[b](glossary/nested/missing.md)\n"
                            "[c](other/glossary/missing.md)\n"}, config=cfg)
    assert main(["check", "--root", str(tmp_path), "--json"]) == 1
    out = json.loads(capsys.readouterr().out)
    # Line 3 matches no glossary glob, so it is a broken link (W007), not E002.
    assert [(d["code"], d["line"]) for d in out["diagnostics"]] == [
        ("E002", 1), ("E002", 2), ("W007", 3)]


def test_markdown_paths_titles_and_code_exclusions(tmp_path):
    doc = ('[a](<glossary/play (one).md> "Title")\n'
           '[b](glossary/play%20%28one%29.md#definition)\n'
           '[c](glossary/play%20(one).md)\n'
           r'[d](glossary/play%20\(one\).md)' '\n'
           '`[example](glossary/missing.md)`\n'
           '```md\n[fenced](glossary/missing.md)\n```\n'
           '![image](glossary/missing.md)\n'
           '[web](https://example.com/glossary/missing.md)\n'
           '[other](missing.md)\n[anchor](#missing.md)\n')
    make_repo(tmp_path, {"play (one).md": REC_SESSION + "\n## Definition\n"}, {"doc.md": doc})
    built = build(tmp_path)
    assert built.diagnostics == []
    assert [r.line for r in built.refs if r.kind == "markdown"] == [1, 2, 3, 4]
    # A missing file that no glossary rule selects is a broken link, not a record.
    assert [(d.code, d.line) for d in run_checks(built.glossary, built.refs)] == [("W007", 11)]


def test_markdown_reference_requires_a_record_at_destination(tmp_path, capsys):
    make_repo(tmp_path, {"s.md": REC_SESSION, "empty.md": "No definition.\n"},
              {"doc.md": "[details](glossary/empty.md)\n"})
    assert main(["check", "--root", str(tmp_path), "--json"]) == 1
    out = json.loads(capsys.readouterr().out)
    assert any(d["code"] == "E002" for d in out["diagnostics"])


def test_markdown_symlink_to_registered_external_record(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    outside = tmp_path / "outside.md"
    outside.write_text(REC_SESSION)
    make_repo(root, {}, {"doc.md": "[details](glossary/s.md)\n"})
    (root / "glossary/s.md").symlink_to(outside)
    assert main(["check", "--root", str(root)]) == 0


def test_broken_link_in_dependency_prose_is_not_reported(tmp_path, capsys):
    root = tmp_path / "repo"
    root.mkdir()
    outside = tmp_path / "upstream.md"
    outside.write_text("[gone](missing.md)\n")
    cfg = ('glossary: ["glossary/**/*.md"]\ndocs: ["**/*.md"]\n'
           'references: {link: {severity: error}}\n')
    make_repo(root, {}, {"own.md": "[vendored](vendored.md)\n"}, config=cfg)
    (root / "vendored.md").symlink_to(outside)
    assert main(["check", "--root", str(root)]) == 0
    capsys.readouterr()
    (root / "own.md").write_text("[vendored](vendored.md) [gone](missing.md)\n")
    assert main(["check", "--root", str(root), "--json"]) == 1
    out = json.loads(capsys.readouterr().out)
    assert [(d["code"], d["file"].rsplit("/", 1)[-1]) for d in out["diagnostics"]] == [("W007", "own.md")]


def test_markdown_historical_missing_record_does_not_fail(tmp_path):
    cfg = ('glossary: ["glossary/**/*.md"]\ndocs: ["README.md"]\n'
           'historical: ["CHANGELOG.md"]\n')
    make_repo(tmp_path, {},
              {"README.md": "Current docs.\n",
               "CHANGELOG.md": "Removed [old](glossary/old.md).\n"}, config=cfg)
    assert main(["check", "--root", str(tmp_path)]) == 0


def test_qualified_reference_does_not_credit_other_namespace(tmp_path, capsys):
    recs = {"game.md": "---\nterm: session\nns: game\n---\n\nPlay.\n",
            "auth.md": "---\nterm: session\nns: auth\n---\n\nLogin.\n"}
    make_repo(tmp_path, recs, {"doc.md": "[[game:session]]\n[[auth:session]]\n"})
    assert main(["terms", "--refs", "game:session", "--root", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "[[game:session]]" in out and "[[auth:session]]" not in out
    assert "1 references" in out
    (tmp_path / "doc.md").write_text("[[game:session]]\n")
    assert main(["check", "--root", str(tmp_path), "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert [(d["code"], d["message"]) for d in out["diagnostics"]] == [
        ("W001", "orphan term 'auth:session' — defined but never used")]


def test_markdown_destination_selects_namespace(tmp_path, capsys):
    recs = {"game.md": "---\nterm: session\nns: game\n---\n\nPlay.\n",
            "auth.md": "---\nterm: session\nns: auth\n---\n\nLogin.\n"}
    make_repo(tmp_path, recs, {"doc.md": "[session](glossary/game.md)\n"})
    assert main(["check", "--root", str(tmp_path), "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["errors"] == 0
    assert [d["message"] for d in out["diagnostics"]] == [
        "orphan term 'auth:session' — defined but never used"]


def test_field_and_catalog_refs_require_unique_names(tmp_path, capsys):
    recs = {"game.md": "---\nterm: session\nns: game\n---\n\nPlay.\n",
            "auth.md": "---\nterm: session\nns: auth\n---\n\nLogin.\n"}
    cfg = ('glossary: ["glossary/**/*.md"]\ndocs: ["doc.md"]\n'
           'ref_fields: [uses]\ncatalogs:\n'
           '  - file: plugin.json\n    term: name\n    cover: ["glossary/**/*.md"]\n')
    make_repo(tmp_path, recs, {"doc.md": "---\nuses: [session]\n---\n"}, config=cfg)
    (tmp_path / "plugin.json").write_text('{"skills": ["session"]}')
    assert main(["check", "--root", str(tmp_path), "--json"]) == 1
    out = json.loads(capsys.readouterr().out)
    assert [d["code"] for d in out["diagnostics"] if d["severity"] == "error"] == [
        "E007", "E007", "E003", "E003"]
    (tmp_path / "doc.md").write_text("---\nuses: ['game:session']\n---\n")
    (tmp_path / "plugin.json").write_text('{"skills": ["auth:session", "game:session"]}')
    assert main(["check", "--root", str(tmp_path)]) == 0


def test_context_qualifies_ambiguous_terms(tmp_path, capsys):
    recs = {"game.md": "---\nterm: session\nns: game\n---\n\nPlay.\n",
            "auth.md": "---\nterm: session\nns: auth\n---\n\nLogin.\n"}
    make_repo(tmp_path, recs, {})
    assert main(["terms", "--format", "context", "--root", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "[[auth:session]]" in out and "[[game:session]]" in out


def test_unresolved_reference_suggests_within_namespace(tmp_path):
    recs = {"game.md": "---\nterm: session\nns: game\n---\n\nPlay.\n",
            "auth.md": "---\nterm: sessions\nns: auth\n---\n\nLogins.\n"}
    d = diags_for(tmp_path, recs, {"doc.md": "[[game:sesion]]\n"})
    assert "Did you mean [[game:session]]?" in next(x.message for x in d if x.code == "E002")


def test_a_diagnostic_severity_is_the_policy_severity_type():
    from ubiq.check import Diagnostic, at
    from ubiq.kinds import Severity

    diag = Diagnostic("E004", "unresolved id 'X-1'", Path("doc.md"), 3)
    assert diag.severity is Severity.ERROR and diag.is_error
    assert Diagnostic("W001", "orphan", Path("doc.md")).severity is Severity.WARN
    [warned] = at(Severity.WARN, [diag])
    assert warned.severity is Severity.WARN and not warned.is_error
    assert warned.render() == "doc.md:3: E004 (warning) unresolved id 'X-1'"
    assert at(Severity.OFF, [diag]) == [] and at(None, [diag]) == [diag]
