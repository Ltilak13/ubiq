"""The glossary loads from its own module, with the configuration and namespace as inputs."""

import ast
import inspect
from pathlib import Path

from test_ubiq import REC_SESSION, make_repo

from ubiq import glossary
from ubiq.config import load_config


def test_load_glossary_takes_only_the_configuration_and_the_namespace():
    assert list(inspect.signature(glossary.load_glossary).parameters) == ["cfg", "namespace"]


def test_the_glossary_module_does_not_import_build():
    tree = ast.parse(Path(glossary.__file__).read_text())
    imported = {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    assert "build" not in imported


def test_each_loaded_record_takes_the_namespace(tmp_path):
    make_repo(tmp_path, {"session.md": REC_SESSION}, {"README.md": "A session.\n"})
    cfg = load_config(tmp_path)
    loaded, overlays = glossary.load_glossary(cfg, "upstream")
    assert overlays == []
    assert [(t.term, t.repository) for t in loaded.terms] == [("session", "upstream")]
    assert [t.repository for t in glossary.load_glossary(cfg)[0].terms] == [None]
