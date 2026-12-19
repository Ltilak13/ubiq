"""The sync keeps one definition of each idea: structural checks on its modules."""
from __future__ import annotations

import ast
import dataclasses
from pathlib import Path

import ubiq
from ubiq.tracking.sync import Desired

SRC = Path(ubiq.__file__).parent


def _names(module: str) -> set[str]:
    """The names a module defines at its top level: functions, classes, and assignments."""
    tree = ast.parse(_source(module))
    found: set[str] = set()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            found.add(node.name)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            found.update(t.id for t in targets if isinstance(t, ast.Name))
    return found


def test_the_sync_has_no_one_line_wrappers_for_attention_stacks_printing_or_feature_paths():
    assert not {"_attention", "_stack_of", "_print_plan", "_feature_path", "FIRST_ONLY"} & _names("tracking.sync")


def test_a_desired_item_derives_its_close_reason_from_deferred():
    assert "close_reason" not in {f.name for f in dataclasses.fields(Desired)}


def _source(module: str) -> str:
    return (SRC / f"{module.replace('.', '/')}.py").read_text(encoding="utf-8")


def test_only_landed_spells_the_step_marker_and_the_issue_fields_of_a_pull_request():
    for module in ("tracking.sync", "tracking.ready", "proof", "tracking.github"):
        text = _source(module)
        assert "ubiq-plan: {" not in text and "_record_marker('plan'" not in text, module
        assert "'keyword_closes', 'closing_intent'" not in text, module


def test_only_landed_filters_the_closed_pull_requests_that_landed_a_step():
    assert all("landed.landed(" not in _source(module) for module in ("tracking.sync", "tracking.ready"))


def test_only_proof_maps_each_step_to_whether_it_is_proved():
    assert all("(p['name'], step): bool(" not in _source(module) for module in ("tracking.sync", "tracking.ready"))


def test_the_label_prefix_is_a_setting_of_the_run_not_of_each_desired_item():
    import inspect

    from ubiq.tracking.sync import (
        PlanOptions,
        decision_desired,
        feature_desired,
        goal_desired,
        plan_desired,
        plan_issue_desired,
    )
    assert "label_prefix" not in {f.name for f in dataclasses.fields(Desired)}
    for function in (goal_desired, plan_desired, plan_issue_desired, decision_desired, feature_desired):
        assert "label_prefix" not in inspect.signature(function).parameters, function.__name__
    assert PlanOptions().label_prefix == "priority: "


def test_one_parser_reads_the_step_spans_of_a_plan():
    assert "startswith('steps:')" not in _source("tracking.github")
    assert _source("tracking.landed").count("startswith('steps:')") == 1


def test_open_and_closed_pull_requests_build_their_shared_fields_once():
    assert _source("tracking.github").count("'mentions': _body_numbers(") == 1


def test_the_snapshot_carries_the_tracked_records_once_and_plan_derives_their_stacks():
    from ubiq.tracking.sync import Snapshot
    assert not {"Stack", "record_stacks"} & _names("tracking.sync")
    assert "stacks" not in {f.name for f in dataclasses.fields(Snapshot)}


def test_one_table_classifies_each_action_for_drift_and_the_reports():
    assert not {"NOTES", "REPORT_ONLY", "_report_unbacked", "_report_stale"} & _names("tracking.sync")
    from ubiq.tracking.sync import drift
    notes = [{"action": name, "plan": "p", "step": "s", "reason": "r"}
             for name in ("plan-complete", "contested-step", "proposed-plan-proved")]
    assert drift(notes) == [] and "'noop'" not in ast.get_source_segment(
        _source("tracking.sync"), next(n for n in ast.parse(_source("tracking.sync")).body
                              if isinstance(n, ast.FunctionDef) and n.name == "drift"))


def test_the_record_prs_mode_lives_in_landed_and_reads_github_through_public_methods():
    assert not {"_record_prs", "_proof_commits", "_adds_lines", "_commit_pulls", "_stacked_source"} & _names("tracking.sync")
    assert "record_prs" in _names("tracking.landed")
    for module in ("tracking.sync", "tracking.landed"):
        assert "github._" not in _source(module), module
    plan_run = next(n for n in ast.parse(_source("tracking.sync")).body if isinstance(n, ast.FunctionDef) and n.name == "_plan_run")
    assert ast.unparse(plan_run.returns) == "tuple[list[Action], list[Pull]]"
