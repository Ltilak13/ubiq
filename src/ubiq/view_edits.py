"""Carry an edited record map back to frontmatter: `ubiq sync` (plan view-sync).

A record map is a view: frontmatter stays the only store. `ubiq sync` reads the arrows each
managed map block shows, compares them with the arrows its records generate and with the
block's baseline (decision 0021), and acts on the verdict:

- current, or frontmatter changed: regenerate the block, as `ubiq maps` does;
- the view was edited: turn each added or removed `requires` arrow of a plan-steps map into
  an added or removed value of that step's `requires`, then regenerate every map;
- both changed and disagree: name the block and its record and write nothing.

An arrow that names no step, or an arrow of a kind that no list field holds (a pull request,
a tracking issue, a supporting feature), is reported, not invented. Only the facts carry
back: the layout of the block is regenerated, and the frontmatter keeps its own layout
except for the `requires` value that changed.

The run follows the writing-command rule (spec: Writing commands): a dry run prints the
diff of every file it would change, frontmatter and maps alike, and `--write` writes them.
"""
from __future__ import annotations

import re
import shutil
import sys
import tempfile
from functools import partial
from pathlib import Path

import yaml

from . import record_maps
from .authored_mermaid import Diagram
from .base import FRONTMATTER_RE
from .baseline import Problem, Verdict, digest, verdict
from .blocks import Block
from .build import build
from .field_edits import Cannot, Edited, Edits, Rewritten, plan_field_links
from .markdown import fence_lines
from .writes import Change, OutsideRoot, finish, inside, relative

# How each labeled arrow of a map reads back: the inverse of record_maps.ARROWS.
RELATIONS = {arrow.label: (kind, arrow.backwards) for kind, arrow in record_maps.ARROWS.items()}
SKIPPED = re.compile(r"(flowchart\s|accTitle:|accDescr:|click\s|classDef\s|class\s|%%|style\s)")
ENTITY = re.compile(r"#(\d+);")
ISSUE = re.compile(r" \(#\d+\)$")


Fact = tuple[str, str, str]


def read_arrows(block: Block, path: Path, labels: dict[str, str]) -> tuple[set[Fact], list[Problem]]:
    """The facts a map block shows as written, each as its edge kind and the keys at its ends.

    `labels` maps each label the records generate to its node's key; a label they do not
    generate is read as a step name, without the issue number a step's label carries.
    """
    diagram, problems = Diagram(), []
    describing = False
    for number, (raw, role, language) in enumerate(fence_lines(block.body), block.line + 1):
        text = raw.strip()
        if role != "body" or language != "mermaid" or not text:
            continue
        if describing:
            describing = text != "}"
            continue
        if text.startswith("accDescr") and text.endswith("{"):
            describing = True
            continue
        if SKIPPED.match(text):
            continue
        try:
            diagram.statement("flowchart", text, number)
        except ValueError as exc:
            problems.append(Problem(path, number, f"{exc}; a record map holds node and arrow lines"))

    def key(alias: str) -> str:
        label = ENTITY.sub(lambda m: chr(int(m[1])), diagram.labels.get(alias, alias))
        return labels.get(label, ISSUE.sub("", label))

    facts: set[Fact] = set()
    for left, right, relation, number in diagram.arrows:
        if relation not in RELATIONS:
            problems.append(Problem(path, number, f"unknown arrow label {relation!r}; use one of "
                                                  f"{', '.join(repr(r) for r in RELATIONS if r)}, or none"))
            continue
        kind, backwards = RELATIONS[relation]
        source, target = (right, left) if backwards else (left, right)
        facts.add((kind, key(source), key(target)))
    return facts, problems


# The mappings whose entries a run edits in place, and the noun that names one of their entries.
ENTRIES = {"steps": "step", "criteria": "criterion"}


def _entry(text: str, section: str, key: str) -> tuple[list[str], int, int, list[int]] | Cannot:
    """`text`'s lines, the line of entry `key` under top-level mapping `section`, its indent, and
    the lines of its block below it; Cannot when the frontmatter or the entry is missing."""
    match = FRONTMATTER_RE.match(text)
    if not match:
        return Cannot("no frontmatter")
    lines = text.splitlines(keepends=True)
    end = match.group(0).count("\n")
    try:
        start = next(i for i in range(end) if re.match(rf"{section}:\s*$", lines[i]))
        own = next(i for i in range(start + 1, end) if re.match(rf"\s+{re.escape(key)}:(\s|$)", lines[i]))
    except StopIteration:
        return Cannot(f"no {ENTRIES[section]} {key} under {section}")
    indent = len(lines[own]) - len(lines[own].lstrip())
    body = [i for i in range(own + 1, end)
            if lines[i].strip() and len(lines[i]) - len(lines[i].lstrip()) > indent]
    return lines, own, indent, body[:next((n for n, i in enumerate(body) if i != body[0] + n), len(body))]


def _reads_back(new: str, section: str, key: str, name: str, value: object) -> Edited:
    """`new` when its frontmatter parses and gives `section.key.name` the value `value`."""
    try:
        front = yaml.safe_load(FRONTMATTER_RE.match(new).group(1))  # type: ignore[union-attr]
        written = front[section][key].get(name, [] if isinstance(value, list) else None)
    except (yaml.YAMLError, AttributeError, KeyError, TypeError):
        return Cannot(f"the frontmatter does not parse after the edit of {ENTRIES[section]} {key}")
    return Rewritten(new) if written == value else Cannot(
        f"the edit of {ENTRIES[section]} {key} does not read back as {value}")


def set_requires(text: str, step: str, values: list[str]) -> Edited:
    """`text`, a record file, with step `step`'s `requires` set to `values`, its layout kept.

    Handles a flow list on the step's own line (`a: {requires: [b]}`) or on a `requires:`
    line, and a block list. Returns Cannot, with the reason, when it cannot find the field or
    its layout, or when the result does not parse to `values`, so the caller reports the
    step instead of guessing.
    """
    found = _entry(text, "steps", step)
    if isinstance(found, Cannot):
        return found
    lines, own, _, body = found
    flow = f"[{', '.join(values)}]"
    if re.search(r"requires:\s*\[[^\]]*\]", lines[own]):
        lines[own] = re.sub(r"requires:\s*\[[^\]]*\]", f"requires: {flow}", lines[own], count=1)
    else:
        at = next((i for i in body if re.match(r"\s+requires:", lines[i])), None)
        if at is None:
            return Cannot(f"step {step} has no requires field")
        if re.match(r"\s+requires:\s*\[[^\]]*\]\s*$", lines[at]):
            lines[at] = re.sub(r"\[[^\]]*\]", flow, lines[at], count=1)
        elif re.match(r"\s+requires:\s*$", lines[at]):
            items = [i for i in body if i > at and re.match(r"\s+- ", lines[i])]
            items = items[:next((n for n, i in enumerate(items) if i != at + 1 + n), len(items))]
            prefix = lines[items[0]].split("- ", 1)[0] if items else " " * (len(lines[at]) - len(lines[at].lstrip()) + 2)
            if not values:
                lines[at] = lines[at].rstrip("\r\n") + " []\n"
            lines[at + 1:at + 1 + len(items)] = [f"{prefix}- {value}\n" for value in values]
        else:
            return Cannot(f"the requires of step {step} is neither a flow nor a block list")
    return _reads_back("".join(lines), "steps", step, "requires", values)


def set_scalar(text: str, section: str, key: str, name: str, value: str) -> Edited:
    """`text` with field `name` of entry `key` under `section` set to the plain scalar `value`.

    The field is replaced where it is, in a flow mapping on the entry's line or on its own
    line, or added as the entry's first line when the entry is a block that lacks it.
    """
    found = _entry(text, section, key)
    if isinstance(found, Cannot):
        return found
    lines, own, indent, body = found
    field = re.compile(rf"(?<![\w-]){re.escape(name)}:[ \t]*[^,}}\s][^,}}\n]*")
    at = next((i for i in body if re.match(rf"\s+{re.escape(name)}:", lines[i])), None)
    if "{" in lines[own]:
        if not field.search(lines[own]):
            return Cannot(f"{ENTRIES[section]} {key} is a flow mapping without {name}")
        lines[own] = field.sub(f"{name}: {value}", lines[own], count=1)
    elif at is not None:
        lines[at] = field.sub(f"{name}: {value}", lines[at], count=1)
    else:
        inner = len(lines[body[0]]) - len(lines[body[0]].lstrip()) if body else indent + 2
        lines.insert(own + 1, f"{' ' * inner}{name}: {value}\n")
    return _reads_back("".join(lines), section, key, name, value)


def _adopt(candidate, block: Block, written: set[Fact], generated: set[Fact],
           edits: dict[Path, Edits]) -> list[Problem]:
    """Add the edits of the owner's frontmatter that make it generate the arrows `written` shows."""
    path, problems, data = candidate.owner.file, [], candidate.data
    steps = data.get("steps") or {}
    wanted: dict[str, list[str]] = {}
    for kind, source, target in sorted(written ^ generated):
        added = (kind, source, target) in written
        verb = "added" if added else "removed"
        if not record_maps.ARROWS[kind].field or candidate.preset.select != "plan-steps":
            problems.append(Problem(path, block.line, (
                f"the map for {candidate.name} {verb} a {kind} arrow from {source} to {target}, "
                f"and no field of the record holds it; change the record or restore the arrow")))
            continue
        if source not in steps:
            problems.append(Problem(path, block.line, f"the map for {candidate.name} {verb} an arrow from "
                                                      f"{source!r}, which is no step of {candidate.owner.qualified}"))
            continue
        if added and target not in steps and "/" not in target:
            problems.append(Problem(path, block.line, f"the map for {candidate.name} added an arrow to "
                                                      f"{target!r}, which names no step"))
            continue
        current = wanted.setdefault(source, list(steps[source].get("requires") or []))
        if added and target not in current:
            current.append(target)
        elif not added:
            # A step may name a step of its own plan as `<plan>/<step>`; the map shows `<step>`.
            own = f"{data.get('name')}/"
            current[:] = [value for value in current if value.removeprefix(own) != target]
    if problems:
        return problems
    for step, values in wanted.items():
        edits.setdefault(path, Edits()).fields.append(
            (f"set steps.{step}.requires to [{', '.join(values)}]", partial(set_requires, step=step, values=values)))
    return problems


def plan_sync(root: Path) -> tuple[list[Change], list[Problem]]:
    """Every file one `ubiq sync --write` would change, or the problems that stop it."""

    built = build(root)
    found, stray = record_maps.candidates(built)
    problems = [Problem(path, block.line, problem) for path, block, problem in stray]
    edits: dict[Path, Edits] = {}
    for candidate in found:
        if candidate.view is None:
            problems.extend(Problem(candidate.owner.file, block.line, f"{candidate.problem}; not generated")
                            for block in candidate.blocks)
            continue
        generated = record_maps.facts(candidate.view)
        labels = {node.label: node.key for node in candidate.view.nodes}
        for block in candidate.blocks:
            written, unread = read_arrows(block, candidate.owner.file, labels)
            if unread:
                problems.extend(unread)
                continue
            found_verdict = verdict(digest(written), digest(generated), block.attrs.get("base"))
            if found_verdict is Verdict.CONFLICT:
                problems.append(Problem(candidate.owner.file, block.line, (
                    f"conflict: the map for {candidate.name} and its record "
                    f"{relative(candidate.owner.file, root)} both changed since base={block.attrs['base']} "
                    "and disagree; make one match the other, then run again")))
            elif found_verdict is Verdict.ADOPT:
                problems.extend(_adopt(candidate, block, written, generated, edits))
    problems.extend(plan_field_links(built, edits))
    if problems:
        return [], problems
    texts: dict[Path, str] = {}
    for path, edit in sorted(edits.items()):
        texts[path], failed = edit.apply(path.read_text(encoding="utf-8"))
        problems.extend(Problem(path, 1, f"cannot {description} in place ({reason}); do it by hand")
                        for description, reason in failed)
    if problems:
        return [], problems
    if not texts:
        return [Change(path, path.read_text(encoding="utf-8"), text)
                for path, text in record_maps.rewrite(found).items()], []
    return regenerate(root, texts)


def regenerate(root: Path, texts: dict[Path, str]) -> tuple[list[Change], list[Problem]]:
    """The adopted frontmatter and every map it regenerates, worked out in a scratch copy of
    the repository, so that a dry run writes nothing to the repository itself."""

    with tempfile.TemporaryDirectory(prefix="ubiq-sync-") as scratch:
        copy = Path(scratch) / "repo"
        shutil.copytree(root, copy, symlinks=True,
                        ignore=shutil.ignore_patterns(".git", ".venv", "node_modules", "__pycache__"))
        for path, text in texts.items():
            (copy / relative(path, root)).write_text(text, encoding="utf-8")
        built = build(copy)
        found, stray = record_maps.candidates(built)
        problems = [Problem(root / relative(path, copy), block.line, problem) for path, block, problem in stray]
        problems += [Problem(root / relative(c.owner.file, copy), c.blocks[0].line, f"{c.problem}; not adopted")
                     for c in found if c.state == "unselectable" and c.blocks]
        if problems:
            return [], problems
        final = dict(texts)
        for path, text in record_maps.rewrite(found).items():
            final[root / relative(path, copy)] = text
    return [Change(path, path.read_text(encoding="utf-8"), text) for path, text in sorted(final.items())], []


def conclude(root: Path, changes: list[Change], problems: list[Problem], write: bool, command: str = "ubiq sync") -> int:
    """Report what stops a run that adopts edits, or finish its changes by the writing-command rule."""
    for problem in problems:
        print(problem.render(root), file=sys.stderr)
    if problems:
        print(f"{command}: nothing written", file=sys.stderr)
        return 2
    try:
        for change in changes:
            inside(change.path, root)
        return finish(changes, root, write)
    except OutsideRoot as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


def cmd_view_sync(args) -> int:
    """`ubiq sync`: carry edited views back to frontmatter and regenerate the rest."""
    root = Path(args.root).resolve()
    return conclude(root, *plan_sync(root), args.write)
