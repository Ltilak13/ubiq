"""Load a repository's glossary: the records its glossary rules and overlays define.

`load_glossary` needs only the configuration and the namespace, so `ubiq check` and
`ubiq query` load a repository and its dependencies the same way.
"""

from __future__ import annotations

from pathlib import Path

from .config import Config
from .files import expand
from .records import Glossary, assemble_glossary


def load_glossary(cfg: Config, namespace: str | None = None) -> tuple[Glossary, list[Path]]:
    """The records that the glossary rules and overlays define, and the overlay files.

    Each record takes `namespace`, the name another repository gives this one.
    """
    overlay_files = expand(cfg.overlays, cfg.ignore)
    sources = [
        (path, rule.term_field, rule.ns, rule.label, rule.term_from)
        for rule in cfg.glossary
        for path in expand((rule.glob,), cfg.ignore)
    ]
    glossary = assemble_glossary(cfg.root, sources, overlay_files, cfg.term_field, cfg.lenient,
                                 ref_fields=cfg.ref_fields)
    for term in glossary.terms:
        term.repository = namespace
    return glossary, overlay_files
