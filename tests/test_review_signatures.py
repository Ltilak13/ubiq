"""An agent proposes a review and the owner signs it by merging: no new review names an agent in `by`."""

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
AGENT = re.compile(r"\b(codex|claude|cursor|copilot|agent)\b", re.IGNORECASE)
# Reviews that an agent signed before the rule. They are history; re-signing one removes it from here.
HISTORY = {
    "docs/plans/code-records-decisions.md": {
        "identifier-vocabulary", "code-generation-prototype", "test-migration-order", "skill-procedures",
        "english-source", "function-forms", "compiled-form", "total-procedures", "grammar-modules",
        "attempto-research", "pronoun-references"},
    "docs/plans/frontmatter-tracking.md": {"base-revision-drift-check"},
    "docs/plans/init-apply.md": {"sync-check-pr-drift"},
    "docs/plans/no-code-dogfood.md": {"scoped-record-maps"},
    "docs/plans/simplification-2.md": {"goals-readme-trim"},
}


def reviews(data, where=()):
    """(path of keys, review) for each `review` mapping in the frontmatter."""
    if isinstance(data, dict):
        if isinstance(data.get("review"), dict):
            yield where, data["review"]
        for key, value in data.items():
            yield from reviews(value, (*where, str(key)))
    elif isinstance(data, list):
        for index, value in enumerate(data):
            yield from reviews(value, (*where, str(index)))


def frontmatter(path):
    text = path.read_text()
    if not text.startswith("---\n") or "\n---" not in text[4:]:
        return {}
    try:
        return yaml.safe_load(text[4:text.index("\n---", 4)]) or {}
    except yaml.YAMLError:
        return {}


def test_an_agent_never_signs_a_review_with_its_own_name():
    signed = []
    for folder in ("docs", "src/ubiq/features"):
        for path in sorted((ROOT / folder).rglob("*.md")):
            rel = path.relative_to(ROOT).as_posix()
            for where, review in reviews(frontmatter(path)):
                if AGENT.search(str(review.get("by", ""))) and where[-1] not in HISTORY.get(rel, set()):
                    signed.append(f"{rel}: {'/'.join(where)} by {review['by']!r}")
    assert signed == [], "the owner signs a review by merging; an agent never names itself in `by`"


def test_the_rule_lives_where_reviews_are_defined_and_the_decision_rule_links_to_it():
    sync = (ROOT / "docs/github-sync.md").read_text()
    cited = sync.split("## Cited tests", 1)[1].split("\n## ", 1)[0]
    assert "An agent proposes a `review`, and the owner signs it by merging" in cited
    assert "never puts its own name there" in cited
    home = (ROOT / "docs/decisions/README.md").read_text()
    section = home.split("## Propose and accept a decision", 1)[1].split("\n## ", 1)[0]
    assert "../github-sync.md#cited-tests" in section and "signs it by merging" in section
