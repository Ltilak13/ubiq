"""The bundled skills install together without repository-level documentation."""

import shutil
from pathlib import Path

import pytest

from ubiq.config import load_config
from ubiq.index import Index
from ubiq.markdown import doc_link_path, read

ROOT = Path(__file__).resolve().parents[1]


def bundled_skills() -> list[str]:
    """The skills the repository's skill catalog lists, from its glob and no typed list."""
    config = load_config(ROOT)
    globs = [glob for spec in config.catalogs for glob in spec.glob
             if glob.pattern.startswith("skills/")]
    assert [glob.pattern for glob in globs] == ["skills/*/SKILL.md"]
    return sorted(path.parent.name for glob in globs for path in glob.walk(config.ignore, index=Index(config)))


@pytest.mark.repo
def test_installed_skill_documentation_links(tmp_path):
    source = ROOT / "skills"
    installed = tmp_path / "installed"
    for name in (*bundled_skills(), "references"):
        shutil.copytree(source / name, installed / name)

    index = Index(load_config(installed))
    for document in installed.rglob("*.md"):
        for _, _, link in read(document, index).links:
            target = doc_link_path(document, link)
            if target is not None:
                assert target.is_relative_to(installed), (document, link)
                assert target.is_file(), (document, link)


@pytest.mark.repo
def test_bundled_skills_follow_the_skill_glob():
    """The skills the glob matches are the skills the tree ships, each named for its folder."""
    skills = bundled_skills()
    assert skills
    shipped = sorted(p.name for p in (ROOT / "skills").iterdir() if (p / "SKILL.md").is_file())
    assert skills == shipped
    for name in skills:
        head = (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8").split("---")[1]
        assert f"\nname: {name}\n" in f"\n{head}\n", name


@pytest.mark.repo
def test_bundled_skills_are_four_and_upgrade_is_folded():
    """upgrade-ubiq folded into maintain-ubiq, so no glob match, folder, or overlay is left.

    The name is cited by plan init-apply; the count of four now comes from the glob, not a list.
    """
    assert "upgrade-ubiq" not in bundled_skills()
    assert not (ROOT / "skills/upgrade-ubiq").exists()
    assert not (ROOT / ".ubiq/overlays/upgrade-ubiq.md").exists()


@pytest.mark.repo
def test_skills_link_bundled_skills_by_file():
    """Bundled skills name each other with a SKILL.md link, which readers can click."""
    source = ROOT / "skills"
    for document in source.rglob("*.md"):
        assert "[[skill:" not in document.read_text(encoding="utf-8"), document
