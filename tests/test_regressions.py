"""Regressions: YAML scalar typing, delimiter false positives, resolve and scan cost."""

import time
from pathlib import Path

from test_ubiq import make_repo

from ubiq.build import build
from ubiq.check import run_checks
from ubiq.cli import main
from ubiq.config import load_config
from ubiq.scan import scan_file


def test_record_scalars_stay_text(tmp_path, capsys):
    """YAML 1.1 would read `No` as False, `007` as 7, and `1.10` as 1.1."""
    recs = {
        "no.md": "---\nterm: No\naliases: [off]\n---\n\nA refusal.\n",
        "agent.md": "---\nterm: agent\nid: 007\n---\n\nSecret.\n",
        "release.md": "---\nterm: release\nid: 1.10\n---\n\nVersion.\n",
    }
    doc = ("---\nuses: [007, 1.10]\n---\n\n"
           "See [the refusal](glossary/no.md), [[off]], and [[agent]].\n")
    cfg = 'glossary: ["glossary/**/*.md"]\ndocs: ["doc.md"]\nref_fields: [uses]\n'
    make_repo(tmp_path, recs, {"doc.md": doc}, config=cfg)
    assert main(["check", "--root", str(tmp_path)]) == 0
    capsys.readouterr()
    assert main(["terms", "--root", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "core:no" in out and "[007]" in out and "[1.10]" in out


def test_catalog_yaml_scalars_stay_text(tmp_path):
    recs = {"agent.md": "---\nterm: agent\nid: 007\n---\n\nSecret.\n"}
    cfg = ('glossary: ["glossary/**/*.md"]\ndocs: []\ncatalogs:\n'
           '  - file: inventory.yaml\n    term: literal\n    cover: ["glossary/**/*.md"]\n')
    make_repo(tmp_path, recs, {}, config=cfg)
    (tmp_path / "inventory.yaml").write_text("skills: [007]\n")
    assert main(["check", "--root", str(tmp_path)]) == 0


def test_a_delimiter_skips_link_destinations_and_html_attributes(tmp_path, capsys):
    recs = {"tdd.md": "---\nterm: tdd\n---\n\nThe loop.\n"}
    doc = ("Run /tdd first, or [run /tdd](./other.md).\n\n"
           "See the [setup guide](/setup.md), ![logo](/logo.png), and\n"
           '<a href="/install">install</a> or <img\n  src="/hero">.\n')
    cfg = 'glossary: ["glossary/**/*.md"]\ndocs: ["doc.md"]\ndelimiters: ["/"]\n'
    make_repo(tmp_path, recs, {"doc.md": doc, "other.md": "Other.\n"}, config=cfg)
    assert main(["check", "--root", str(tmp_path)]) == 0
    capsys.readouterr()
    assert main(["terms", "--refs", "tdd", "--kind", "explicit", "--root", str(tmp_path)]) == 0
    assert capsys.readouterr().out.count("explicit '/tdd'") == 2

    (tmp_path / "doc.md").write_text("Run /ghost, then read [setup](/setup.md).\n")
    assert main(["check", "--root", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "/ghost" in out and "/setup" not in out


def test_checks_resolve_paths_once_not_per_term(tmp_path):
    """Markdown links used to call Path.resolve() for every term, per reference."""
    recs = {f"t{i}.md": f"---\nterm: t{i}\n---\n\nTerm {i}.\n" for i in range(40)}
    links = "\n".join(f"[t{i % 40}](glossary/t{i % 40}.md)" for i in range(200))
    make_repo(tmp_path, recs, {"doc.md": links + "\n"},
              config='glossary: ["glossary/**/*.md"]\ndocs: ["doc.md"]\n')
    built = build(tmp_path)
    glossary, refs = built.glossary, built.refs
    assert len([r for r in refs if r.kind == "markdown"]) == 200

    calls = 0
    original = Path.resolve

    def counting(self, *args, **kwargs):
        nonlocal calls
        calls += 1
        return original(self, *args, **kwargs)

    Path.resolve = counting
    try:
        diags = run_checks(glossary, refs, built.config.external_id_patterns)
    finally:
        Path.resolve = original
    assert not [d for d in diags if d.is_error]
    assert calls < 20, calls  # was 16,000+ (200 refs x 40 terms x 2 passes)


def test_a_delimiter_skips_bare_url_paths_and_queries(tmp_path, capsys):
    recs = {"tdd.md": "---\nterm: tdd\n---\n\nThe loop.\n"}
    doc = ("Run /tdd, then open https://example.com/?next=/nope or"
           " www.example.com/a/ghost and <https://x.dev/?to=/gone>.\n")
    cfg = 'glossary: ["glossary/**/*.md"]\ndocs: ["doc.md"]\ndelimiters: ["/"]\n'
    make_repo(tmp_path, recs, {"doc.md": doc}, config=cfg)
    assert main(["check", "--root", str(tmp_path)]) == 0
    capsys.readouterr()
    assert main(["terms", "--refs", "tdd", "--kind", "explicit", "--root", str(tmp_path)]) == 0
    assert capsys.readouterr().out.count("explicit '/tdd'") == 1


def test_address_scan_stays_linear_on_dotted_runs():
    from ubiq.markdown import URL_RE
    start = time.perf_counter()
    assert not list(URL_RE.finditer("a." * 20000))
    assert time.perf_counter() - start < 1  # quadratic backtracking took ~4s
    # A version pin is not an email: `tdd@2.0` still mentions `tdd`.
    assert [m.group() for m in URL_RE.finditer("mail a.b+c@x.io, pin react@18.3.1")] == [
        "a.b+c@x.io"]


def test_version_pins_still_count_as_use(tmp_path, capsys):
    recs = {"tdd.md": "---\nterm: tdd\n---\n\nThe loop.\n"}
    make_repo(tmp_path, recs, {"doc.md": "Install tdd@2.0 or tdd@v1.x now.\n"})
    main(["check", "--root", str(tmp_path)])
    assert "W001" not in capsys.readouterr().out


def test_comments_hide_mentions_but_not_delimiters(tmp_path, capsys):
    recs = {"tdd.md": "---\nterm: tdd\n---\n\nThe loop.\n"}
    doc = ("<!-- tdd, then /ghost -->\n\nUse `<!--` and `https://x/?n=/gone` in code;"
           " tdd here.\n")
    cfg = ('glossary: ["glossary/**/*.md"]\ndocs: ["doc.md"]\ndelimiters: ["/"]\n'
           'unlinked_mentions: warn\n')
    make_repo(tmp_path, recs, {"doc.md": doc}, config=cfg)
    assert main(["check", "--root", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "unresolved reference /ghost" in out and "/gone" not in out
    assert [line for line in out.splitlines() if "W002" in line] == [
        line for line in out.splitlines() if "doc.md:3: W002" in line]


def test_url_in_code_stops_at_the_closing_backtick(tmp_path, capsys):
    recs = {"tdd.md": "---\nterm: tdd\n---\n\nThe loop.\n"}
    cfg = ('glossary: ["glossary/**/*.md"]\ndocs: ["doc.md"]\ndelimiters: ["/"]\n'
           'unlinked_mentions: warn\n')
    make_repo(tmp_path, recs, {"doc.md": "Run `https://x.io`tdd and `www.x.io`/ghost.\n"},
              config=cfg)
    assert main(["check", "--root", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "unlinked mention 'tdd'" in out and "unresolved reference /ghost" in out


def test_span_lookups_handle_overlap_and_lines():
    from ubiq.markdown import Document, covers
    inside = covers([(10, 20), (0, 100), (200, 210), (210, 215), (300, 300)])
    assert [p for p in (0, 50, 99, 100, 150, 205, 212, 215, 300) if inside(p)] == [
        0, 50, 99, 205, 212]
    line_of = Document("a\nb\n\nc").line
    assert [line_of(p) for p in (0, 1, 2, 4, 5)] == [1, 1, 2, 3, 4]


def test_long_docs_scan_in_linear_time(tmp_path):
    """Scan time grows linearly with document length; per-mention span scans made it quadratic.

    The test compares two sizes instead of timing one against a fixed limit, so a slow or
    busy runner slows both measurements alike rather than failing the test.
    """
    recs = {f"t{i}.md": f"---\nterm: term-{i}\n---\n\nTerm {i}.\n" for i in range(50)}

    def corpus(lines):
        root = tmp_path / str(lines)
        root.mkdir()
        doc = "".join(f"Line {n} uses term-{n % 50} and [a link](https://x.io/{n}).\n"
                      for n in range(lines))
        return make_repo(root, recs, {"doc.md": doc},
                         config='glossary: ["glossary/**/*.md"]\ndocs: ["doc.md"]\n')

    small, large = corpus(2000), corpus(8000)
    times: dict[Path, list[float]] = {small: [], large: []}
    for _ in range(3):  # interleave the sizes and keep each one's fastest run
        for root in (small, large):
            start = time.perf_counter()
            refs = build(root).refs
            times[root].append(time.perf_counter() - start)
    assert len([r for r in refs if r.kind == "mention"]) == 8000
    # Four times the lines: a linear scan takes about 4x as long, a quadratic one about 16x.
    assert min(times[large]) < 8 * min(times[small])


def test_id_patterns_skip_link_destinations_and_urls(tmp_path, capsys):
    recs = {"s.md": "---\nterm: session\nid: UB-1\n---\n\nA period.\n"}
    doc = ("UB-1 is fine; see [the ticket](https://t.io/UB-98), https://t.io/UB-99,\n"
           '<a href="/UB-97">x</a>, and [UB-96](https://t.io/x) in a label.\n')
    cfg = 'glossary: ["glossary/**/*.md"]\ndocs: ["doc.md"]\nid_patterns: ["\\\\bUB-\\\\d+\\\\b"]\n'
    make_repo(tmp_path, recs, {"doc.md": doc}, config=cfg)
    assert main(["check", "--root", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert [line.split("unresolved id ")[1][:7] for line in out.splitlines()
            if "E004" in line] == ["'UB-96'"]


def test_empty_ns_reads_as_default(tmp_path):
    recs = {"s.md": "---\nterm: session\nns:\n---\n\nA period.\n"}
    make_repo(tmp_path, recs, {"doc.md": "A [[core:session]].\n"})
    assert main(["check", "--root", str(tmp_path)]) == 0  # was namespace 'none'


def test_non_string_or_blank_names_are_invalid_records(tmp_path, capsys):
    recs = {"list.md": "---\nterm: [a, b]\n---\n\nTwo.\n",
            "blank.md": "---\nterm: '  '\n---\n\nNone.\n",
            "alias.md": "---\nterm: ok\naliases: [~]\n---\n\nNull alias.\n",
            "src.md": "---\nterm: src\n---\n\nSource.\n"}
    make_repo(tmp_path, recs, {"doc.md": "ok\n", ".ubiq/overlays/src.md":
                               "---\nsource: glossary/src.md\nterm: [x]\n---\n"})
    assert main(["check", "--root", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert out.count("E005") == 4, out
    assert "term: expected a nonempty string" in out
    assert "aliases: expected a nonempty string" in out
    assert "overlay term: expected a nonempty string" in out


def test_init_creates_a_missing_root(tmp_path, capsys):
    root = tmp_path / "new" / "repo"
    assert main(["init", "--root", str(root)]) == 0
    assert (root / "ubiq.yaml").is_file()
    assert main(["check", "--root", str(root)]) == 0


QUALIFIED_CFG = """
glossary:
  - glob: "glossary/skill-*.md"
    term_field: name
    ns: skill
  - glob: "glossary/part-*.md"
    term_field: name
    ns: part
docs: ["doc.md"]
delimiters: ["/"]
"""
QUALIFIED_RECS = {
    "skill-tdd.md": "---\nname: tdd\n---\n\nThe loop.\n",
    "skill-part.md": "---\nname: part\n---\n\nA skill that shares a name with a namespace.\n",
    "part-foo.md": "---\nname: foo\n---\n\nA part.\n",
}


def delimiter_refs(root):
    refs = scan_file(root / "doc.md", build(root).glossary, load_config(root))
    return [(r.ns, r.name) for r in refs if r.policy.name == "delimiter"]


def test_qualified_delimiter_resolves_within_its_namespace(tmp_path):
    make_repo(tmp_path, QUALIFIED_RECS, {"doc.md": "Run /skill:tdd then /part:foo.\n"},
              config=QUALIFIED_CFG)
    assert main(["check", "--root", str(tmp_path)]) == 0
    assert delimiter_refs(tmp_path) == [("skill", "tdd"), ("part", "foo")]


def test_qualified_delimiter_does_not_fall_back_to_a_same_named_term(tmp_path, capsys):
    # `part` names a skill here, so `/part:...` must not resolve to it.
    make_repo(tmp_path, QUALIFIED_RECS, {"doc.md": "Run /part:missing.\n"},
              config=QUALIFIED_CFG)
    assert main(["check", "--root", str(tmp_path)]) == 1
    assert "/part:missing" in capsys.readouterr().out
    (tmp_path / "doc.md").write_text("Run /part:tdd.\n")
    assert main(["check", "--root", str(tmp_path)]) == 1


def test_unqualified_delimiter_is_unchanged(tmp_path):
    make_repo(tmp_path, QUALIFIED_RECS, {"doc.md": "Run /tdd and /part.\n"},
              config=QUALIFIED_CFG)
    assert main(["check", "--root", str(tmp_path)]) == 0
    assert delimiter_refs(tmp_path) == [(None, "tdd"), (None, "part")]


def test_colon_after_an_unknown_namespace_keeps_the_old_reading(tmp_path, capsys):
    make_repo(tmp_path, QUALIFIED_RECS, {"doc.md": "Run /ghost:tdd.\n"},
              config=QUALIFIED_CFG)
    assert main(["check", "--root", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "/ghost" in out and "ghost:tdd" not in out
    # `tdd` is a term, not a namespace: `/tdd:x` still means the term `tdd`.
    (tmp_path / "doc.md").write_text("Run /tdd:x.\n")
    assert main(["check", "--root", str(tmp_path)]) == 0


def test_only_known_checks_the_qualified_name(tmp_path):
    cfg = QUALIFIED_CFG.replace('delimiters: ["/"]',
                                'delimiters:\n  - pattern: "/"\n    only_known: true')
    make_repo(tmp_path, QUALIFIED_RECS, {"doc.md": "Run /skill:tdd and /part:tdd.\n"},
              config=cfg)
    assert main(["check", "--root", str(tmp_path)]) == 0
    assert delimiter_refs(tmp_path) == [("skill", "tdd")]


def test_except_applies_to_the_name_of_a_qualified_delimiter(tmp_path):
    cfg = QUALIFIED_CFG.replace('delimiters: ["/"]',
                                'delimiters:\n  - pattern: "/"\n    except: [tdd]')
    make_repo(tmp_path, QUALIFIED_RECS, {"doc.md": "Run /skill:tdd.\n"}, config=cfg)
    assert main(["check", "--root", str(tmp_path)]) == 0


SHARED_NAME_RECS = {**QUALIFIED_RECS, "part-tdd.md": "---\nname: tdd\n---\n\nA part named like a skill.\n"}
DEFAULT_NS_CFG = QUALIFIED_CFG.replace('delimiters: ["/"]',
                                       'delimiters:\n  - pattern: "/"\n    ns: skill')


def test_delimiter_ns_names_the_namespace_of_an_unqualified_ref(tmp_path, capsys):
    make_repo(tmp_path, SHARED_NAME_RECS, {"doc.md": "Run /tdd.\n"}, config=QUALIFIED_CFG)
    assert main(["check", "--root", str(tmp_path)]) == 1
    assert "E003" in capsys.readouterr().out
    (tmp_path / "ubiq.yaml").write_text(DEFAULT_NS_CFG)
    assert main(["check", "--root", str(tmp_path)]) == 0
    assert delimiter_refs(tmp_path) == [("skill", "tdd")]


def test_qualified_ref_overrides_the_delimiter_ns(tmp_path):
    make_repo(tmp_path, SHARED_NAME_RECS, {"doc.md": "Run /part:tdd and /part:foo.\n"},
              config=DEFAULT_NS_CFG)
    assert main(["check", "--root", str(tmp_path)]) == 0
    assert delimiter_refs(tmp_path) == [("part", "tdd"), ("part", "foo")]


def test_unqualified_ref_outside_the_delimiter_ns_is_unresolved(tmp_path, capsys):
    make_repo(tmp_path, SHARED_NAME_RECS, {"doc.md": "Run /foo.\n"}, config=DEFAULT_NS_CFG)
    assert main(["check", "--root", str(tmp_path)]) == 1
    assert "/foo" in capsys.readouterr().out
    known = DEFAULT_NS_CFG.replace('"/"\n    ns: skill', '"/"\n    ns: skill\n    only_known: true')
    (tmp_path / "ubiq.yaml").write_text(known)
    assert main(["check", "--root", str(tmp_path)]) == 0
    assert delimiter_refs(tmp_path) == []


def test_a_qualified_ref_under_two_delimiters_counts_once(tmp_path):
    # Two delimiters with one pattern both match `/skill:tdd`; it must not repeat.
    cfg = QUALIFIED_CFG.replace('delimiters: ["/"]', 'delimiters:\n'
                                '  - {pattern: "/", ns: skill, only_known: true}\n'
                                '  - {pattern: "/", ns: part, only_known: true}')
    make_repo(tmp_path, SHARED_NAME_RECS, {"doc.md": "Run /skill:tdd.\n"}, config=cfg)
    assert main(["check", "--root", str(tmp_path)]) == 0
    assert delimiter_refs(tmp_path) == [("skill", "tdd")]


def test_delimiter_ns_must_be_a_string(tmp_path, capsys):
    # A list is an ordered `ns`; each entry must still be a nonempty string.
    for bad in ("{skill: 1}", "[skill, 3]", "[]", '[""]'):
        cfg = DEFAULT_NS_CFG.replace('"/"\n    ns: skill', f'"/"\n    ns: {bad}')
        make_repo(tmp_path, SHARED_NAME_RECS, {"doc.md": "Run /tdd.\n"}, config=cfg)
        assert main(["check", "--root", str(tmp_path)]) != 0
        assert "delimiters[0].ns" in capsys.readouterr().out


def test_delimiter_ns_naming_no_namespace_is_reported(tmp_path, capsys):
    # A typo here would silently drop every slash ref under `only_known: true`.
    cfg = DEFAULT_NS_CFG.replace('"/"\n    ns: skill', '"/"\n    ns: skils\n    only_known: true')
    make_repo(tmp_path, SHARED_NAME_RECS, {"doc.md": "Run /tdd.\n"}, config=cfg)
    assert main(["check", "--root", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "E008" in out and "delimiters[0].ns" in out and "'skils'" in out
    (tmp_path / "ubiq.yaml").write_text(DEFAULT_NS_CFG)
    assert main(["check", "--root", str(tmp_path)]) == 0
    assert "delimiters[0].ns" not in capsys.readouterr().out
    listed = DEFAULT_NS_CFG.replace('"/"\n    ns: skill', '"/"\n    ns: [skill, skils]')
    (tmp_path / "ubiq.yaml").write_text(listed)
    assert main(["check", "--root", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "delimiters[0].ns: 'skils'" in out and "'skill' names" not in out


def test_an_ordered_delimiter_ns_resolves_in_the_first_namespace_that_has_the_name(tmp_path):
    make_repo(tmp_path, SHARED_NAME_RECS, {"doc.md": "Run /tdd and /foo.\n"},
              config=DEFAULT_NS_CFG.replace("\"/\"\n    ns: skill", "\"/\"\n    ns: [part, skill]"))
    assert main(["check", "--root", str(tmp_path)]) == 0
    assert delimiter_refs(tmp_path) == [("part", "tdd"), ("part", "foo")]
    (tmp_path / "ubiq.yaml").write_text(DEFAULT_NS_CFG.replace("\"/\"\n    ns: skill", "\"/\"\n    ns: [skill, part]"))
    assert main(["check", "--root", str(tmp_path)]) == 0
    assert delimiter_refs(tmp_path) == [("skill", "tdd"), ("part", "foo")]
