"""apply-ubiq runs `ubiq init`, reviews it, and makes only the judgment calls (plan init-apply)."""

import json
import re
from pathlib import Path

import yaml

from ubiq.build import build
from ubiq.check import run_checks

SKILL = Path(__file__).resolve().parents[1] / "skills/apply-ubiq/SKILL.md"


def yaml_fences(text):
    return [yaml.safe_load(body) for body in re.findall(r"```yaml\n(.*?)```", text, re.DOTALL)]


def paragraph(text, needle):
    return next(p for p in text.split("\n\n") if needle in p)


def test_apply_ubiq_runs_init_and_restates_no_starter_config():
    text = SKILL.read_text(encoding="utf-8")
    assert "ubiq init" in text
    for fence in yaml_fences(text):
        if isinstance(fence, dict):
            assert not {"glossary", "docs", "overlays", "ignore"} & fence.keys(), fence


def test_apply_ubiq_catalog_example_reads_a_real_plugin_manifest(tmp_path):
    catalogs = next(f["catalogs"] for f in yaml_fences(SKILL.read_text(encoding="utf-8"))
                    if isinstance(f, dict) and "catalogs" in f)
    for name in ("tdd", "grill"):
        (tmp_path / "skills" / name).mkdir(parents=True)
        (tmp_path / "skills" / name / "SKILL.md").write_text(f"---\nname: {name}\n---\nBody.\n")
    manifest = tmp_path / ".claude-plugin/marketplace.json"
    manifest.parent.mkdir()

    def errors(plugins):
        manifest.write_text(json.dumps({"name": "m", "owner": {"name": "o"}, "plugins": plugins}))
        (tmp_path / "ubiq.yaml").write_text(yaml.safe_dump({
            "glossary": [{"glob": "skills/*/SKILL.md", "term_field": "name", "ns": "skill"}],
            "docs": [], "catalogs": catalogs}))
        built = build(tmp_path)
        return [d.code for d in built.diagnostics + run_checks(
            built.glossary, built.refs, built.config.external_id_patterns) if d.is_error]

    listed = [{"name": n, "source": f"./skills/{n}", "description": "d"} for n in ("tdd", "grill")]
    assert errors(listed) == []
    assert errors(listed[:1]) == ["E007"]


def test_apply_ubiq_offers_unlinked_mentions_only_to_owners_who_want_prose_links():
    offer = paragraph(SKILL.read_text(encoding="utf-8"), "unlinked_mentions: warn")
    assert "links in their prose" in offer
    assert "38" in offer and "1,731" in offer
    assert "hundreds" not in offer
