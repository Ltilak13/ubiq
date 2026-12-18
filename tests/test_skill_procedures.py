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


def subsections(name):
    text = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
    parts = re.split(r"^#{2,3} ", text, flags=re.MULTILINE)[1:]
    return {part.split("\n", 1)[0]: part for part in parts}


def test_maintain_ubiq_has_a_patch_and_minor_path():
    found = subsections("maintain-ubiq")
    choose = next(body for title, body in found.items() if title.startswith("0.0"))
    short = choose.split("**Full procedure", 1)[0]
    assert "patch" in short and "minor" in short
    for step in ("Bump", "ubiq check", "headings", "Stop"):
        assert step in short
    assert short.index("Bump") < short.index("ubiq check") < short.index("headings") < short.index("Stop")


def test_maintain_ubiq_keeps_the_full_procedure_for_major():
    found = subsections("maintain-ubiq")
    choose = next(body for title, body in found.items() if title.startswith("0.0"))
    assert "major" in choose.split("**Full procedure", 1)[1]
    for prefix in ("0.1", "0.2", "0.3", "0.4"):
        assert any(title.startswith(prefix) for title in found), prefix
