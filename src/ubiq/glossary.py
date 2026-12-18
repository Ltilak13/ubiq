"""Load a repository's glossary: the records its glossary rules and overlays define.

`load_glossary` needs only the configuration and the namespace, so `ubiq check` and
`ubiq query` load a repository and its dependencies the same way.
"""

from __future__ import annotations

from pathlib import Path

from .config import Config, GlossaryRule
from .files import ScanTrace, expand
from .index import Index
from .records import Glossary, assemble_glossary


def glossary_sources(index: Index, trace: ScanTrace | None = None
                     ) -> tuple[list[Path], list[tuple[Path, GlossaryRule]]]:
    """The overlay files, and each glossary file with the rule that matched it, of `index.config`.

    `load_glossary` reads these files, and `ubiq explain` traces them in `trace`.
    """
    cfg = index.config
    overlay_files = expand(cfg.overlays, cfg.ignore, trace, "overlay", index=index)
    rule_files = [(path, rule) for rule in cfg.glossary
                  for path in expand((rule.glob,), cfg.ignore, trace, "glossary", index=index)]
    return overlay_files, rule_files


def load_glossary(cfg: Config, namespace: str | None = None) -> tuple[Glossary, list[Path]]:
    """The records that the glossary rules and overlays define, and the overlay files.

    Each record takes `namespace`, the name another repository gives this one. The records
    are read through a new `Index` of `cfg`; `read_glossary` reads through a shared one.
    """
    return read_glossary(Index(cfg), namespace)


def read_glossary(index: Index, namespace: str | None = None) -> tuple[Glossary, list[Path]]:
    """`load_glossary` for `index.config`, read through `index`, which the glossary keeps."""
    overlay_files, rule_files = glossary_sources(index)
    sources = [(path, rule.term_field, rule.ns, rule.label, rule.term_from)
               for path, rule in rule_files]
    glossary = assemble_glossary(index.config.root, sources, overlay_files, index.config.term_field,
                                 ref_fields=index.config.ref_fields, index=index)
    for term in glossary.terms:
        term.repository = namespace
    return glossary, overlay_files
