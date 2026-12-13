"""`load_config` stores the maps presets and the adoption section parsed, not as raw mappings."""

from ubiq.config import AdoptionSpec, Preset, load_config


def test_maps_and_adoption_are_parsed_on_the_config(tmp_path):
    (tmp_path / "ubiq.yaml").write_text(
        "maps:\n  steps:\n    select: plan-steps\n    owner: plan\n"
        "adoption:\n  readme: README.md\n  goal: docs/goal.md\n  finished: [observed]\n",
        encoding="utf-8")
    config = load_config(tmp_path)
    assert [type(preset) for preset in config.maps] == [Preset]
    assert config.maps[0].name == "steps"
    assert config.adoption == AdoptionSpec("README.md", "docs/goal.md", ("observed",))


def test_absent_sections_are_empty(tmp_path):
    config = load_config(tmp_path)
    assert config.maps == ()
    assert config.adoption is None
