"""Step definitions for the goal scenarios in docs/goals/*.feature.

Each scenario builds a small repository in a temporary directory, runs the ubiq
CLI in it, and checks the JSON it prints. Each phrase is one literal pattern on
one function (decision 0002).
"""

import json
from pathlib import Path

import pytest

pytest.importorskip("pytest_bdd")  # the minimum-dependency and wheel jobs install pytest only

from pytest_bdd import given, parsers, scenarios, then, when

from ubiq.cli import main

GOALS = Path(__file__).resolve().parents[2] / "docs" / "goals"
scenarios(*sorted(str(p) for p in GOALS.glob("*.feature")))

CONFIG = """glossary:
  - {{glob: "skills/*/SKILL.md", term_field: name, ns: skill}}
{rule}
docs: ["skills/**/*.md"]
ref_fields: [uses]
edges:
  invoke: {{blocked_by: disable-model-invocation}}
  install: ["skills/*/SKILL.md"]
"""


@pytest.fixture
def repo(tmp_path):
    return {"root": tmp_path, "out": None, "status": None}


def write(repo, path, text):
    target = repo["root"] / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text)


def record(name, body="", meta=""):
    return f"---\nname: {name}\n{meta}---\n\n{body or 'A record with no references.'}\n"


@given("a skill repository that registers parts with this glossary rule:")
def _(repo, docstring):
    rule = "\n".join("  " + line for line in docstring.splitlines())
    write(repo, "ubiq.yaml", CONFIG.format(rule=rule))


@given(parsers.parse('the part "{name}" in "{path}"'))
@given(parsers.parse('the skill "{name}" in "{path}"'))
def _(repo, name, path):
    write(repo, path, record(name))


@given(parsers.parse('the part "{name}" in "{path}" says:'))
@given(parsers.parse('the skill "{name}" in "{path}" says:'))
def _(repo, name, path, docstring):
    write(repo, path, record(name, docstring))


@given(parsers.parse('the skill "{name}" in "{path}" uses "{other}"'))
def _(repo, name, path, other):
    write(repo, path, record(name, meta=f"uses: [{other}]\n"))


@given(parsers.parse('the skill "{name}" in "{path}" is user-invoked only'))
def _(repo, name, path):
    write(repo, path, record(name, meta="disable-model-invocation: true\n"))


@given(parsers.parse('the skills "{a}" and "{b}" share 19 of 20 words'))
def _(repo, a, b):
    words = [f"word{i}" for i in range(20)]
    near = [*words[:10], "other", *words[11:]]
    write(repo, f"skills/{a}/SKILL.md", record(a, " ".join(words)))
    write(repo, f"skills/{b}/SKILL.md", record(b, " ".join(near)))


@when(parsers.parse('"{old}" moves to "{new}"'))
def _(repo, old, new):
    (repo["root"] / old).rename(repo["root"] / new)


@when(parsers.parse('I run "ubiq {command}"'))
def _(repo, command, capsys):
    repo["status"] = main([*command.split(), "--root", str(repo["root"]), "--json"])
    repo["out"] = json.loads(capsys.readouterr().out)


def _errors(repo):
    return [d for d in repo["out"]["diagnostics"] if d["severity"] == "error"]


@then("it passes")
def _(repo):
    assert repo["status"] == 0, _errors(repo)


@then(parsers.parse('it passes with the warning "{code}" in "{path}"'))
def _(repo, code, path):
    assert repo["status"] == 0, _errors(repo)
    assert path in [d["file"] for d in repo["out"]["diagnostics"] if d["code"] == code]


@then(parsers.parse('it fails with the error "{code}"'))
def _(repo, code):
    assert repo["status"] == 1
    assert {d["code"] for d in _errors(repo)} == {code}


@then("it fails with:")
def _(repo, datatable):
    assert repo["status"] == 1
    _, *rows = datatable
    want = sorted(tuple(row) for row in rows)
    assert sorted((d["code"], d["file"]) for d in _errors(repo)) == want


@then("the references come from:")
def _(repo, datatable):
    assert repo["status"] == 0
    _, *rows = datatable
    assert sorted(r["file"] for r in repo["out"]["references"]) == sorted(row[0] for row in rows)


@then("the edges are:")
def _(repo, datatable):
    assert repo["status"] == 0
    header, *rows = datatable
    found = [[str(edge[key]) for key in header] for edge in repo["out"]["edges"]]
    assert sorted(found) == sorted(rows)


@then("the edges go:")
def _(repo, datatable):
    assert repo["status"] == 0
    _, *rows = datatable
    assert [[e["source"], e["target"]] for e in repo["out"]["edges"]] == rows


@then(parsers.parse("overlap reports {count:d} cluster(s)"))
def _(repo, count):
    assert repo["out"]["count"] == count

# Self-adoption scenarios inspect this checkout, not the synthetic repositories above.
@pytest.fixture(scope="session")
def adoption_build():
    from ubiq.cli import build
    return build(GOALS.parents[1])


@then("the configured glossary loads actual records")
def adoption_glossary(adoption_build):
    assert any(t.ns == "feature" for t in adoption_build.glossary.terms)


@then("a configured catalog resolves actual inventory entries")
def adoption_catalog(adoption_build):
    assert adoption_build.config.catalogs
    assert any(r.kind == "catalog" and r.resolve(adoption_build.glossary) for r in adoption_build.refs)


@then("configured record fields resolve references")
def adoption_fields(adoption_build):
    assert adoption_build.config.ref_fields
    assert any(r.kind == "field" and r.resolve(adoption_build.glossary) for r in adoption_build.refs)


@then("markdown links resolve actual records")
def adoption_markdown(adoption_build):
    assert any(r.kind == "markdown" and r.resolve(adoption_build.glossary) for r in adoption_build.refs)


@then("configured identifiers resolve actual references")
def adoption_ids(adoption_build):
    assert adoption_build.config.id_patterns
    assert any(r.kind == "id" and r.resolve(adoption_build.glossary) for r in adoption_build.refs)


@then("managed feature field links resolve to records")
def adoption_values(adoption_build):
    assert any(r.kind == "value" and r.readme_entry and r.field == "summary"
               and r.resolve(adoption_build.glossary) for r in adoption_build.refs)


@then("configured composition edges connect actual skill records")
def adoption_edges(adoption_build):
    from ubiq.cli import _composition_edges
    assert adoption_build.config.edges.install and adoption_build.config.edges.drift_ns
    assert any(e.kind == "route" and e.source.ns == "skill" and e.target.ns == "skill"
               for e in _composition_edges(adoption_build))


@then("configured overlays apply to actual records")
def adoption_overlays(adoption_build):
    assert adoption_build.config.overlays and adoption_build.glossary.overlay_sources


@then("no external composition is configured")
def adoption_no_external(adoption_build):
    assert not adoption_build.config.edges.external and not adoption_build.dependencies


@then("schemas validate selected real records")
def adoption_schemas(adoption_build):
    from ubiq.schemas import assess_schemas
    bindings = assess_schemas(adoption_build.config, adoption_build.glossary)
    assert any(binding.targets for binding in bindings)
    assert not any(binding.error or any(t.errors for t in binding.targets) for binding in bindings)


@then("the plan command orders shipped features")
def adoption_plan(adoption_build, capsys):
    assert main(["plan", "--root", str(adoption_build.config.root), "--json"]) == 0
    assert "glossary" in capsys.readouterr().out


@then("the configured mirror produces desired records offline")
def adoption_sync(adoption_build):
    from ubiq.sync import desired_from_config
    assert adoption_build.config.sync and adoption_build.config.sync.repo
    assert desired_from_config(adoption_build.config)


@then("decision records are registered and mirrored offline")
def adoption_decisions(adoption_build):
    from ubiq.sync import desired_from_config
    assert any(d.kind == "decision" for d in desired_from_config(adoption_build.config))


@then("plan records are registered and mirrored offline")
def adoption_plans(adoption_build):
    from ubiq.sync import desired_from_config
    assert any(d.kind in {"plan", "plan-step"} for d in desired_from_config(adoption_build.config))


@then("the mirror reads real tracking fields")
def adoption_tracking(adoption_build):
    from ubiq.sync import desired_from_config
    assert any(d.listed for d in desired_from_config(adoption_build.config))


@then("goal criteria have tagged executable scenarios")
def adoption_scenarios(adoption_build):
    from ubiq.scenarios import parse
    path = adoption_build.config.root / "docs/goals/composable-knowledge-goal.feature"
    assert any(s.labels for s in parse(path.read_text()))
    from ubiq.scenarios import diagnostics
    from ubiq.schemas import load_data
    goal = path.with_suffix(".md")
    assert not diagnostics([(goal, load_data(goal, frontmatter=True))])


@then("a graph block is checked in a scanned document")
def adoption_graph(adoption_build):
    from ubiq.cli import _graph_blocks
    path = adoption_build.config.root / "docs/guide.md"
    assert path in adoption_build.docs and "<!-- ubiq:graph" in path.read_text()
    assert not _graph_blocks(adoption_build)


@then("the summary field is checked for restatement")
def adoption_restated(adoption_build):
    from dataclasses import replace

    from ubiq.cli import _check
    assert "summary" in adoption_build.config.restated_values
    assert not [d for d in _check(adoption_build.config.root, cfg=replace(
        adoption_build.config, restated_values=("summary",)))[0] if d.code == "W008"]


@then("the goal query returns valid fresh results")
def adoption_query(adoption_build):
    from ubiq.query import select
    report = select(adoption_build.config, adoption_build.glossary, kind="goal")
    assert report["complete"] and report["results"]
    assert all(r["conformance"] == "valid" and r["evidence_status"] == "fresh" for r in report["results"])


@then("the configured support matrix has actual records")
def adoption_support(adoption_build):
    from ubiq.support_check import check_support, load_entries
    cfg = adoption_build.config
    assert cfg.support
    entries, errors = load_entries(cfg, cfg.support)
    assert entries and not errors and not check_support(cfg)


@then("the configured symbol coverage resolves actual contracts")
def adoption_symbols(adoption_build):
    from ubiq.symbols import load_symbols
    registry = load_symbols(adoption_build.config)
    assert registry.records and not registry.diagnostics
    assert any(r.module.name == "readmes.py" for r in registry.records)


@then("typed coverage measures real selected files")
def adoption_coverage(adoption_build):
    from ubiq.coverage import measure
    report = measure(adoption_build.config, adoption_build.glossary)
    assert report["complete"] and report["typed_percent"] == 100 and report["files"]


@then("the overlap command reports actual record pairs")
def adoption_overlap(adoption_build, capsys):
    assert main(["overlap", "--root", str(adoption_build.config.root)]) == 0
    capsys.readouterr()
    assert "ubiq overlap" in (adoption_build.config.root / ".github/workflows/ci.yml").read_text()


@then("pull request comparisons run against the immutable event base")
def adoption_compare(adoption_build, capsys):
    workflow = (adoption_build.config.root / ".github/workflows/ci.yml").read_text()
    assert "github.event.pull_request.base.sha" in workflow
    assert 'ubiq compare --since "$BASE_SHA" --markdown' in workflow
    assert main(["compare", "--root", str(adoption_build.config.root), "--since", "HEAD", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "ok"


@then("the release runs the published no-code recipe")
def adoption_no_code(adoption_build):
    root = adoption_build.config.root
    assert (root / "scripts/check_no_code_recipe.sh").is_file()
    assert "scripts/check_no_code_recipe.sh" in (root / ".github/workflows/release-version.yml").read_text()


@then("the adoption scorecard measures this repository")
def adoption_scorecard(adoption_build):
    from ubiq.adoption import measure
    report = measure(adoption_build)
    assert any(row["feature"] == "typed-coverage" and row["scope"] for row in report["features"])
    assert not report["errors"]


@then("the sync checks this repository's plan step branches for unlisted pull requests")
def adoption_step_pr(adoption_build):
    from ubiq.sync import desired_from_config, plan
    steps = [d for d in desired_from_config(adoption_build.config) if d.kind == 'plan-step' and d.branch and d.prs]
    assert steps
    step = steps[0]
    listed = [{'number': n, 'head': step.branch, 'base': 'main', 'closes': ()} for n in step.prs]
    unlisted = {'number': max(step.prs) + 100000, 'head': step.branch, 'base': 'main', 'closes': ()}
    found = [a for a in plan([step], [], closed_pulls=listed) if a['action'] == 'step-pr']
    assert not found
    found = [a for a in plan([step], [], closed_pulls=[*listed, unlisted]) if a['action'] == 'step-pr']
    assert [a['pr'] for a in found] == [unlisted['number']]


@then("the graph output and the repository's Mermaid blocks carry accessible titles")
def adoption_mermaid(adoption_build, capsys):
    root = adoption_build.config.root
    assert main(["graph", "--format", "mermaid", "--root", str(root)]) == 0
    first, title, description = capsys.readouterr().out.splitlines()[:3]
    assert first == "flowchart LR" and title.strip().startswith("accTitle:") and description.strip().startswith("accDescr")
    assert "accTitle" in (root / "tests/test_mermaid_accessibility.py").read_text()
