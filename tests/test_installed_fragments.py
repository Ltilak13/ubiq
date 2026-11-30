"""W004 classifies a `#fragment` against the installed target, not the source path."""

import pytest
from test_graph import SECTION, UPSTREAM, repo, run, skill
from test_ubiq import make_repo

LOCAL = 'glossary:\n  - {glob: "skills/*/SKILL.md", term_field: name, ns: skill}\n' \
        'docs: ["skills/**/*.md"]\nedges:\n  install: ["skills/*/SKILL.md"]\n  external: [../upstream]\n'
CALLER = "skills/breakdown/SKILL.md"


def setup(tmp_path, fragment, upstream_meta=None):
    (tmp_path / "upstream").mkdir()
    (tmp_path / "local").mkdir()
    page = skill("to-tickets", SECTION)
    if upstream_meta is not None:
        page = f"---\n{upstream_meta}---\n\n{SECTION}"
    make_repo(tmp_path / "upstream", {}, {"skills/engineering/to-tickets/SKILL.md": page},
              config=UPSTREAM)
    repo(tmp_path / "local", {
        CALLER: skill("breakdown", f"Run [to-tickets](../to-tickets/SKILL.md#{fragment}).\n"),
    }, cfg=LOCAL)


def w004(tmp_path, capsys):
    _, out = run(tmp_path / "local", capsys, "check")
    return [d["message"] for d in out["diagnostics"] if d["code"] == "W004"]


def test_an_installed_field_fragment_matching_upstream_is_clean(tmp_path, capsys):
    setup(tmp_path, "name")
    assert w004(tmp_path, capsys) == []


@pytest.mark.parametrize("fragment, meta", [
    ("name", "title: to-tickets\n"),  # upstream renamed the field
    ("version", None),  # upstream never had it
])
def test_a_stale_or_missing_installed_field_warns(tmp_path, capsys, fragment, meta):
    setup(tmp_path, fragment, meta)
    assert w004(tmp_path, capsys) == [(
        f"link ../to-tickets/SKILL.md#{fragment} in breakdown/SKILL.md names no heading "
        "or field in to-tickets/SKILL.md")]


def test_a_missing_installed_heading_warns_with_caller_and_target(tmp_path, capsys):
    setup(tmp_path, "4-quiz")
    assert w004(tmp_path, capsys) == [(
        "link ../to-tickets/SKILL.md#4-quiz in breakdown/SKILL.md names no heading "
        "or field in to-tickets/SKILL.md")]


def test_an_installed_heading_still_resolves(tmp_path, capsys):
    setup(tmp_path, "3-draft-vertical-slices")
    assert w004(tmp_path, capsys) == []
