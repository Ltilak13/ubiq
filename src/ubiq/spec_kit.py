"""Feature-local requirement references in registered Spec Kit records."""

from __future__ import annotations

import re
from collections.abc import Iterable
from pathlib import Path
from typing import TYPE_CHECKING

from .base import Diagnostic
from .markdown import mask, read

if TYPE_CHECKING:
    from .index import Index

REQUIREMENT = re.compile(r"\b(?:FR|NFR)-[0-9]+\b")
DECLARATION = re.compile(r"^\s*[-*+]\s+\*\*((?:FR|NFR)-[0-9]+)\*\*\s*:", re.MULTILINE)


def check(records: Iterable[Path], index: Index) -> list[Diagnostic]:
    """E006 for each requirement that a feature's plan or tasks cite and its spec does not
    declare; the records are read through `index`."""
    root = index.config.root
    features: dict[Path, dict[str, str]] = {}
    for path in records:
        if path.parent.parent != root / "specs" or path.name not in {"spec.md", "plan.md", "tasks.md"}:
            continue
        document = read(path, index)
        features.setdefault(path.parent, {})[path.name] = mask(document.prose, document.comments)

    findings = []
    for directory, files in sorted(features.items()):
        declared = set(DECLARATION.findall(files.get("spec.md", "")))
        for name in ("plan.md", "tasks.md"):
            for number, line in enumerate(files.get(name, "").splitlines(), 1):
                for ref in dict.fromkeys(REQUIREMENT.findall(line)):
                    if ref not in declared:
                        findings.append(Diagnostic("E006", f"{ref} is not declared in this feature's spec.md",
                                                   directory / name, number))
    return findings
