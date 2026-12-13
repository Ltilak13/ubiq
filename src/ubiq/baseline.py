"""Which side of a generated view changed: the view, its frontmatter, or both.

Decision 0021 (view-baseline) keeps a view's baseline, the facts it showed when ubiq last
wrote it or adopted an edit from it, as a digest in the view's opening marker:

    <!-- ubiq:map preset=steps base=3f1c0a9b2e47 -->

A run compares three digests: the facts the view shows as written (V), the facts
frontmatter generates now (F), and the baseline (B). `verdict` names what follows.
The digest covers facts, not text, so a layout edit inside a block changes nothing.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from .base import display_path

Fact = Sequence[str]


class Verdict(Enum):
    CURRENT = "current"        # the view shows what frontmatter generates
    FORWARD = "forward"        # frontmatter changed: regenerate the view
    ADOPT = "adopt"            # the view was edited: carry the edit into frontmatter
    CONFLICT = "conflict"      # both changed and disagree: write nothing


def digest(facts: Iterable[Fact]) -> str:
    """The first 12 hex digits of the SHA-256 of the facts, deduplicated and sorted, as compact JSON."""
    canonical = json.dumps(sorted({tuple(fact) for fact in facts}), separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:12]


def verdict(view: str, generated: str, base: str | None) -> Verdict:
    """What a run does with a view whose facts digest to `view`, when frontmatter's digest to
    `generated` and the view's baseline is `base` (None when the view has none)."""
    if view == generated:
        return Verdict.CURRENT
    if base is None or view == base:
        return Verdict.FORWARD
    if generated == base:
        return Verdict.ADOPT
    return Verdict.CONFLICT


@dataclass(frozen=True)
class Problem:
    """Why a run that adopts view edits writes nothing: a location and what is wrong there."""

    path: Path
    line: int
    message: str

    def render(self, root: Path) -> str:
        return f"{display_path(self.path, root.resolve(), resolve=True)}:{self.line}: {self.message}"
