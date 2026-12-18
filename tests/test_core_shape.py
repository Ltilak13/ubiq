"""The core modules keep no branch that cannot run and no value that no code reads."""
from __future__ import annotations

import dataclasses
import inspect

import ubiq.check
import ubiq.scan
import ubiq.scenarios
import ubiq.state_diagram
import ubiq.support_check
import ubiq.symbols


def test_unreferenced_takes_no_modules_it_never_reads():
    assert "modules" not in inspect.signature(ubiq.symbols._unreferenced).parameters


def test_a_delimiter_states_every_field_and_its_qualified_pattern_is_never_none():
    fields = {field.name: field for field in dataclasses.fields(ubiq.scan.Delimiter)}
    assert fields["qualified"].type == "re.Pattern"
    assert all(field.default is dataclasses.MISSING for field in fields.values())


def test_restated_values_reads_the_document_without_a_fallback_parse():
    assert not hasattr(ubiq.check, "interpret")


def test_the_tolerant_feature_reader_returns_only_its_scenarios():
    found = ubiq.scenarios._tolerant_declarations("Feature: f\n  Scenario: s\n")
    assert [scenario.name for scenario in found] == ["s"]


def test_support_check_builds_diagnostics_without_a_renamed_constructor():
    assert not hasattr(ubiq.support_check, "_diag")


def test_a_state_diagram_renders_from_facts_without_reading_the_record():
    assert list(inspect.signature(ubiq.state_diagram.render).parameters) == ["states", "transitions", "qualified"]
    lines = ubiq.state_diagram.render(["a", "b"], [("a", "b", "go"), ("a", "b", "go")], "x")
    assert lines[-1] == "  S1 --> S2 : go"
    assert lines[2] == "  accDescr: 2 states and 1 transition."


def test_a_delimiter_compiles_from_the_values_config_validated_not_the_raw_mapping():
    assert list(inspect.signature(ubiq.scan.compile_delimiter).parameters) == [
        "pattern", "except_names", "only_known", "ns"]
    delimiter = ubiq.scan.compile_delimiter("/", ["Plugin"], True, ("skill",))
    assert (delimiter.except_names, delimiter.only_known, delimiter.ns) == (frozenset({"plugin"}), True, ("skill",))


def test_config_tests_a_mapping_in_one_helper():
    import ubiq.config
    source = inspect.getsource(ubiq.config)
    assert source.count('expected a mapping"') == 0
    assert [line.strip() for line in source.splitlines() if "not isinstance(" in line and ", dict)" in line] == [
        "if not isinstance(value, dict):", "if not isinstance(user, dict):"]


def test_a_malformed_map_preset_is_invalid_config_with_a_typo_hint():
    import pytest

    from ubiq.config import InvalidConfig, presets
    with pytest.raises(InvalidConfig, match=r"^maps\.steps: unknown setting requird; did you mean required\?$"):
        presets({"steps": {"select": "plan-steps", "owner": "plan", "requird": True}})


def test_each_sync_default_is_stated_once_where_config_reads_it():
    from ubiq.config import SyncSpec
    assert all(field.default is dataclasses.MISSING for field in dataclasses.fields(SyncSpec))
