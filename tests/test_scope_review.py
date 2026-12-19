"""ubiq terms --candidates --scope: owners, similar terms, and overlapping text for each candidate."""

import json

from test_graph import CFG as SKILLS
from test_graph import skill
from test_ubiq import make_repo

from ubiq.cli import main

CFG = SKILLS.replace('docs: ["skills/**/*.md"]', 'docs: ["**/*.md"]')
STEP = ("When triage is finished, label the issue `ready-for-agent`, assign it to the next free "
        "agent, and post the summary comment on the issue.")


def review(tmp_path, capsys, *extra):
    status = main(["terms", "--candidates", "--scope", "--root", str(tmp_path), "--json", *extra])
    return status, json.loads(capsys.readouterr().out)


def repo(tmp_path, records=None, docs=None):
    make_repo(tmp_path, {}, {
        "skills/a/SKILL.md": skill("a", STEP),
        "skills/b/SKILL.md": skill("b", STEP),
        "notes.md": "Mention `ready-for-agent` here.\n",
        **(docs or {}),
    }, config=CFG)
    return tmp_path


def test_each_candidate_lists_uses_owners_and_the_repeated_text(tmp_path, capsys):
    repo(tmp_path)
    status, out = review(tmp_path, capsys)
    assert status == 0 and out["count"] == 1
    [c] = out["candidates"]
    assert c["name"] == "ready-for-agent"
    assert c["locations"] == [{"file": "notes.md", "line": 1, "owner": None},
                              {"file": "skills/a/SKILL.md", "line": 5, "owner": "skill:a"},
                              {"file": "skills/b/SKILL.md", "line": 5, "owner": "skill:b"}]
    assert c["overlap"]["status"] == "found"
    [cluster] = c["overlap"]["clusters"]
    assert cluster["records"] == ["skill:a", "skill:b"]
    assert [(b["file"], b["line"]) for b in cluster["blocks"]] == [("skills/a/SKILL.md", 5),
                                                                  ("skills/b/SKILL.md", 5)]
    assert cluster["blocks"][0]["text"] == STEP, "the reusable unit is the paragraph, not the token"


def test_missing_evidence_is_marked_unavailable_with_a_reason(tmp_path, capsys):
    make_repo(tmp_path, {}, {"skills/a/SKILL.md": skill("a", "Use `ready-for-agent`."),
                             "one.md": "Use `ready-for-agent`.\n", "two.md": "Use `ready-for-agent`.\n"},
              config=CFG)
    _, out = review(tmp_path, capsys)
    [c] = out["candidates"]
    assert c["meaning"]["status"] == "unavailable" and c["meaning"]["reason"]
    assert c["overlap"]["status"] == "unavailable" and c["overlap"]["reason"]
    assert [loc["owner"] for loc in c["locations"]] == [None, "skill:a", None]
    assert c["overlap"]["reason"] == "no near-duplicate block around its uses"


def test_a_candidate_with_no_owned_file_has_no_overlap_to_compare(tmp_path, capsys):
    make_repo(tmp_path, {}, {"one.md": "Use `ready-for-agent`.\n", "two.md": "Use `ready-for-agent`.\n"},
              config=CFG)
    _, out = review(tmp_path, capsys)
    assert out["candidates"][0]["overlap"] == {
        "status": "unavailable",
        "reason": "no file that uses it belongs to a record, so overlap compares nothing"}


def test_a_candidate_names_the_defined_terms_it_resembles(tmp_path, capsys):
    repo(tmp_path)
    (tmp_path / "skills/ready-for-agents").mkdir()
    (tmp_path / "skills/ready-for-agents/SKILL.md").write_text(
        skill("ready-for-agents", "Marks work that an agent can take."))
    _, out = review(tmp_path, capsys)
    [c] = out["candidates"]
    assert c["meaning"] == {"status": "similar", "similar": [
        {"term": "skill:ready for agents", "origin": "local",
         "definition": "Marks work that an agent can take."}]}


def test_the_text_report_marks_unavailable_evidence(tmp_path, capsys):
    repo(tmp_path)
    assert main(["terms", "--candidates", "--scope", "--root", str(tmp_path)]) == 0
    text = capsys.readouterr().out
    assert "used at notes.md:1, owner: none" in text
    assert "meaning: unavailable" in text
    assert "overlaps across skill:a, skill:b:" in text
    assert text.rstrip().endswith("1 candidate reviewed")


def test_the_report_is_identical_on_every_run_and_needs_no_credentials(tmp_path, capsys, monkeypatch):
    for name in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GITHUB_TOKEN"):
        monkeypatch.delenv(name, raising=False)
    repo(tmp_path)
    first = review(tmp_path, capsys)
    assert review(tmp_path, capsys) == first


def test_discovery_advises_and_a_broken_declaration_fails_the_check(tmp_path, capsys):
    repo(tmp_path)
    assert main(["check", "--root", str(tmp_path)]) == 0
    capsys.readouterr()
    (tmp_path / "skills/a/SKILL.md").write_text(skill("a", STEP, uses=("missing",)))
    assert main(["check", "--root", str(tmp_path), "--json"]) == 1
    found = json.loads(capsys.readouterr().out)["diagnostics"]
    assert [d["code"] for d in found if d["severity"] == "error"] == ["E006"]


def test_scope_needs_candidates(tmp_path, capsys):
    repo(tmp_path)
    assert main(["terms", "--scope", "--root", str(tmp_path)]) == 2
    assert "--scope needs --candidates" in capsys.readouterr().err
