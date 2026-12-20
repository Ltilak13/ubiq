"""Decision records: the cross-record checks and the generated index.

A decision record (`docs/decisions/NNNN-name.md`, bound to `.ubiq/schemas/decision.yaml`)
is validated one file at a time by its schema. This module checks what a schema
cannot see across files, and generates the list of decisions that the map shows as
"Decisions so far":

- A `superseded` decision is named by exactly one other decision's `supersedes`, and a
  decision that supersedes another one is not itself `proposed`.
- A `rejected` decision is named by exactly one `accepted` or `superseded` decision's `rejects`, and a
  `rejects` target has status `rejected` (E009; a missing target is E006).
- The index block between `INDEX_START` and `INDEX_END` in the decisions README equals
  what the records generate. It lists only decided decisions (`LISTED_STATUSES`), so a pull
  request that proposes a decision does not change the README. `ubiq maps --write` rewrites it; `ubiq check` reports
  a stale block as E009 at the marker.

The block is plain Markdown in a repository file. Mirroring it into the body of a
tracking issue is a later step and needs one more fact in `ubiq.tracking.sync.FACTS`.
"""
from __future__ import annotations

import os
import re
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from .base import Diagnostic, LoadError, display_path
from .blocks import Pair
from .index import Index
from .readme_lists import HEADER, ReadmeList, Rewrite
from .schemas import RecordError, RecordFile, record_files, record_paths

INDEX = Pair("ubiq-decisions")
INDEX_START = INDEX.start
INDEX_END = INDEX.end
LIST = ReadmeList("decision", "decision", INDEX)


def decision_record(file: RecordFile) -> dict[str, Any]:
    """A decision record's fields, its repository path, its file, and the `RecordFile` it was
    read from (`record`), which knows each field's line; raises `RecordError`."""
    return {"name": file.require("name", str), "question": file.require("question"),
            "status": file.require("status", str), "decided": str(file.require("decided")),
            "by": file.require("by"), "options": list(file.require("options", list)),
            "outcome": list(file.require("outcome", list)),
            "supersedes": file.data.get("supersedes", ""), "rejects": file.data.get("rejects", ""),
            "closes": file.data.get("closes", True), "built": file.data.get("built", False),
            "path": file.relative, "file": file.path, "record": file}


def load_decisions(index: Index) -> list[dict[str, Any]]:
    """Readable decision records in file order. Unreadable or malformed ones are skipped (E005/E009 report them)."""
    found = []
    for file in record_files(index, "decision", skip_unreadable=True):
        try:
            found.append(decision_record(file))
        except RecordError:
            continue
    return found


def replacements(decisions: Sequence[Mapping[str, Any]]) -> dict[str, str]:
    """Decision name -> the name of the decision that supersedes it."""
    return {d["supersedes"]: d["name"] for d in decisions if d["supersedes"]}


# A decision that rejects another keeps rejecting it after a later decision supersedes it.
REJECTER_STATUSES = ("accepted", "superseded")


def rejecters(decisions: Sequence[Mapping[str, Any]]) -> dict[str, str]:
    """Decision name -> the name of the accepted or superseded decision that rejects it."""
    return {d["rejects"]: d["name"] for d in decisions
            if d.get("rejects") and d["status"] in REJECTER_STATUSES}


# The statuses the list shows. A proposed decision has no row, so proposing one does not edit the
# README, and only an acceptance adds a row (decision 0038).
LISTED_STATUSES = ("accepted", "superseded", "rejected")


def index_rows(decisions: Sequence[Mapping[str, Any]], directory: Path) -> list[str]:
    """The lines between the markers, in file order, each decided decision a relative link from `directory`.

    A proposed decision has no row. `Built` says whether an accepted decision's outcome exists."""
    replaced = {**rejecters(decisions), **replacements(decisions)}
    files = {d["name"]: Path(d["file"]) for d in decisions}

    def link(name: str) -> str:
        return f"[{name}]({os.path.relpath(files[name], directory).replace(os.sep, '/')})"

    rows = [HEADER, "",
            "| Decision | Question | Status | Decided | Built |", "| --- | --- | --- | --- | --- |"]
    for d in decisions:
        if d["status"] not in LISTED_STATUSES:
            continue
        status = d["status"] + (f" by {link(replaced[d['name']])}" if d["name"] in replaced else "")
        built = ("yes" if d.get("built", False) else "no") if d["status"] == "accepted" else "-"
        rows.append(f"| {link(d['name'])} | #{d['question']} | {status} | {d['decided']} | {built} |")
    return rows


def index_path(index: Index) -> Path | None:
    """The README beside the decision records, which holds the generated block; None when no
    `sync.records` glob selects a decision."""
    return LIST.path(index)


def render_index(text: str, decisions: Sequence[Mapping[str, Any]], directory: Path) -> str | None:
    """`text` with its block's lines replaced, or None when it does not have exactly one readable block.

    `directory` is the folder of the README that holds `text`, which the links are relative to."""
    return LIST.render(text, index_rows(decisions, directory))


def decision_diagnostics(index: Index) -> list[Diagnostic]:
    """E009 for a broken supersession and for a missing or stale index block."""
    decisions = load_decisions(index)
    if not decisions:
        return []
    found: list[Diagnostic] = []
    by_name = {d["name"]: d for d in decisions}
    replaced = replacements(decisions)
    claimed: dict[str, list[str]] = {}
    for d in decisions:
        if d["supersedes"]:
            claimed.setdefault(d["supersedes"], []).append(d["name"])
    for name, claimers in sorted(claimed.items()):
        if len(claimers) > 1:
            found.append(Diagnostic("E009", f"decision '{name}' is superseded by more than one decision: "
                                            f"{', '.join(sorted(claimers))}", by_name[claimers[0]]["file"]))
    for d in decisions:
        if d["supersedes"] == d["name"]:
            found.append(Diagnostic("E009", "a decision cannot supersede itself", d["file"]))
        elif d["supersedes"] in by_name and by_name[d["supersedes"]]["status"] != "superseded":
            found.append(Diagnostic(
                "E009", f"supersedes '{d['supersedes']}', whose status is "
                        f"'{by_name[d['supersedes']]['status']}', not 'superseded'", d["file"]))
        if d["status"] == "superseded" and d["name"] not in replaced:
            found.append(Diagnostic("E009", "status is superseded but no decision supersedes it", d["file"]))
    found.extend(_rejection_diagnostics(decisions, by_name))
    readme = index_path(index)
    if readme is None:
        return found
    text = index.entry(readme).text
    if isinstance(text, LoadError):
        return found
    want = render_index(text, decisions, readme.parent)
    if want is None:
        found.append(Diagnostic("E009", f"{readme.name} needs one generated decision list between "
                                        f"{INDEX_START} and {INDEX_END}", readme))
    elif want != text:
        found.append(Diagnostic("E009", "the generated decision list is out of date; "
                                        "run `ubiq maps --write`", readme,
                                INDEX.parse(text)[0].line))
    return found


def cited_proposed_diagnostics(index: Index, documents: Iterable[Path]) -> list[Diagnostic]:
    """W022 for a `proposed` decision that a document links as the rule.

    Decision, plan, and goal records are not such documents: they discuss decisions that are
    still open, and neither is the decisions README, whose generated list links every record. Any other document in `documents` that links the record's file treats it as
    settled, so accept the decision or take the link out."""
    pending = [d for d in load_decisions(index) if d["status"] == "proposed"]
    if not pending:
        return []
    records = {path.resolve() for kind in ("decision", "plan", "goal")
               for path in record_paths(index, kind, skip_unreadable=True)}
    if (readme := index_path(index)) is not None:
        records.add(readme.resolve())
    found: list[Diagnostic] = []
    for document in documents:
        if document.resolve() in records:
            continue
        text = index.entry(document).text
        if isinstance(text, LoadError):
            continue
        for d in pending:
            if re.search(rf"\]\([^)\s]*{re.escape(d['file'].name)}", text):
                found.append(Diagnostic(
                    "W022", f"decision {d['name']} is proposed but {display_path(document, index.config.root)} "
                            f"cites it as the rule; accept the decision or drop the link", d["file"],
                    d["record"].line("status")))
    return found


def _rejection_diagnostics(decisions: Sequence[Mapping[str, Any]],
                           by_name: Mapping[str, Mapping[str, Any]]) -> list[Diagnostic]:
    """E009 where `rejects` and `status: rejected` disagree. A missing target is E006, from the schema."""
    found: list[Diagnostic] = []
    claimed: dict[str, list[str]] = {}
    for d in decisions:
        target = d["rejects"]
        if not target:
            continue
        line = d["record"].line("rejects")
        if target == d["name"]:
            found.append(Diagnostic("E009", "a decision cannot reject itself", d["file"], line))
        elif target in by_name and by_name[target]["status"] != "rejected":
            found.append(Diagnostic("E009", f"rejects '{target}', whose status is "
                                            f"'{by_name[target]['status']}', not 'rejected'", d["file"], line))
        if d["status"] in REJECTER_STATUSES:
            claimed.setdefault(target, []).append(d["name"])
    for d in decisions:
        if d["status"] != "rejected":
            continue
        claimers = claimed.get(d["name"], [])
        line = d["record"].line("status")
        if not claimers:
            found.append(Diagnostic("E009", "status is rejected but no accepted or superseded decision rejects it",
                                    d["file"], line))
        elif len(claimers) > 1:
            found.append(Diagnostic("E009", f"decision '{d['name']}' is rejected by more than one decision: "
                                            f"{', '.join(sorted(claimers))}", d["file"], line))
    return found


def generated(index: Index) -> list[Rewrite]:
    """The README that holds the generated decision list and how `ubiq maps` rewrites it; none without
    decision records. The rewrite returns None when the README does not have exactly one block."""
    return LIST.generated(index, load_decisions(index), index_rows, optional=False)
