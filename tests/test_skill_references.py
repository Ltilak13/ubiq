"""A rule that apply-ubiq and maintain-ubiq both use lives once, in skills/references/ (plan init-apply)."""

from pathlib import Path

from ubiq.config import load_config
from ubiq.index import Index
from ubiq.markdown import doc_link_path, read

SKILLS = Path(__file__).resolve().parents[1] / "skills"
INDEX = Index(load_config(SKILLS.parent))
CALLERS = [SKILLS / "apply-ubiq/SKILL.md", SKILLS / "maintain-ubiq/SKILL.md"]


def assert_rule_lives_once(reference, rule):
    part = SKILLS / "references" / reference
    assert rule in part.read_text(encoding="utf-8")
    for caller in CALLERS:
        assert part in {doc_link_path(caller, link) for _, _, link in read(caller, INDEX).links}, caller
        assert rule not in caller.read_text(encoding="utf-8"), caller


def test_unlinked_mention_triage_lives_once_in_references():
    assert_rule_lives_once("unlinked-mentions.md", "unlinked_except")


def test_diagnostic_fixes_live_once_in_references():
    assert_rule_lives_once("fix-diagnostics.md", "stop globbing")


def test_domain_context_rule_lives_once_in_references():
    assert_rule_lives_once("domain-review.md", "business context")
