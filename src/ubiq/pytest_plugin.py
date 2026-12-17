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

It works under pytest-xdist (`-n`): each test's report carries what its process saw, the
process that owns the session collects the reports, and only that process writes the file.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from .adoption import source_stamp
from .scenarios import RESULTS_VERSION, TAG_RE

_COLLECTOR = pytest.StashKey["_Collector"]()
_SCENARIO = pytest.StashKey[dict]()
_STEP_ERROR = pytest.StashKey[bool]()


class _Collector:
    """The results of one session, built from test reports alone.

    A report is all that reaches the xdist controller from a worker, so every fact here
    comes from one, and a single process and a controller collect the same results.
    """

    def __init__(self) -> None:
        self.results: list[dict] = []
        self.checks: dict[str, str] = {}
        self.error = False

    def pytest_collectreport(self, report: pytest.CollectReport) -> None:
        if report.failed:
            self.error = True

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        if report.when != "call" and report.failed:
            self.error = True
        step_error = getattr(report, "ubiq_step_error", False)
        if step_error:
            self.error = True
        scenario = getattr(report, "ubiq_scenario", None)
        if scenario is None:
            if report.skipped:
                self.checks[report.nodeid] = "skipped"
            elif report.failed:
                self.checks[report.nodeid] = "failed" if report.when == "call" else "error"
            elif report.when == "call":
                self.checks.setdefault(report.nodeid, "passed")
            return
        # "failed" is reserved for a scenario that ran and failed; a broken
        # harness (missing step, teardown error) is recorded as "error" so it
        # withholds a pass without being planned as a regression.
        if report.when == "call":
            result = "error" if step_error else report.outcome
            self.results.append({**scenario, "test": report.nodeid, "outcome": result})
        elif report.when == "teardown" and report.outcome != "passed":
            for row in self.results:
                if row["test"] == report.nodeid and row["outcome"] == "passed":
                    row["outcome"] = "error"

    @pytest.hookimpl(optionalhook=True)
    def pytest_testnodedown(self, node: Any, error: Any) -> None:
        """An xdist worker that crashed, or saw an error outside any report, taints the run."""
        if error or getattr(node, "workeroutput", {}).get("ubiq_error", False):
            self.error = True


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.getgroup("ubiq").addoption(
        "--ubiq-results", metavar="PATH", default=None,
        help="write Gherkin scenario outcomes as JSON for `ubiq sync github --results`")


def pytest_configure(config: pytest.Config) -> None:
    if config.getoption("ubiq_results"):
        collector = _Collector()
        config.stash[_COLLECTOR] = collector
        config.pluginmanager.register(collector, "ubiq-results-collector")


def _is_worker(config: pytest.Config) -> bool:
    return hasattr(config, "workerinput")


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
    request.node.stash[_STEP_ERROR] = True


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo) -> Any:
    """Put what the item knows on its report, which xdist sends to the controller."""
    outcome = yield
    if _COLLECTOR not in item.config.stash:
        return
    report = outcome.get_result()
    scenario = item.stash.get(_SCENARIO, None)
    if scenario is not None:
        report.ubiq_scenario = scenario
    if item.stash.get(_STEP_ERROR, False):
        report.ubiq_step_error = True


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    collector = session.config.stash.get(_COLLECTOR, None)
    if collector is None:
        return
    if _is_worker(session.config):
        session.config.workeroutput["ubiq_error"] = collector.error  # type: ignore[attr-defined]
        return
    target = session.config.getoption("ubiq_results")
    root = Path(session.config.rootpath).resolve()
    Path(target).write_text(json.dumps(
        {"version": RESULTS_VERSION, "execution_error": collector.error or exitstatus not in (0, 1),
         "results": collector.results,
         "checks": [{"test": test, "outcome": outcome} for test, outcome in collector.checks.items()],
         "source": {"sha256": source_stamp(root, Path(target))}}, indent=2) + "\n",
        encoding="utf-8")
