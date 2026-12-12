"""The bundled skills install together without repository-level documentation."""

import shutil
from pathlib import Path

import pytest

from ubiq.config import load_config
from ubiq.index import Index
from ubiq.markdown import doc_link_path, read


@pytest.mark.repo
def test_installed_skill_documentation_links(tmp_path):
    source = Path(__file__).resolve().parents[1] / "skills"
    installed = tmp_path / "installed"
    for name in ("apply-ubiq", "compose-ubiq", "maintain-ubiq", "track-work", "references"):
        shutil.copytree(source / name, installed / name)

    index = Index(load_config(installed))
    for document in installed.rglob("*.md"):
        for _, _, link in read(document, index).links:
            target = doc_link_path(document, link)
            if target is not None:
                assert target.is_relative_to(installed), (document, link)
                assert target.is_file(), (document, link)


@pytest.mark.repo
def test_bundled_skills_are_four_and_upgrade_is_folded():
    """upgrade-ubiq folded into maintain-ubiq; the catalog and the tree ship the other four."""
    import json

    root = Path(__file__).resolve().parents[1]
    expected = ["apply-ubiq", "compose-ubiq", "maintain-ubiq", "track-work"]
    catalog = json.loads((root / ".ubiq/catalogs/skills.json").read_text(encoding="utf-8"))
    assert catalog["skills"] == [f"skills/{name}" for name in expected]
    assert sorted(p.name for p in (root / "skills").iterdir() if (p / "SKILL.md").is_file()) == expected
    assert not (root / "skills/upgrade-ubiq").exists()
    assert not (root / ".ubiq/overlays/upgrade-ubiq.md").exists()


@pytest.mark.repo
def test_skills_link_bundled_skills_by_file():
    """Bundled skills name each other with a SKILL.md link, which readers can click."""
    source = Path(__file__).resolve().parents[1] / "skills"
    for document in source.rglob("*.md"):
        assert "[[skill:" not in document.read_text(encoding="utf-8"), document
