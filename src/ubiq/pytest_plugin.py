"""Pytest plugin: write the outcome of each Gherkin scenario for `ubiq sync github --results`.

Opt in per run, so it never loads into other test suites:

    pytest -p ubiq.pytest_plugin --ubiq-results results.json

It records the scenario through pytest-bdd's public `pytest_bdd_before_scenario`
hook (declared optional, so pytest without pytest-bdd accepts the plugin) and
imports nothing from pytest-bdd. Each result names the feature file, the scenario,
its criterion labels (`@AC1` tags), and the outcome; a scenario outline contributes
one result per example.

Every other test it runs goes under `checks`, by node id and outcome, so a record that
cites tests in `checks:` is proved by the same run (`ubiq.proof`). A test skipped or
broken in setup or teardown is recorded as `skipped` or `error`, never as a pass.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from .scenarios import RESULTS_VERSION, TAG_RE

_RESULTS = pytest.StashKey[list]()
_CHECKS = pytest.StashKey[dict]()
_SCENARIO = pytest.StashKey[dict]()
_ERROR = pytest.StashKey[bool]()
_STEP_ERROR = pytest.StashKey[bool]()


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.getgroup("ubiq").addoption(
        "--ubiq-results", metavar="PATH", default=None,
        help="write Gherkin scenario outcomes as JSON for `ubiq sync github --results`")


def pytest_configure(config: pytest.Config) -> None:
    config.stash[_RESULTS] = []
    config.stash[_CHECKS] = {}
    config.stash[_ERROR] = False


def _labels(*groups: Any) -> list[str]:
    return sorted({label for tags in groups for tag in (tags or ()) for label in TAG_RE.findall("@" + tag)})


@pytest.hookimpl(optionalhook=True)
def pytest_bdd_before_scenario(request: pytest.FixtureRequest, feature: Any, scenario: Any) -> None:
    rule = getattr(scenario, "rule", None)
    callspec = getattr(request.node, "callspec", None)
    params = getattr(callspec, "params", {})
    selected = params.get("_pytest_bdd_example")
    matches = []
    for marker in request.node.iter_markers("parametrize"):
        if len(marker.args) < 2 or marker.args[0] != "_pytest_bdd_example":
            continue
        for index, entry in enumerate(marker.args[1]):
            values: Any = getattr(entry, "values", ())
            if len(values) == 1 and values[0] is selected:
                matches.append((index, [mark.name for mark in entry.marks]))
    example_index, example_tags = matches[0] if len(matches) == 1 else (None, [])
    request.node.stash[_SCENARIO] = {
        "feature": str(Path(feature.filename).resolve()), "scenario": scenario.name,
        "line": scenario.line_number,
        "example_index": example_index,
        "example": params.get("_pytest_bdd_example", {}),
        "labels": _labels(getattr(scenario, "tags", ()), getattr(feature, "tags", ()),
                          getattr(rule, "tags", ()), example_tags)}


@pytest.hookimpl(optionalhook=True)
def pytest_bdd_step_func_lookup_error(request: pytest.FixtureRequest) -> None:
    """A missing step definition is an execution error, not a failed assertion."""
    request.config.stash[_ERROR] = True
    request.node.stash[_STEP_ERROR] = True


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo) -> Any:
    outcome = yield
    report = outcome.get_result()
    if not item.config.getoption("ubiq_results"):
        return
    if report.when != "call" and report.failed:
        item.config.stash[_ERROR] = True
    scenario = item.stash.get(_SCENARIO, None)
    if scenario is None:
        checks = item.config.stash[_CHECKS]
        if report.skipped:
            checks[item.nodeid] = "skipped"
        elif report.failed:
            checks[item.nodeid] = "failed" if report.when == "call" else "error"
        elif report.when == "call":
            checks.setdefault(item.nodeid, "passed")
        return
    if scenario is not None:
        # "failed" is reserved for a scenario that ran and failed; a broken
        # harness (missing step, teardown error) is recorded as "error" so it
        # withholds a pass without being planned as a regression.
        if report.when == "call":
            result = "error" if item.stash.get(_STEP_ERROR, False) else report.outcome
            item.config.stash[_RESULTS].append({**scenario, "test": item.nodeid, "outcome": result})
        elif report.when == "teardown" and report.outcome != "passed":
            for row in item.config.stash[_RESULTS]:
                if row["test"] == item.nodeid and row["outcome"] == "passed":
                    row["outcome"] = "error"


def pytest_collection_finish(session: pytest.Session) -> None:
    if session.testsfailed:
        session.config.stash[_ERROR] = True


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    target = session.config.getoption("ubiq_results")
    if target:
        from .adoption import source_stamp
        root = Path(session.config.rootpath).resolve()
        Path(target).write_text(json.dumps(
            {"version": RESULTS_VERSION, "execution_error": session.config.stash[_ERROR] or exitstatus not in (0, 1),
             "results": session.config.stash[_RESULTS],
             "checks": [{"test": test, "outcome": outcome}
                        for test, outcome in session.config.stash[_CHECKS].items()],
             "source": {"sha256": source_stamp(root, Path(target))}}, indent=2) + "\n",
            encoding="utf-8")
