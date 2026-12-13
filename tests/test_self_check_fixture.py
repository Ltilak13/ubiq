"""The suite checks and builds this checkout once per session, not once per test."""

import re
from pathlib import Path

import pytest

TESTS = Path(__file__).resolve().parent
LIVE = ["test_ubiq.py", "test_decision_records.py", "test_plan_records.py",
        "test_goal_governance.py", "scenarios/test_goal_scenarios.py"]


@pytest.mark.parametrize("name", ["repo_check", "repo_build"])
def test_the_self_check_fixtures_are_session_scoped_and_shared(request, name):
    first = request.getfixturevalue(name)
    assert request.getfixturevalue(name) is first
    defs = request._fixturemanager.getfixturedefs(name, request._pyfuncitem)
    assert defs and defs[-1].scope == "session"


@pytest.mark.repo
@pytest.mark.parametrize("name", LIVE)
def test_tests_of_the_live_checkout_use_the_shared_fixtures(name):
    source = (TESTS / name).read_text()
    assert not re.search(r"main\(\[\s*['\"]check['\"],\s*['\"]--root['\"],\s*str\(ROOT\)", source)
    assert not re.search(r"\bbuild\(\s*(ROOT|GOALS\.parents\[1\])\s*\)", source)
    assert not re.search(r"\bcheck\(adoption_build\.config\.root\)", source)
