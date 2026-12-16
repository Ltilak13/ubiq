"""Derive an adoption view from repository observations and optional scenario results."""
from __future__ import annotations

import hashlib
import json
import os
import re
from collections import Counter
from pathlib import Path
from typing import TYPE_CHECKING, Any

import yaml

from . import coverage, readmes
from .blocks import Pair, replace
from .checked_lists import LIST
from .checked_outlines import OUTLINE
from .checked_tables import TABLE
from .checked_task_lists import TASKS
from .config import AdoptionSpec
from .mermaid import GRAPH
from .plan import load_features
from .proof import all_cited
from .query import select
from .revision import run_git
from .scenarios import load_results, parse
from .schemas import read_frontmatter
from .sync import desired_from_config, tracked_kinds_and_records
from .table_keys import keyed

if TYPE_CHECKING:
    from .build import Build
    from .index import Index

SECTION = Pair("ubiq:adoption")

# What each observation count counts; a feature without a unit is a yes/no observation.
UNITS = {
    "criterion-scenarios": "scenario files", "cited-tests": "cited tests", "github-sync": "synced records",
    "decision-records": "decision records", "plan-records": "plan records", "tracking-fields": "tracked records",
    "query": "records", "record-graphs": "records", "graph-blocks": "files with graph blocks",
    "checked-tables": "files with checked tables", "checked-lists": "files with checked lists",
    "checked-task-lists": "files with checked task lists", "checked-outlines": "files with checked outlines",
    "table-keys": "files with keyed tables", "scope-review": "CI scope-review steps",
    "cross-repository-composition": "external references and dependencies", "change-review": "CI compare steps",
    "glossary": "terms", "catalogs": "catalog references", "field-refs": "field references",
    "id-references": "ID references", "markdown-references": "Markdown references",
    "field-links": "value references", "composition-edges": "edges", "overlays": "overlay sources",
    "frontmatter-schemas": "schemas", "symbol-records": "symbol coverage rules",
    "restated-values": "restated-value rules",
}


def source_stamp(root: Path, exclude: Path | None = None) -> str | None:
    """Hash the source contents, including untracked inputs, without trusting dates."""
    try:
        proc = run_git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
    except OSError:
        return None
    if proc.returncode:
        return None
    digest = hashlib.sha256()
    for raw in sorted(set(proc.stdout.split(b"\0")) - {b""}):
        path = root / os.fsdecode(raw)
        if exclude is not None and path.resolve() == exclude.resolve():
            continue
        if path.is_symlink():
            digest.update(raw + b"\0link\0" + os.fsencode(os.readlink(path)))
            continue
        if not path.is_file():
            digest.update(raw + b"\0deleted\0")
            continue
        try:
            digest.update(raw + b"\0" + hashlib.sha256(path.read_bytes()).digest())
        except OSError:
            return None
    return digest.hexdigest()


def criterion_inventory(root: Path, goal: Path, shipped: set[str],
                        index: Index) -> tuple[dict, list[str]]:
    """Validate the one-to-one relation between shipped features and criteria, reading through `index`."""
    criteria = read_frontmatter(goal, index)[0].get("criteria")
    if not isinstance(criteria, dict) or any(not isinstance(c, dict) for c in criteria.values()):
        raise ValueError(f"{goal}: expected a mapping of criteria")
    names = [c["adopts"] for c in criteria.values() if isinstance(c.get("adopts"), str)]
    counts = Counter(names)
    errors = [f"duplicate criterion: {name}" for name, count in counts.items() if count != 1]
    errors += [f"missing criterion: {name}" for name in sorted(shipped - set(names))]
    errors += [f"unknown or unshipped criterion: {name}" for name in sorted(set(names) - shipped)]
    errors += [f"{label}: missing feature relation" for label, c in criteria.items()
               if not isinstance(c.get("adopts"), str)]
    return criteria, errors


def criterion_proofs(root: Path, goal: Path, criteria: dict, results: Path, raw: dict | None = None) -> dict:
    """Accept exactly one result for the one declared scenario for each criterion.
    `raw` is the parsed results file, read from `results` when omitted."""
    if raw is None:
        raw = json.loads(results.read_text())
    feature = goal.with_suffix(".feature")
    cases = parse(feature.read_text())
    outcomes = load_results(results, root)
    proofs: dict[str, tuple[str, str | None]] = {}
    for label, criterion in criteria.items():
        matched = [s for s in cases if label in s.labels]
        found = [r for r in raw.get("results", []) if Path(r["feature"]).resolve() == feature.resolve()
                 and label in r.get("labels", [])]
        key = (feature.relative_to(root).as_posix(), label)
        if criterion.get("scenario") is not True or len(matched) != 1:
            proofs[label] = ("unavailable", "expected exactly one scenario")
        elif len(found) != 1 or found[0].get("scenario") != matched[0].name:
            proofs[label] = ("unavailable", "scenario result missing or duplicated")
        elif outcomes.get(key) != "passed":
            proofs[label] = ("failed", "scenario did not pass")
        else:
            proofs[label] = ("passed", None)
    return proofs


def _criteria(root: Path, config: AdoptionSpec | None, shipped: set[str], index: Index) -> tuple[dict, list[str]]:
    if not config or not config.goal:
        return {}, []
    criteria, errors = criterion_inventory(root, root / config.goal, shipped, index)
    return {c["adopts"]: (label, c) for label, c in criteria.items()
            if isinstance(c.get("adopts"), str)}, errors


def _configured(settings, dotted: str) -> bool:
    for part in dotted.split("."):
        if not isinstance(settings, dict) or settings.get(part) in (None, [], {}, ""):
            return False
        settings = settings[part]
    return True


def measure(built: Build, *, results: Path | None = None) -> dict:
    """Measure the repository; absence of an observation is not proof of non-use."""
    cfg, root, glossary, index = built.config, built.config.root, built.glossary, built.index
    raw = yaml.safe_load(_text(index, root / "ubiq.yaml")) or {}
    own_features = root / "src/ubiq/features"
    upstream = next((d for d in cfg.edges.external if d.name == "ubiq" and
                     (d.path / "src/ubiq/features").is_dir()), None)
    feature_dir = own_features if own_features.is_dir() else upstream.path / "src/ubiq/features" if upstream else None
    features = [f for f in (load_features(feature_dir, index=built.index) if feature_dir else load_features(index=built.index)) if f.status == "shipped"]
    criteria, errors = _criteria(root, cfg.adoption, {f.name for f in features}, built.index)
    marker_path = (root / cfg.adoption.readme).resolve() if cfg.adoption and cfg.adoption.readme else None
    marker_range = _block_range(marker_path, index) if marker_path and marker_path.is_file() else None
    refs = [r for r in built.refs if not (r.file == marker_path and marker_range
            and marker_range[0] <= r.line <= marker_range[1])]
    kinds = Counter(r.kind for r in refs if r.resolve(glossary))
    edges = built.edges()
    memberships, _ = readmes.declarations(cfg, glossary)
    skill_records = {t.file.resolve() for t in glossary.terms if t.ns == "skill" and t.file.is_relative_to(root)}
    skill_members = {m.record.resolve() for m in memberships if m.record.resolve() in skill_records}
    scopes: dict[str, dict[str, Any]] = {}
    if skill_records:
        scopes["field-links"] = {"measured": len(skill_members), "total": len(skill_records),
                                 "unit": "skill README memberships"}
    if skill_records:
        sources = {edge.source.file.resolve() for edge in edges if edge.source.file.resolve() in skill_records}
        scopes["composition-edges"] = {"measured": len(sources), "total": len(skill_records),
                                       "unit": "skills with edges"}
    if cfg.coverage:
        report = coverage.measure(cfg, glossary, index=built.index)
        if report["complete"]:
            scopes["typed-coverage"] = {"measured": report["counts"]["typed"],
                                        "total": report["counts"]["eligible"], "unit": "typed files"}
    query = select(cfg, glossary, index=built.index)
    corpus_count = len(query["results"]) if query["complete"] else 0
    local_terms = {id(term) for term in glossary.terms}
    external_refs = sum(any(id(term) not in local_terms for term in ref.resolve(glossary)) for ref in refs)
    # One count per Markdown file that holds a graph block, as before; GRAPH skips fenced examples.
    graph_files = {path for path, _ in GRAPH.find((p for p in built.docs
                                                   if p.is_file() and p.suffix == ".md"), built.index)}
    table_files = {path for path, _ in TABLE.find(built.docs, built.index)}
    keyed_files = keyed(built.docs, built.index)
    list_files = {path for path, _ in LIST.find(built.docs, built.index)}
    task_files = {path for path, _ in TASKS.find(built.docs, built.index)}
    outline_files = {path for path, _ in OUTLINE.find(built.docs, built.index)}
    workflow = root / ".github/workflows"
    compare = 0
    scope_steps = 0
    if workflow.is_dir():
        def runs(node):
            if isinstance(node, dict):
                for key, value in node.items():
                    if key == "run" and isinstance(value, str):
                        yield value
                    yield from runs(value)
            elif isinstance(node, list):
                for item in node:
                    yield from runs(item)
        for path in sorted([*workflow.glob("*.yml"), *workflow.glob("*.yaml")]):
            try:
                document = yaml.safe_load(_text(index, path))
            except yaml.YAMLError:
                continue
            compare += sum(bool(re.search(r"(?:\bubiq|\bpython3?\s+-m\s+ubiq\.cli)\s+compare\s+--since\b", line))
                           for command in runs(document) for line in command.splitlines()
                           if not line.lstrip().startswith("#"))
            scope_steps += sum(bool(re.search(r"(?:\bubiq|\bpython3?\s+-m\s+ubiq\.cli)\s+terms\s+--candidates\s+--scope\b", line))
                         for command in runs(document) for line in command.splitlines()
                         if not line.lstrip().startswith("#"))
    warnings = Counter(d.code for d in built.reference_diagnostics())
    warning_counts = {}
    if cfg.policies["mention"].severity.value != "off":
        warning_counts["markdown-references"] = ("W002", warnings["W002"])
    if cfg.restated_values:
        warning_counts["restated-values"] = ("W008", warnings["W008"])
    term_namespaces = Counter(term.ns for term in glossary.terms)
    scenario_files = sum(bool(parse(_text(index, path))) for path in (root / "docs/goals").glob("*.feature"))
    sync_records = []
    cited = []
    if cfg.sync:
        sync_records = desired_from_config(cfg, index=built.index)
        cited = all_cited(tracked_kinds_and_records(cfg, index=built.index))
    observations = {
        "criterion-scenarios": scenario_files, "cited-tests": len(cited),
        "github-sync": len(sync_records),
        "decision-records": term_namespaces["decision"], "plan-records": term_namespaces["plan"],
        "tracking-fields": sum(bool(record.listed) for record in sync_records),
        "adoption-scorecard": int(bool(marker_range)),
        "query": corpus_count, "record-graphs": corpus_count, "graph-blocks": len(graph_files),
        "checked-tables": len(table_files), "checked-lists": len(list_files),
        "checked-task-lists": len(task_files), "checked-outlines": len(outline_files),
        "table-keys": len(keyed_files),
        "cross-repository-composition": external_refs + len(built.dependencies), "change-review": compare, "scope-review": scope_steps,
        "glossary": len(glossary.terms), "catalogs": kinds["catalog"],
        "field-refs": kinds["field"], "id-references": kinds["id"],
        "markdown-references": kinds["markdown"], "field-links": kinds["value"],
        "composition-edges": len(edges), "overlays": len(glossary.overlay_sources),
        "frontmatter-schemas": len(cfg.schemas), "symbol-records": len(cfg.symbol_coverage),
        "restated-values": len(cfg.restated_values), "support-matrix": int(cfg.support is not None),
        "typed-coverage": int(cfg.coverage is not None),
    }
    proof_results = {}
    stamp = None
    fresh = False
    if results is not None:
        payload = json.loads(results.read_text())
        goal_name = cfg.adoption.goal if cfg.adoption else None
        if goal_name:
            goal = root / goal_name
            all_criteria = {label: criterion for label, criterion in criteria.values()}
            proof_results = criterion_proofs(root, goal, all_criteria, results, payload)
        stamp = source_stamp(root, results)
        fresh = bool(stamp and payload.get("source", {}).get("sha256") == stamp)
    rows = []
    for feature in features:
        configured = [key for key in feature.config if _configured(raw, key)]
        criterion = criteria.get(feature.name)
        reason = criterion[1].get("exemption_reason") if criterion else None
        observed = observations.get(feature.name, 0)
        scope = scopes.get(feature.name)
        state = ("not applicable" if reason else "partial" if observed and scope
                 and scope["measured"] < scope["total"] else "observed" if observed else "unknown")
        proof = "unavailable"
        if criterion and results is not None:
            proof = "stale" if not fresh else proof_results.get(criterion[0], ("unavailable", None))[0]
        contradiction = bool(reason and (observed or configured))
        if contradiction:
            errors.append(f"{feature.name}: exemption conflicts with repository evidence")
        warning = warning_counts.get(feature.name)
        rows.append({"feature": feature.name, "summary": feature.summary, "status": state,
                     "configured": configured, "observations": observed, "unit": UNITS.get(feature.name),
                     "scope": scope,
                     "proof": proof, "criterion": criterion[0] if criterion else None,
                     "scenario": bool(criterion and criterion[1].get("scenario") is True),
                     "warnings": {warning[0]: warning[1]} if warning else None,
                     "reason": reason, "contradiction": contradiction})
    return {"version": 1, "status": "ok", "features": rows, "errors": errors,
            "source": {"sha256": stamp,
                       "feature_revision": upstream.revision if upstream else None}}


def _text(index: Index, path: Path) -> str:
    """The text of `path`, read through `index`, or "" when it cannot be read."""
    text = index.entry(path).text
    return text if isinstance(text, str) else ""


def _block_range(path: Path, index: Index) -> tuple[int, int] | None:
    """The opening and closing marker lines of the one readable section in `path`, or None."""
    found = SECTION.parse(_text(index, path))
    return (found[0].line, found[0].end) if len(found) == 1 and not found[0].problem else None


def scope_word(scope: dict | None) -> str:
    if not scope:
        return "—"
    if scope["total"] and scope["measured"] == scope["total"]:
        return f"all {scope['unit']}"
    return f"no {scope['unit']}" if scope["measured"] == 0 else f"some {scope['unit']}"


def changes(before: dict, after: dict) -> list[dict]:
    """Features whose status, scope word, configuration, or enabled warnings differ.

    Counts alone change with every edit, so they do not make a change."""
    def state(row: dict | None):
        return row and (row["status"], scope_word(row["scope"]), row["configured"],
                        sorted(row["warnings"] or {}))
    old = {row["feature"]: row for row in before["features"]}
    new = {row["feature"]: row for row in after["features"]}
    return [{"feature": name, "before": old.get(name), "after": new.get(name)}
            for name in sorted(old.keys() | new.keys()) if state(old.get(name)) != state(new.get(name))]


def _measured(row: dict) -> str:
    """The row's counts. "all", "none of", and a fraction stay distinct after `stable()`."""
    scope, unit = row["scope"], row.get("unit")
    if scope and scope["total"] and scope["measured"] == scope["total"]:
        value = f"all {scope['total']} {scope['unit']}"
    elif scope:
        value = (f"none of {scope['total']} {scope['unit']}" if scope["measured"] == 0
                 else f"{scope['measured']}/{scope['total']} {scope['unit']}")
    elif unit:
        value = f"{row['observations']} {unit}"
    else:
        value = "present" if row["observations"] else "not present"
    for code, count in (row["warnings"] or {}).items():
        value += f", {count} {code} warnings"
    return value


def _unobserved(row: dict) -> str:
    """Why a row with no observation is not a claim of non-use: the goal may still prove the feature."""
    if row.get("criterion") and row.get("scenario"):
        return f"No use observed in files; criterion {row['criterion']} proves it with a scenario"
    return "No use observed in files"


def render(report: dict, root: Path, readme: str = "README.md") -> str:
    statuses = Counter(row["status"] for row in report["features"])
    order = ["observed", "partial", "not applicable", "unknown"]
    summary = ", ".join(f"{statuses[s]} {s}" for s in [*order, *sorted(set(statuses) - set(order))]
                        if statuses[s])
    lines = [f"**{len(report['features'])} shipped features:** {summary or 'none'}.", "",
             "| Feature | Status | Measured | Reason |", "| --- | --- | --- | --- |"]
    for row in report["features"]:
        name = row["feature"]
        local = root / "src/ubiq/features" / f"{name}.md"
        if local.is_file():
            target = os.path.relpath(local, (root / readme).parent) + "#name"
        else:
            # Pinning the installed revision would change the view on every upgrade.
            target = f"https://github.com/Ltilak13/ubiq/blob/main/src/ubiq/features/{name}.md#name"
        reason = (row["reason"] or ("Observed in repository" if row["observations"] else
                  "Configured; use not established" if row["configured"] else _unobserved(row))).replace("|", "\\|").replace("\n", " ")
        lines.append(f"| [{name}]({target}) | {row['status']} | {_measured(row)} | {reason} |")
    lines += ["", ("Counts are as of the last `ubiq adoption --write`. "
                   "`ubiq check` flags a changed status or scope, not a changed count. "
                   "\"unknown\" means the repository's files show no use, not that the feature is unused: "
                   "a criterion that cites a scenario is proved by that scenario.")]
    return "\n".join(lines)


def stable(text: str) -> str:
    """The view without its counts, which change with almost every edit; E018 compares this."""
    return re.sub(r"\d+", "#", text)


def replace_block(text: str, content: str) -> str:
    found = SECTION.parse(text)
    if len(found) != 1 or found[0].problem:
        raise ValueError("expected exactly one ordered adoption marker pair")
    return replace(text, found[0], content.split("\n"))
