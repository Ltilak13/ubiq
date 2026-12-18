"""Skill procedures keep the order and paths the adoption plan promises (plan quick-adoption)."""

import re
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[1] / "skills"


def sections(name):
    text = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
    parts = re.split(r"^## ", text, flags=re.MULTILINE)[1:]
    return {part.split("\n", 1)[0]: part for part in parts}


def position(titles, needle):
    return next(i for i, title in enumerate(titles) if needle in title)


def test_apply_ubiq_adds_ci_before_domain_review():
    found = sections("apply-ubiq")
    titles = list(found)
    ci, decide = position(titles, "CI"), position(titles, "Decide")
    assert ci < decide
    assert "domain-review.md" not in found[titles[ci]]
    assert "domain-review.md" in found[titles[decide]]
    assert "domain-review.md" not in "".join(found[t] for t in titles[:decide])


def test_apply_ubiq_names_ubiq_compare_in_ci():
    found = sections("apply-ubiq")
    ci = next(body for title, body in found.items() if "CI" in title)
    assert "ubiq compare --since" in ci
    done = ci.split("**Done when:**", 1)[1]
    assert "ubiq compare" in done and "ubiq check" in done
