"""The install docs name the `gherkin` extra, and the release-docs script keeps them doing so."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("check_release_docs", ROOT / "scripts/check_release_docs.py")
release_docs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release_docs)


def test_install_docs_name_the_gherkin_extra(tmp_path):
    assert release_docs.check_install_docs(ROOT) == []
    (tmp_path / "README.md").write_text("pip install 'ubiq.git@v1.0.0'\n")
    problems = release_docs.check_install_docs(tmp_path)
    assert problems and "ubiq[gherkin]" in problems[0]


def test_updating_the_pin_keeps_the_extra_in_the_install_line(tmp_path):
    (tmp_path / "README.md").write_text("pip install 'ubiq[gherkin] @ git+https://github.com/Ltilak13/ubiq.git@v1.0.0'\n")
    release_docs.update_pin("1.1.0", tmp_path)
    assert (tmp_path / "README.md").read_text() == (
        "pip install 'ubiq[gherkin] @ git+https://github.com/Ltilak13/ubiq.git@v1.1.0'\n")
    assert release_docs.check_install_docs(tmp_path) == []
