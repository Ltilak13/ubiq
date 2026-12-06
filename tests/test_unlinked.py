"""W002: unlinked mentions, once per term per section."""

import json

from test_ubiq import REC_SESSION, make_repo

from ubiq.cli import main

CFG = 'glossary: ["glossary/**/*.md"]\ndocs: ["**/*.md"]\nunlinked_mentions: warn\n'


def w002(tmp_path, capsys):
    status = main(["check", "--root", str(tmp_path), "--json"])
    out = json.loads(capsys.readouterr().out)
    found = [(d["file"], d["line"]) for d in out["diagnostics"] if d["code"] == "W002"]
    assert all(d["severity"] == "warning" for d in out["diagnostics"] if d["code"] == "W002")
    return status, found


def test_first_unlinked_mention_per_section(tmp_path, capsys):
    doc = ("A session starts. Another session follows.\n"  # 1: flagged once
           "\n"
           "## Session notes\n"                            # 3: heading, not flagged
           "\n"
           "Each [session](glossary/s.md) ends; the session is saved.\n"  # 5: linked
           "\n"
           "## Later\n"
           "\n"
           "Close the session.\n"                          # 9: new section, flagged
           "\n"
           "```\nsession in a fence\n```\n"
           "`session` in code.\n")
    make_repo(tmp_path, {"s.md": REC_SESSION}, {"doc.md": doc}, config=CFG)
    status, found = w002(tmp_path, capsys)
    assert status == 0
    assert found == [("doc.md", 1), ("doc.md", 9)]


def test_wiki_links_delimiters_and_ids_count_as_links(tmp_path, capsys):
    recs = {"s.md": "---\nterm: session\nid: S-1\n---\n\nPlay.\n",
            "t.md": "---\nterm: tdd\n---\n\nThe loop.\n"}
    doc = ("A [[session]] and a session.\n\n## Two\n\nRun /tdd: tdd first.\n\n"
           "## Three\n\nS-1 says the session ends.\n")
    cfg = CFG + 'delimiters: ["/"]\nid_patterns: ["\\\\bS-\\\\d+\\\\b"]\n'
    make_repo(tmp_path, recs, {"doc.md": doc}, config=cfg)
    assert w002(tmp_path, capsys) == (0, [])


def test_off_by_default_and_yaml_boolean_off(tmp_path, capsys):
    make_repo(tmp_path, {"s.md": REC_SESSION}, {"doc.md": "A session.\n"},
              config='glossary: ["glossary/**/*.md"]\ndocs: ["**/*.md"]\n')
    assert w002(tmp_path, capsys) == (0, [])
    for value in ("off", "false"):  # bare `off` loads as False in YAML 1.1
        (tmp_path / "ubiq.yaml").write_text(
            f'glossary: ["glossary/**/*.md"]\ndocs: ["**/*.md"]\nunlinked_mentions: {value}\n')
        assert w002(tmp_path, capsys) == (0, [])
    (tmp_path / "ubiq.yaml").write_text(
        'glossary: ["glossary/**/*.md"]\ndocs: ["**/*.md"]\nunlinked_mentions: loud\n')
    status = main(["check", "--root", str(tmp_path), "--json"])
    out = json.loads(capsys.readouterr().out)
    assert status == 1 and out["diagnostics"][0]["code"] == "E008"


def test_skips_excepted_terms_own_record_sidecars_and_history(tmp_path, capsys):
    recs = {"s.md": "---\nterm: session\n---\n\nA session is play.\n",
            "pr.md": "---\nterm: pr\nns: skill\n---\n\nOpen a pull request.\n"}
    docs = {"doc.md": "Open a PR for the session.\n",
            "CHANGELOG.md": "Renamed session.\n"}
    cfg = CFG + 'historical: [CHANGELOG.md]\n'
    make_repo(tmp_path, recs, docs, config=cfg)
    overlays = tmp_path / ".ubiq/overlays"
    overlays.mkdir(parents=True)
    (overlays / "s.md").write_text("---\nsource: glossary/s.md\n---\n\nSession sidecar.\n")
    status, found = w002(tmp_path, capsys)
    assert status == 0 and sorted(found) == [("doc.md", 1), ("doc.md", 1)]

    for excepted in ("[pr]", "['skill:pr']"):
        (tmp_path / "ubiq.yaml").write_text(cfg + f"unlinked_except: {excepted}\n")
        assert w002(tmp_path, capsys) == (0, [("doc.md", 1)])


def test_urls_are_not_mentions_and_external_labels_count_as_links(tmp_path, capsys):
    doc = ("# A\n\nSee https://example.dev/skills-session now.\n"     # bare URL
           "\n# B\n\nSee [the page](https://example.dev/session).\n"  # destination
           "\n# C\n\nSee <https://example.dev/session>.\n"            # autolink
           '\n# D\n\nSee <a href="/session">here</a>.\n'              # HTML tag
           "\n# E\n\nThe [session](https://example.dev/s) page; the session ends.\n"
           "\n# F\n\nA plain session.\n")                             # 23: flagged
    make_repo(tmp_path, {"s.md": REC_SESSION}, {"doc.md": doc}, config=CFG)
    assert w002(tmp_path, capsys) == (0, [("doc.md", 23)])


def test_external_link_label_still_counts_as_use(tmp_path, capsys):
    make_repo(tmp_path, {"s.md": REC_SESSION},
              {"doc.md": "The [session](https://example.dev/s) page.\n"}, config=CFG)
    main(["check", "--root", str(tmp_path), "--json"])
    out = json.loads(capsys.readouterr().out)
    assert [d for d in out["diagnostics"] if d["code"] == "W001"] == []


def test_slug_names_need_their_separator_but_spaced_names_do_not(tmp_path, capsys):
    recs = {"g.md": "---\nterm: grill-me\n---\n\nInterview.\n",
            "t.md": "---\nterm: issue tracker\n---\n\nWhere issues live.\n"}
    doc = ("# A\n\nDon't grill me, just show it.\n"   # ordinary phrase: not a mention
           "\n# B\n\nRun grill_me or grill-me.\n"     # 7: slug forms match
           "\n# C\n\nThe issue-tracker is set.\n")    # 11: spaced name, any separator
    make_repo(tmp_path, recs, {"doc.md": doc}, config=CFG)
    assert w002(tmp_path, capsys) == (0, [("doc.md", 7), ("doc.md", 11)])


def test_one_warning_per_term_when_a_mention_matches_several(tmp_path, capsys):
    recs = {"a.md": "---\nterm: alpha\naliases: [shared]\n---\n\nA.\n",
            "b.md": "---\nterm: beta\nns: other\naliases: [shared]\n---\n\nB.\n"}
    make_repo(tmp_path, recs, {"x.md": "Use shared here, then alpha and beta later.\n"},
              config=CFG)
    assert w002(tmp_path, capsys) == (0, [("x.md", 1)])


def test_angle_bracket_prose_and_other_url_schemes(tmp_path, capsys):
    doc = ("# A\n\nIf x < y and session > z then w.\n"      # 3: prose, flagged
           "\n# B\n\nSee www.example.com/session/x today.\n"
           "\n# C\n\nGet ftp://example.com/session now.\n"
           '\n# D\n\n<img alt="session" src="s.png"> here.\n'
           "\n# E\n\n<details open><summary>x</summary></details>"
           " and <input session disabled>.\n")
    make_repo(tmp_path, {"s.md": REC_SESSION}, {"doc.md": doc}, config=CFG)
    assert w002(tmp_path, capsys) == (0, [("doc.md", 3)])


def test_emails_and_html_comments_are_not_mentions(tmp_path, capsys):
    recs = {"t.md": "---\nterm: issue tracker\n---\n\nWhere issues live.\n"}
    doc = ("# A\n\nEmail <ops@issue-tracker.com> or ops@issue-tracker.io today.\n"
           "\n# B\n\n<!-- the issue tracker\nis here -->\n"
           "\n# C\n\nThe issue tracker.\n")                 # 12: flagged
    make_repo(tmp_path, recs, {"doc.md": doc}, config=CFG)
    assert w002(tmp_path, capsys) == (0, [("doc.md", 12)])


def test_mentions_stay_in_root_but_external_links_are_checked(tmp_path, capsys):
    root = tmp_path / "project"
    root.mkdir()
    make_repo(root, {"s.md": REC_SESSION}, {"doc.md": "A session.\n"}, config=CFG)
    upstream = tmp_path / "upstream"
    upstream.mkdir()
    (upstream / "notes.md").write_text("A session. [[missing]]\n")
    (root / "dependency").symlink_to(upstream, target_is_directory=True)
    # An internal symlink still belongs to this repository.
    (root / "local.md").symlink_to(root / "doc.md")
    main(["check", "--root", str(root), "--json"])
    out = json.loads(capsys.readouterr().out)
    mentions = [d for d in out["diagnostics"] if d["code"] == "W002"]
    assert mentions and all(d["file"] == "doc.md" for d in mentions)
    assert any(d["code"] == "E002" and "missing" in d["message"]
               for d in out["diagnostics"])


def test_path_tokens_are_not_mentions(tmp_path, capsys):
    recs = {"s.md": REC_SESSION, "n.md": "---\nterm: Node.js\n---\n\nA runtime.\n"}
    doc = ("# A\n\nEdit skills/session/SKILL.md now.\n"
           "\n# B\n\nOpen (docs/session.md) or ./session.sh today.\n"
           "\n# C\n\nRead session.yaml, then C:\\work\\session first.\n"
           "\n# D\n\nAt the end of a session.\n"                    # 15: sentence end
           "\n# E\n\nRun Node.js here.\n")                          # 19: whole token
    make_repo(tmp_path, recs, {"doc.md": doc}, config=CFG)
    assert w002(tmp_path, capsys) == (0, [("doc.md", 15), ("doc.md", 19)])


def test_html_code_is_not_a_mention(tmp_path, capsys):
    doc = ("# A\n\nCall <code>session</code> and <CODE class=\"x\">run\nsession</CODE>.\n"
           "\n# B\n\nA <code>x</code> session.\n")                 # 8: outside the tag
    make_repo(tmp_path, {"s.md": REC_SESSION}, {"doc.md": doc}, config=CFG)
    assert w002(tmp_path, capsys) == (0, [("doc.md", 8)])


def test_image_destinations_are_not_mentions(tmp_path, capsys):
    doc = ("# A\n\n![diagram](assets/session.png)\n"
           "\n# B\n\n![diagram][d] and [![badge](https://x.dev/session.svg)](https://x.dev)\n"
           "\n[d]: assets/session.png\n"
           "\n# C\n\n![x](<assets/my session.png> \"t\") ![y](session)\n"
           "\n# D\n\n![a session view](a.png)\n")                  # 17: alt text is prose
    make_repo(tmp_path, {"s.md": REC_SESSION}, {"doc.md": doc}, config=CFG)
    assert w002(tmp_path, capsys) == (0, [("doc.md", 17)])
