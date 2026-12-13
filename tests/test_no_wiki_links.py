"""This repository links a term with a Markdown link to its record, which GitHub opens (AGENTS.md)."""
from pathlib import Path

import pytest

from conftest import REPO_ROOT

# A bundled skill installs into other repositories, where a link to this glossary would leave the install.
INSTALLED = "skills/"


@pytest.mark.repo
def test_no_document_of_this_repository_references_a_term_with_a_wiki_link(repo_build):
    wiki = sorted({f"{Path(ref.file).resolve().relative_to(REPO_ROOT).as_posix()}:{ref.line} {ref.raw}"
                   for item in repo_build.composition() for ref in item.refs if ref.policy.name == "wiki"})
    assert [found for found in wiki if not found.startswith(INSTALLED)] == []
