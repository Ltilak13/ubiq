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

from ubiq.checked.lists import LIST
from ubiq.checked.outlines import OUTLINE
from ubiq.checked.table_keys import table_blocks
from ubiq.checked.tables import TABLE
from ubiq.checked.task_lists import TASKS
from ubiq.cli import main
from ubiq.index import Index
from ubiq.repeated_steps import gherkin_text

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
def adoption_build(repo_build):
    return repo_build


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
    assert adoption_build.config.edges.install and adoption_build.config.edges.drift_ns
    assert any(e.kind == "route" and e.source.ns == "skill" and e.target.ns == "skill"
               for e in adoption_build.edges())


@then("configured overlays apply to actual records")
def adoption_overlays(adoption_build):
    assert adoption_build.config.overlays and adoption_build.glossary.overlay_sources


@then("no external composition is configured")
def adoption_no_external(adoption_build):
    assert not adoption_build.config.edges.external and not adoption_build.dependencies


@then("schemas validate selected real records")
def adoption_schemas(adoption_build):
    from ubiq.schemas import assess_schemas
    bindings = assess_schemas(adoption_build.index, adoption_build.glossary)
    assert any(binding.targets for binding in bindings)
    assert not any(binding.error or any(t.errors for t in binding.targets) for binding in bindings)


@then("the plan command orders shipped features")
def adoption_plan(adoption_build, capsys):
    assert main(["adoption", "--plan", "--root", str(adoption_build.config.root), "--json"]) == 0
    assert "glossary" in capsys.readouterr().out


@then("the configured mirror produces desired records offline")
def adoption_sync(adoption_build):
    from ubiq.tracking.sync import desired_from_config
    assert adoption_build.config.sync and adoption_build.config.sync.repo
    assert desired_from_config(adoption_build.index)


@then("decision records are registered and mirrored offline")
def adoption_decisions(adoption_build):
    from ubiq.tracking.sync import desired_from_config
    assert any(d.kind == "decision" for d in desired_from_config(adoption_build.index))


@then("plan records are registered and mirrored offline")
def adoption_plans(adoption_build):
    from ubiq.tracking.sync import desired_from_config
    assert any(d.kind in {"plan", "plan-step"} for d in desired_from_config(adoption_build.index))


@then("the mirror reads real tracking fields")
def adoption_tracking(adoption_build):
    from ubiq.tracking.sync import desired_from_config
    assert any(d.listed for d in desired_from_config(adoption_build.index))


@then("goal criteria have tagged executable scenarios")
def adoption_scenarios(adoption_build):
    from ubiq.scenarios import parse
    path = adoption_build.config.root / "docs/goals/composable-knowledge-goal.feature"
    assert any(s.labels for s in parse(path.read_text()))
    from ubiq.scenarios import diagnostics
    from ubiq.schemas import RecordFile
    index = adoption_build.index
    goal = RecordFile.read("goal", path.with_suffix(".md"), index)
    assert not diagnostics([goal], index)


@then("a graph block is checked in a scanned document")
def adoption_graph(adoption_build, repo_check):
    path = adoption_build.config.root / "docs/guide.md"
    assert path in adoption_build.docs and "<!-- ubiq:graph" in path.read_text()
    assert not [d for d in repo_check[1]["diagnostics"] if d["code"] == "W009"]


@then("a checked table is checked in a scanned document")
def adoption_table(adoption_build, repo_check):
    path = adoption_build.config.root / "docs/spec.md"
    assert path in adoption_build.docs and [b for b in TABLE.parse(path.read_text()) if not b.problem]
    assert not [d for d in repo_check[1]["diagnostics"] if d["code"] == "W023"]


@then("a checked list is checked in a scanned document")
def adoption_list(adoption_build, repo_check):
    path = adoption_build.config.root / "docs/plans/done/fewer-commands.md"
    assert path in adoption_build.docs and [b for b in LIST.parse(path.read_text()) if not b.problem]
    assert not [d for d in repo_check[1]["diagnostics"] if d["code"] == "W025"]


@then("a checked task list is checked in a scanned document")
def adoption_task_list(adoption_build, repo_check):
    path = adoption_build.config.root / "docs/plans/no-code-spec-views.md"
    assert path in adoption_build.docs and [b for b in TASKS.parse(path.read_text()) if not b.problem]
    assert not [d for d in repo_check[1]["diagnostics"] if d["code"] == "W026"]


@then("a checked outline is checked in a scanned document")
def adoption_outline(adoption_build, repo_check):
    path = adoption_build.config.root / "docs/goals/README.md"
    assert path in adoption_build.docs and [b for b in OUTLINE.parse(path.read_text()) if not b.problem]
    assert not [d for d in repo_check[1]["diagnostics"] if d["code"] == "W027"]


@then("a keyed table is checked in a scanned document")
def adoption_table_keys(adoption_build, repo_check):
    path = adoption_build.config.root / "docs/spec.md"
    assert path in adoption_build.docs and [b for b, _ in table_blocks(path.read_text())]
    assert not [d for d in repo_check[1]["diagnostics"] if d["code"] == "W028"]


@then("the Gherkin in a scanned document is checked for repeated setup")
def adoption_repeated_steps(adoption_build, repo_check):
    path = adoption_build.config.root / "docs/github-sync.md"
    assert path in adoption_build.docs and gherkin_text(path, adoption_build.index)
    assert not [d for d in repo_check[1]["diagnostics"] if d["code"] == "W032"]


@then("a plan step of this repository can be claimed by its branch")
def adoption_step_claim(adoption_build, monkeypatch, capsys):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    root = str(adoption_build.config.root)
    assert main(["claim", "--root", root, "checked-evidence", "claim-command"]) == 2
    assert "GITHUB_TOKEN" in capsys.readouterr().err  # it found the plan and step, and stopped for the token
    assert main(["claim", "--root", root, "checked-evidence", "no-such-step"]) == 2
    assert "no step" in capsys.readouterr().err


@then("a use_instead word is checked in the glossary")
def adoption_vale_export(adoption_build, repo_check):
    assert not [d for d in repo_check[1]["diagnostics"] if d["code"] == "W030"]
    assert (adoption_build.config.root / ".vale.ini").is_file()


@then("the scope review reports actual candidates and runs in CI")
def adoption_scope_review(adoption_build, capsys):
    root = adoption_build.config.root
    assert main(["terms", "--candidates", "--scope", "--min-files", "3", "--root", str(root), "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["count"] == len(report["candidates"]) > 0
    for candidate in report["candidates"]:
        assert candidate["meaning"]["status"] in {"similar", "unavailable"}
        assert candidate["overlap"]["status"] in {"found", "unavailable"}
        assert all((root / loc["file"]).is_file() and loc["line"] >= 1 for loc in candidate["locations"])
    assert "ubiq terms --candidates --scope" in (root / ".github/workflows/ci.yml").read_text()


@then("the summary field is checked for restatement")
def adoption_restated(adoption_build):
    from dataclasses import replace

    from ubiq.build import check
    assert "summary" in adoption_build.config.restated_values
    assert not [d for d in check(adoption_build.config.root, cfg=replace(
        adoption_build.config, restated_values=("summary",)), index=adoption_build.index).diagnostics if d.code == "W008"]


@then("the goal query returns valid fresh results")
def adoption_query(adoption_build):
    from ubiq.query import Filters, select
    report = select(adoption_build.index, adoption_build.glossary, Filters(kind="goal"))
    assert report["complete"] and report["results"]
    assert all(r["conformance"] == "valid" and r["evidence_status"] == "fresh" for r in report["results"])


@then("a record-graph query returns a resolved neighbor and declared edge")
def adoption_record_graph(adoption_build, capsys):
    """Exercise the user-facing relationship query over Ubiq's graph model."""
    assert main(["query", "--root", str(adoption_build.config.root),
                 "--id", "ubiq:goal-evidence-policy", "--outgoing",
                 "--relation", "governs", "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["status"] == "ok" and report["complete"]
    neighbor, = report["results"]
    assert neighbor["record"]["id"] == "ubiq:domain-schema-goal"
    edge, = report["relationships"]
    assert edge["record"]["kind"] == "governs"
    assert edge["resolution"] == "resolved"
    assert edge["evidence_status"] == "fresh"
    assert edge["endpoints"]["to"]["identity"]["id"] == "ubiq:domain-schema-goal"


@then("the configured support matrix has actual records")
def adoption_support(adoption_build):
    from ubiq.support_check import check_support, load_entries
    cfg = adoption_build.config
    assert cfg.support
    entries, errors = load_entries(cfg.support, Index(cfg))
    assert entries and not errors and not check_support(Index(cfg))


@then("the configured symbol coverage resolves actual contracts")
def adoption_symbols(adoption_build):
    from ubiq.symbols import load_symbols
    registry = load_symbols(adoption_build.index)
    assert registry.records and not registry.diagnostics
    assert any(r.module.name == "readmes.py" for r in registry.records)


@then("typed coverage measures real selected files")
def adoption_coverage(adoption_build):
    from ubiq.coverage import measure
    report = measure(adoption_build.glossary, adoption_build.index)
    assert report["complete"] and report["typed_percent"] == 100 and report["files"]


@then("the overlap command reports actual record pairs")
def adoption_overlap(adoption_build, capsys):
    assert main(["overlap", "--root", str(adoption_build.config.root), "--json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["unit"] == "paragraph"
    assert report["count"] == len(report["clusters"])
    for cluster in report["clusters"]:
        assert len(cluster["records"]) >= 2
        assert all((adoption_build.config.root / block["file"]).is_file()
                   and block["line"] >= 1 for block in cluster["blocks"])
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
    from ubiq.tracking.sync import Snapshot, desired_from_config, plan
    steps = [d for d in desired_from_config(adoption_build.index) if d.kind == 'plan-step' and d.branch and d.prs]
    assert steps
    step = steps[0]
    listed = [{'number': n, 'head': step.branch, 'base': 'main', 'closes': ()} for n in step.prs]
    unlisted = {'number': max(step.prs) + 100000, 'head': step.branch, 'base': 'main', 'closes': ()}
    found = [a for a in plan([step], Snapshot([], closed_pulls=listed)) if a['action'] == 'step-pr']
    assert not found
    found = [a for a in plan([step], Snapshot([], closed_pulls=[*listed, unlisted])) if a['action'] == 'step-pr']
    assert [a['pr'] for a in found] == [unlisted['number']]


@then("the graph output and the repository's Mermaid blocks carry accessible titles")
def adoption_mermaid(adoption_build, capsys):
    root = adoption_build.config.root
    assert main(["graph", "--format", "mermaid", "--root", str(root)]) == 0
    first, title, description = capsys.readouterr().out.splitlines()[:3]
    assert first == "flowchart LR" and title.strip().startswith("accTitle:") and description.strip().startswith("accDescr")
    import importlib.util
    spec = importlib.util.spec_from_file_location("mermaid_scanner", root / "tests/test_mermaid_accessibility.py")
    scanner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scanner)
    blocks = [body for path in scanner._markdown_files()
              for _, body in scanner.mermaid_blocks(path.read_text(encoding="utf-8"))]
    assert blocks and not [key for body in blocks for key in scanner.missing_lines(body)]


# -- AC10: relationships navigable both ways ----------------------------------------------

RELATED_SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema", "type": "object",
    "properties": {
        "name": {"type": "string"},
        "introduced_in": {"type": ["string", "array"], "items": {"type": "string"},
                          "x-ubiq-ref": {"ns": "release", "edge": "introduced_in",
                                         "inverse": "introduces"}},
        "requires": {"type": "array", "items": {"type": "string"},
                     "x-ubiq-ref": {"ns": "feature", "edge": "requires", "acyclic": True,
                                    "inverse": "required by"}}}}
RELATED_CONFIG = """glossary:
  - {glob: "features/*.md", term_field: name, ns: feature}
  - {glob: "releases/*.md", term_field: name, ns: release}
docs: ["features/*.md", "releases/*.md", "notes.md"]
schemas:
  - schema: schema.json
    files: ["features/*.md"]
    format: frontmatter
"""
VIEW = "<!-- ubiq:related target=v0.14.0 edge=introduced_in -->\n{table}\n<!-- /ubiq:related -->\n"


def related_repo(repo, features, releases=("v0.14.0", "v0.15.0")):
    write(repo, "schema.json", json.dumps(RELATED_SCHEMA))
    write(repo, "ubiq.yaml", RELATED_CONFIG)
    for name, meta in features.items():
        write(repo, f"features/{name}.md", record(name, meta=meta))
    for tag in releases:
        write(repo, f"releases/{tag}.md", f"---\nname: {tag}\naliases: [release-{tag}]\n---\n\nRelease {tag}.\n")
    write(repo, "notes.md", "")


def lookup(repo, capsys, target, edge, *flags):
    assert main(["graph", target, "--edge", edge, *flags, "--root", str(repo["root"]), "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    return out, [(r["record"], r["file"], r["line"]) for r in out["related"]]


def regenerate(repo, capsys):
    assert main(["graph", "v0.14.0", "--edge", "introduced_in", "--root", str(repo["root"])]) == 0
    write(repo, "notes.md", VIEW.format(table="\n".join(capsys.readouterr().out.splitlines()[1:])))


def w012(repo, capsys):
    main(["check", "--root", str(repo["root"]), "--json"])
    return [d for d in json.loads(capsys.readouterr().out)["diagnostics"] if d["code"] == "W013"]


@given(parsers.parse('a feature with "{field}" and a release record "{tag}"'))
@given(parsers.parse('a feature with "{field}" and no such release'))
def _(repo, field, tag="v0.14.0"):
    related_repo(repo, {"login": field + "\n"})


@given("two paths that resolve to the same release")
def _(repo):
    related_repo(repo, {"login": "introduced_in: [v0.14.0, release-v0.14.0]\n"})


@given(parsers.parse('"{a}" requires "{b}"'))
def _(repo, a, b):
    related_repo(repo, {a: f"requires: [{b}]\n", b: ""})


@given("a generated relationship view")
def _(repo, capsys):
    related_repo(repo, {"login": "introduced_in: v0.14.0\n"})
    regenerate(repo, capsys)


@when(parsers.parse('the feature moves to "{field}"'))
def _(repo, field):
    write(repo, "features/login.md", record("login", meta=field + "\n"))


@when("the source relationship changes")
def _(repo):
    write(repo, "features/login.md", record("login", meta="introduced_in: v0.15.0\n"))


@then("the forward lookup from the feature resolves the release")
def _(repo, capsys):
    assert lookup(repo, capsys, "login", "introduced_in", "--forward")[1] == [
        ("release:v0.14.0", "features/login.md", 3)]


@then("the inverse lookup from the release lists the feature once")
@then("the release's inverse lists the feature once")
def _(repo, capsys):
    assert lookup(repo, capsys, "release:v0.14.0", "introduced_in")[1] == [
        ("feature:login", "features/login.md", 3)]


@then(parsers.parse('"{new}" lists it and "{old}" no longer does'))
def _(repo, capsys, new, old):
    assert [r[0] for r in lookup(repo, capsys, new, "introduced_in")[1]] == ["feature:login"]
    assert lookup(repo, capsys, old, "introduced_in")[1] == []


@then(parsers.parse('it reports the feature\'s file and the "{field}" field'))
def _(repo, field):
    [error] = [d for d in repo["out"]["diagnostics"] if d["code"] == "E006"]
    assert error["file"].endswith("features/login.md") and field in error["message"]


@then(parsers.parse('"{b}" shows "required by {a}" with the declaration\'s location'))
def _(repo, capsys, a, b):
    out, found = lookup(repo, capsys, b, "requires")
    assert out["relationship"] == "required by"
    assert found == [(f"feature:{a}", f"features/{a}.md", 3)]


@then("cycle detection still sees one edge")
def _(repo, capsys):
    assert main(["graph", "--kind", "requires", "--root", str(repo["root"]), "--json"]) == 0
    assert len(json.loads(capsys.readouterr().out)["edges"]) == 1
    assert main(["check", "--root", str(repo["root"]), "--json"]) == 0
    capsys.readouterr()


@then(parsers.parse('a real cycle between "{a}" and "{b}" is reported'))
def _(repo, capsys, a, b):
    write(repo, f"features/{b}.md", record(b, meta=f"requires: [{a}]\n"))
    assert main(["check", "--root", str(repo["root"]), "--json"]) == 1
    out = json.loads(capsys.readouterr().out)
    assert [d["message"] for d in out["diagnostics"] if d["code"] == "E014"] == [
        f"requires cycle: {a} -> {b} -> {a}"]


@then("the check names the view and the declaration")
def _(repo, capsys):
    [warning] = w012(repo, capsys)
    assert warning["file"].endswith("notes.md") and "release:v0.14.0" in warning["message"]
    assert "feature:login at features/login.md:3" in warning["message"]


@then("it passes after regeneration")
def _(repo, capsys):
    regenerate(repo, capsys)
    assert w012(repo, capsys) == []


@then("the sync gives a met criterion of this repository whose issue closed first one met-at comment")
def adoption_met_at(adoption_build):
    from ubiq.proof import CHECKS, all_cited
    from ubiq.tracking.sync import (
        Snapshot,
        desired_from_config,
        plan,
        tracked_kinds_and_records,
    )

    config = adoption_build.config
    results = {(CHECKS, node): 'passed' for node in all_cited(tracked_kinds_and_records(Index(config)))}
    met = [d for d in desired_from_config(Index(config), results=results)
           if d.kind == 'goal' and d.state == 'closed' and d.listed and 'met` at' in d.close_comment]
    assert met
    item = met[0]
    number = item.listed[0]
    closed = {'number': number, 'state': 'closed', 'body': 'x', 'user': {'login': 'someone'}, 'ubiq_comments': []}
    [comment] = [a for a in plan([item], Snapshot([closed])) if a['action'] == 'comment']
    assert comment['issue'] == number and 'met` at' in comment['comment']
    marker = '<!-- ' + comment['comment'].rsplit('<!-- ', 1)[1]
    by_person = {'user': {'login': 'someone'}, 'body': marker}
    assert [a for a in plan([item], Snapshot([{**closed, 'ubiq_comments': [by_person]}])) if a['action'] == 'comment']
    by_bot = {'user': {'login': 'github-actions[bot]'}, 'body': marker}
    assert not [a for a in plan([item], Snapshot([{**closed, 'ubiq_comments': [by_person, by_bot]}]))
                if a['action'] == 'comment']


@then("this repository's records cite tests that exist, and the scenario run includes every one")
def adoption_cited_tests(adoption_build):
    import importlib.util

    from ubiq.proof import all_cited, defined, is_test
    from ubiq.tracking.sync import tracked_kinds_and_records
    root = adoption_build.config.root
    cited = all_cited(tracked_kinds_and_records(adoption_build.index))
    assert cited and [node for node in cited if defined(node, adoption_build.index)] == []
    spec = importlib.util.spec_from_file_location("run_sync_scenarios", root / "scripts/run_sync_scenarios.py")
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    assert runner.cited_checks(root) == [node for node in cited if is_test(node)]
