"""Record maps: Mermaid views of a plan's prerequisites or a criterion's evidence (W016).

`ubiq.yaml` lists presets under `maps:`. Each preset names how it selects (`select`), the
namespace of the records that own its views (`owner`), the reader's question, and the edge
kinds it draws. The selector fixes the traversal boundary:

- `plan-steps`: the owner plan's steps, the steps of other plans that they require
  directly, and the pull request each step records in `pr`. Edges: `requires`,
  `implemented_by`.
- `criterion-support`: one goal criterion, its tracking issues, the features that support
  it (`features` names their namespace), and the check each support cites. Edges:
  `part_of`, `tracked_by`, `supported_by`, `cites`.

`ubiq maps` lists every view the presets select. A view that `worth_a_map` rejects is
empty: it is reported and never generated (decision 0006: a single link or a flat list
stays a link or a table). A
non-empty view without a managed block is a prospective addition, or a missing map when its
preset sets `required: true`. A managed block sits in the owner's file, beside the record:

    <!-- ubiq:map preset=criterion-evidence key=AC6 -->
    ```mermaid
    flowchart TD
      ...
    ```

    **Open the records**

    - [feature-planning](../../src/ubiq/features/feature-planning.md)
    <!-- /ubiq:map -->

The diagram's click targets and the link list come from the same selected nodes.
`ubiq maps --write` rewrites only the managed blocks; `ubiq check` reports W016 for a block
that differs from its records or cannot be generated, and for a missing map.

`ubiq maps --release <tag>` lists each plan step with a `pr` and whether the tag contains
that pull request's merge commit, from local Git history alone (`unknown` when it cannot tell;
an error when no tag has that name).
"""

from __future__ import annotations

import os
import re
import subprocess
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import quote

from .baseline import digest
from .blocks import Block, Marker, replace
from .check import Diagnostic
from .mermaid import label
from .records import Glossary, Term, normalize
from .schemas import LoadError, read_frontmatter

if TYPE_CHECKING:
    from .index import Index

BASE = re.compile(r"[0-9a-f]{12}")


def _base_problem(attrs: dict[str, str]) -> str:
    """A `base=` that is not a digest (decision 0021) cannot be compared."""
    base = attrs.get("base")
    return "" if base is None or BASE.fullmatch(base) else f"base={base} is not 12 hexadecimal digits"


MAP = Marker("map", "W016", "record map", ("preset", "key", "base"), required=("preset",),
             validate=_base_problem)


@dataclass(frozen=True)
class Selector:
    kind: str           # the view kind: plan or goal
    direction: str      # the flowchart direction
    edges: tuple[str, ...]
    chain: tuple[str, ...]  # a view needs two chained edges of these kinds (or a branch, below)
    question: str       # the default question, formatted with `owner` and `key`
    branching: bool = False  # a node with two chain edges on one side also makes a view worth a map


SELECTORS = {
    "plan-steps": Selector("plan", "LR", ("requires", "implemented_by"), ("requires",),
                           "Which {owner} steps wait on which?", branching=True),
    "criterion-support": Selector("goal", "TD", ("part_of", "tracked_by", "supported_by", "cites"),
                                  ("supported_by", "cites"), "Does {owner} meet {key}, and what supports it?"),
}


@dataclass(frozen=True)
class Preset:
    name: str
    select: str
    owner: str                      # the owning records' namespace
    question: str
    edges: tuple[str, ...]
    features: str = "feature"       # criterion-support: the supporting records' namespace
    required: bool = False          # a selected view without a managed block is W016

    @property
    def selector(self) -> Selector:
        return SELECTORS[self.select]


def presets(raw: object) -> list[Preset]:
    """The presets of `ubiq.yaml`'s `maps:` section. Raises ValueError or TypeError for a malformed one."""
    if raw is None:
        return []
    if not isinstance(raw, Mapping):
        raise TypeError("maps: expected a mapping of preset names to presets")
    found = []
    for name, spec in raw.items():
        where = f"maps.{name}"
        if not isinstance(spec, Mapping):
            raise TypeError(f"{where}: expected a mapping")
        unknown = sorted(set(spec) - {"select", "owner", "question", "edges", "features", "required"})
        if unknown:
            raise ValueError(f"{where}: unknown setting {unknown[0]}")
        select = spec.get("select")
        if select not in SELECTORS:
            raise ValueError(f"{where}.select: expected one of {', '.join(SELECTORS)}")
        selector = SELECTORS[select]
        edges = spec.get("edges", list(selector.edges))
        if not isinstance(edges, list) or not edges or not set(edges) <= set(selector.edges):
            raise ValueError(f"{where}.edges: expected a list of {', '.join(selector.edges)}")
        for key in ("owner", "question", "features"):
            if key in spec and not (isinstance(spec[key], str) and spec[key].strip()):
                raise ValueError(f"{where}.{key}: expected text")
        if not isinstance(spec.get("required", False), bool):
            raise TypeError(f"{where}.required: expected true or false")
        if "owner" not in spec:
            raise ValueError(f"{where}.owner: give the namespace of the owning records")
        found.append(Preset(str(name), select, normalize(spec["owner"]),
                            spec.get("question", selector.question), tuple(edges),
                            normalize(spec.get("features", "feature")), spec.get("required", False)))
    return found


# -- selection ------------------------------------------------------------------------


@dataclass(frozen=True)
class Node:
    """A selected identity, label, and optional checked navigation target."""

    identity: str
    kind: str
    key: str
    label: str
    alias: str
    target: str | None = None
    detail: str = ""


@dataclass(frozen=True)
class Edge:
    """A typed relation in its declared direction, with its source location."""

    source: str
    target: str
    kind: str
    provenance: str


@dataclass(frozen=True)
class View:
    owner: str
    kind: str
    nodes: tuple[Node, ...]
    edges: tuple[Edge, ...]


def criterion_issues(criterion: dict) -> list[int]:
    """Tracking issues recorded on a criterion, from `issue` and `issues`."""
    return sorted(set(criterion.get("issues", [])) | ({criterion["issue"]} if "issue" in criterion else set()))


def step_prs(step: dict) -> list[int]:
    """The pull requests a step records in `pr`: one number or a list of numbers."""
    value = step.get("pr")
    return [value] if isinstance(value, int) else [n for n in value if isinstance(n, int)] if isinstance(value, list) else []


def external_requires(steps: dict) -> list[str]:
    """Qualified `<plan>/<step>` prerequisites that another plan defines."""
    return sorted({r for spec in steps.values() for r in spec.get("requires", []) if "/" in r})


def record(glossary: Glossary, ns: str, name: str) -> Term:
    """Resolve a record once, retaining its canonical qualified identity."""
    found = glossary.resolve(name, ns)
    if len(found) != 1:
        raise ValueError(f"no single {ns} record named {name} ({len(found)} found)")
    return found[0]


def relative_url(target: Path, doc: Path) -> str:
    return quote(Path(os.path.relpath(target, doc.parent)).as_posix(), safe="/")


def anchor_line(root: Path, path: str, anchor: str, index: Index | None = None) -> int:
    """The 1-based line of the first line in `path` that contains `anchor`, read through `index`.
    Raises `LoadError` when `path` cannot be read."""
    from .index import entry  # the index imports schemas, which this module imports
    text = entry(root / path, index).text
    if isinstance(text, LoadError):
        raise LoadError(str(text))
    for number, line in enumerate(text.splitlines(), 1):
        if anchor in line:
            return number
    raise ValueError(f"{path}: anchor not found: {anchor}")


def _owner_id(glossary: Glossary, owner: str, ns: str) -> str:
    matches = glossary.resolve(owner, ns)
    return matches[0].qualified if len(matches) == 1 else f"{normalize(ns)}:{normalize(owner)}"


def select_plan(plan: dict, glossary: Glossary, doc: Path, ns: str, issues: str | None = None,
                pulls: str | None = None, index: Index | None = None) -> View:
    """Select owner-qualified steps, declared prerequisite edges, and implementing pull requests once.
    Prerequisite plans are read through `index`."""
    steps = plan.get("steps") or {}
    owner = plan["name"]
    owner_id = _owner_id(glossary, owner, ns)
    nodes: list[Node] = []
    qualified: dict[str, str] = {}
    for name in external_requires(steps):
        other, key = name.split("/", 1)
        if other == owner:
            qualified[name] = key
            continue
        term = record(glossary, ns, other)
        if term.file.resolve() == doc.resolve():
            qualified[name] = key
            continue
        try:
            external_steps = read_frontmatter(term.file, index)[0]["steps"]
        except (LoadError, KeyError, TypeError) as exc:
            raise ValueError(f"{name}: cannot read prerequisite plan: {exc}") from exc
        if not isinstance(external_steps, dict) or key not in external_steps:
            raise ValueError(f"{name}: prerequisite step not found in {term.file}")
        ident = f"{term.qualified}/step:{key}"
        qualified[name] = ident
        if not any(node.identity == ident for node in nodes):
            nodes.append(Node(ident, "external-step", name, name, f"ext_{len(nodes) + 1}",
                              relative_url(term.file, doc)))
    for position, (name, step) in enumerate(sorted(steps.items()), 1):
        url = f"{issues}/{step['issue']}" if issues and "issue" in step else None
        title = name if "issue" not in step else f"{name} (#{step['issue']})"
        nodes.append(Node(f"{owner_id}/step:{name}", "step", name, title, f"step_{position}", url))
    by_key = {node.key: node for node in nodes}
    by_identity = {node.identity: node for node in nodes}
    edges = []
    for name, step in sorted(steps.items()):
        for prerequisite in sorted(step.get("requires", [])):
            canonical = qualified.get(prerequisite, prerequisite)
            target = by_key.get(canonical) or by_identity.get(canonical)
            if target is None:
                raise ValueError(f"{name} requires undeclared step {prerequisite}")
            edges.append(Edge(by_key[name].identity, target.identity, "requires",
                              f"{doc}#steps/{name}/requires"))
    pull_nodes: dict[str, Node] = {}
    for name, step in sorted(steps.items()):
        for number in step_prs(step):
            ident = f"pr:{number}"
            pull_nodes.setdefault(ident, Node(ident, "pr", str(number), f"Pull request #{number}",
                                              f"pr_{number}", f"{pulls}/{number}" if pulls else None))
            edges.append(Edge(by_key[name].identity, ident, "implemented_by", f"{doc}#steps/{name}/pr"))
    return View(owner, "plan", tuple(nodes) + tuple(pull_nodes.values()), tuple(edges))


def select_goal(goal: dict, criterion: str, glossary: Glossary, doc: Path, ns: str,
                root: Path, goal_ns: str = "goal", issues: str | None = None,
                index: Index | None = None) -> View:
    """Select each feature once and each distinct check anchor once; check files are read
    through `index`."""
    selected = (goal.get("criteria") or {}).get(criterion)
    if not isinstance(selected, dict):
        raise KeyError(f"{goal['name']}: criterion {criterion} not found")
    owner = goal["name"]
    goal_id = _owner_id(glossary, owner, goal_ns)
    criterion_id = f"{goal_id}/criterion:{criterion}"
    # A criterion that cites tests stores no assessment: its tests decide whether it holds.
    state = selected.get("assessment") or ("checked by cited tests" if selected.get("checks") else "unassessed")
    nodes = [Node(goal_id, "goal", owner, owner, "goal"),
             Node(criterion_id, "criterion", criterion, f"{criterion} ({state})", "criterion", detail=state)]
    edges = [Edge(criterion_id, goal_id, "part_of", f"{doc}#criteria/{criterion}")]
    for issue in criterion_issues(selected):
        ident = f"issue:{issue}"
        nodes.append(Node(ident, "issue", str(issue), f"Tracking issue #{issue}", f"issue_{issue}",
                          f"{issues}/{issue}" if issues else None))
        issue_field = ("issue" if selected.get("issue") == issue else
                       f"issues/{selected.get('issues', []).index(issue)}")
        edges.append(Edge(criterion_id, ident, "tracked_by", f"{doc}#criteria/{criterion}/{issue_field}"))
    features: dict[str, Node] = {}
    checks: dict[str, Node] = {}
    for position, support in enumerate(selected.get("support") or [], 1):
        feature, check = support["feature"], support["check"]
        feature_record = record(glossary, ns, feature)
        feature_id = feature_record.qualified
        if feature_id not in features:
            canonical = feature_record.spellings[0] if feature_record.spellings else feature_record.term
            node = Node(feature_id, "feature", canonical, canonical, f"feature_{len(features) + 1}",
                        relative_url(feature_record.file, doc))
            features[feature_id] = node
            nodes.append(node)
        check_path = (root / check["path"]).resolve()
        try:
            local_path = check_path.relative_to(root.resolve()).as_posix()
        except ValueError:
            raise ValueError(f"{check['path']}: check target leaves repository") from None
        check_id = f"check:{quote(local_path, safe='/')}#{check['anchor']}"
        if check_id not in checks:
            line = anchor_line(root, check["path"], check["anchor"], index)
            node = Node(check_id, "check", check["path"], check["path"] + "#" + check["anchor"],
                        f"check_{len(checks) + 1}", relative_url(root / check["path"], doc) + f"#L{line}",
                        check["anchor"])
            checks[check_id] = node
            nodes.append(node)
        location = f"{doc}#criteria/{criterion}/support/{position - 1}"
        edges.append(Edge(criterion_id, feature_id, "supported_by", location))
        edges.append(Edge(feature_id, check_id, "cites", location + "/check"))
    return View(owner, "goal", tuple(nodes), tuple(edges))


_ANCHORS = {"step", "goal", "criterion"}  # nodes a view keeps without an edge


def scoped(view: View, kinds: tuple[str, ...]) -> View:
    """`view` with only the edges of `kinds`, and the nodes they or the owner still reach."""
    edges = tuple(edge for edge in view.edges if edge.kind in kinds)
    touched = {end for edge in edges for end in (edge.source, edge.target)}
    nodes = tuple(node for node in view.nodes if node.kind in _ANCHORS or node.identity in touched)
    return View(view.owner, view.kind, nodes, edges)


# -- rendering ------------------------------------------------------------------------


def accessible(text: str) -> str:
    """One line of accessibility text: no line breaks, and no braces that would end an `accDescr` block."""
    return re.sub(r"\s+", " ", text).replace("{", "(").replace("}", ")").replace(";", ",").strip()


def series(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + f" and {names[-1]}"


def targets(view: View) -> list[Node]:
    return [node for node in view.nodes if node.target is not None]


def links(view: View) -> list[str]:
    return [f"- [{node.label.replace('[', chr(92) + '[').replace(']', chr(92) + ']')}]({node.target})"
            for node in targets(view)]


def plan_answer(view: View) -> list[str]:
    nodes = {node.identity: node for node in view.nodes}
    steps = [node for node in view.nodes if node.kind == "step"]
    dependencies = {node.identity: list({e.target: nodes[e.target] for e in view.edges
                                        if e.kind == "requires" and e.source == node.identity}.values())
                    for node in steps}
    free = sorted(node.key for node in steps if not dependencies[node.identity])
    external: dict[tuple[str, ...], list[str]] = {}
    for node in steps:
        prereqs = dependencies[node.identity]
        if prereqs and all(item.kind == "external-step" for item in prereqs):
            external.setdefault(tuple(sorted(item.key for item in prereqs)), []).append(node.key)
    answer = [f"{view.owner} has {len(steps)} step{'s' if len(steps) != 1 else ''}."]
    if free:
        answer.append(f"No prerequisites: {series(free)}.")
    answer += [f"Waiting only on other plans, for {series(list(requires))}: {series(names)}."
               for requires, names in sorted(external.items())]
    answer += [f"{node.key} waits on {series(sorted(item.key for item in dependencies[node.identity]))}."
               for node in steps if any(item.kind == "step" for item in dependencies[node.identity])]
    needed = {edge.target for edge in view.edges if edge.kind == "requires"}
    if last := sorted(node.key for node in steps if node.identity not in needed):
        answer.append(f"Nothing waits on {series(last)}.")
    if pulls := [f"{nodes[e.source].key} (#{nodes[e.target].key})" for e in view.edges if e.kind == "implemented_by"]:
        answer.append(f"Implemented by pull requests: {series(pulls)}.")
    return answer


def goal_answer(view: View) -> list[str]:
    nodes = {node.identity: node for node in view.nodes}
    criterion = next(node for node in view.nodes if node.kind == "criterion")
    answer = [f"{criterion.key} is {criterion.detail}."]
    issues = [nodes[e.target] for e in view.edges if e.source == criterion.identity and e.kind == "tracked_by"]
    if issues:
        answer.append(f"Tracked by {series([f'issue #{issue.key}' for issue in issues])}.")
    supports = [e for e in view.edges if e.source == criterion.identity and e.kind == "supported_by"]
    if not supports:
        answer.append("No evidence is recorded.")
    for edge in supports:
        # Pair each declaration with its cited check by its original source location.
        citation = next((e for e in view.edges if e.kind == "cites" and e.provenance == edge.provenance + "/check"),
                        None)
        if citation is None:
            answer.append(f"Supported by {nodes[edge.target].key}.")
            continue
        check = nodes[citation.target]
        answer.append(f"Supported by {nodes[edge.target].key}, which cites {check.key} "
                      f"{check.detail.removeprefix('def ').rstrip('(')}.")
    return answer


def question(view: View, template: str | None = None) -> str:
    """The reader's question the view answers."""
    criterion = next((node.key for node in view.nodes if node.kind == "criterion"), "")
    if template is None:
        template = SELECTORS["plan-steps" if view.kind == "plan" else "criterion-support"].question
    return template.format(owner=view.owner, key=criterion)


def diagram(view: View, template: str | None = None) -> list[str]:
    nodes = {node.identity: node for node in view.nodes}
    answer, direction = (plan_answer(view), "LR") if view.kind == "plan" else (goal_answer(view), "TD")
    lines = [f"flowchart {direction}", f"  accTitle: {accessible(question(view, template))}", "  accDescr {",
             *(f"    {accessible(sentence)}" for sentence in answer), "  }"]
    lines.extend(f'  {node.alias}["{label(node.label)}"]' for node in view.nodes)
    seen = set()
    for edge in view.edges:
        source, target = nodes[edge.source], nodes[edge.target]
        if edge.kind == "requires":
            line = f"  {target.alias} --> {source.alias}"
        elif edge.kind == "part_of":
            line = f"  {target.alias} -->|criterion| {source.alias}"
        else:
            relation = {"supported_by": "supported by", "tracked_by": "tracked by", "cites": "cites",
                        "implemented_by": "implemented by"}[edge.kind]
            line = f"  {source.alias} -->|{relation}| {target.alias}"
        if line not in seen:
            lines.append(line)
            seen.add(line)
    lines.extend(f'  click {node.alias} "{node.target}"' for node in targets(view))
    return lines


def body(view: View, template: str | None = None) -> list[str]:
    """The lines a managed block holds: the diagram, then the links to the same targets."""
    navigation = ["", "**Open the records**", "", *links(view)] if targets(view) else []
    return ["```mermaid", *diagram(view, template), "```", *navigation]


# -- views of a repository -----------------------------------------------------------


@dataclass
class Candidate:
    """One view a preset selects for one owner record (and criterion)."""

    preset: Preset
    owner: Term
    key: str | None
    view: View | None = None
    problem: str = ""                # why the view is empty or cannot be selected
    empty: bool = False
    blocks: list[Block] = field(default_factory=list)

    @property
    def name(self) -> str:
        return self.owner.qualified + (f"/{self.key}" if self.key else "")

    def expected(self) -> list[str]:
        assert self.view is not None
        return body(self.view, self.preset.question)

    def base(self) -> str:
        """The digest of the facts the view shows, which `--write` records as `base=` (decision 0021)."""
        assert self.view is not None
        return digest(facts(self.view))

    @property
    def marker(self) -> str:
        return f"<!-- ubiq:map preset={self.preset.name}{f' key={self.key}' if self.key else ''} -->"

    def opening(self) -> str:
        """The opening marker `--write` leaves: the preset, the key, and the view's baseline."""
        return f"{self.marker[:-4]} base={self.base()} -->"

    @property
    def missing(self) -> bool:
        """A required preset selects this view and its owner has no managed block."""
        return self.preset.required and self.view is not None and not self.blocks


def _repo_url(built, section: str) -> str | None:
    """The GitHub URL of the sync repository's `issues` or `pull` pages."""
    sync = built.config.sync
    return f"https://github.com/{sync.repo}/{section}" if sync and sync.repo else None


def _local(built, term: Term) -> bool:
    return term.repository is None and term.file.resolve().is_relative_to(built.config.root.resolve())


def _select(built, candidate: Candidate, data: dict) -> None:
    preset, root, doc = candidate.preset, built.config.root, candidate.owner.file
    try:
        if preset.select == "plan-steps":
            view = select_plan(data, built.glossary, doc, preset.owner, _repo_url(built, "issues"),
                               _repo_url(built, "pull"), built.index)
        else:
            assert candidate.key is not None
            view = select_goal(data, candidate.key, built.glossary, doc, preset.features, root,
                               preset.owner, _repo_url(built, "issues"), built.index)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        candidate.problem = f"cannot select {candidate.name}: {exc}"
        return
    # Decide on the whole selection: a preset may leave out the chain edge kinds.
    if not worth_a_map(view, preset.selector):
        candidate.empty = True
        candidate.problem = (f"nothing selected for {candidate.name}: no step branches and no chain "
                             "of three steps"
                             if preset.select == "plan-steps"
                             else f"nothing selected for {candidate.name}: {candidate.key} has no supporting "
                                  "feature with a cited check")
        return
    candidate.view = scoped(view, preset.edges)


def worth_a_map(view: View, selector: Selector) -> bool:
    """Decision 0006: a single link or a flat list stays a link or a table.

    A view needs a chain of two edges of the selector's chain kinds, one ending where the
    next starts. For a branching selector, a node with two such edges on one side (a step
    that waits on two steps, or that two steps wait on) is also enough.
    """
    chain = {(edge.source, edge.target) for edge in view.edges if edge.kind in selector.chain}
    if {target for _, target in chain} & {source for source, _ in chain}:
        return True
    if not selector.branching:
        return False
    sources, targets = [source for source, _ in chain], [target for _, target in chain]
    return len(set(sources)) < len(sources) or len(set(targets)) < len(targets)


def _record(term: Term, index: Index | None = None) -> dict | None:
    try:
        data, _ = read_frontmatter(term.file, index)
    except LoadError:
        return None
    return data if isinstance(data, dict) and "name" in data else None


def candidates(built) -> tuple[list[Candidate], list[tuple[Path, Block, str]]]:
    """Every view the presets select, with its managed blocks; and each block that names no view.

    `load_config` has already rejected malformed `maps:` presets (E008).
    """
    found: dict[tuple[str, str, str | None], Candidate] = {}
    configured = presets(built.config.maps)
    for preset in configured:
        for term in sorted({id(t): t for t in built.glossary.terms
                            if t.ns == preset.owner and _local(built, t)}.values(), key=lambda t: t.qualified):
            data = _record(term, built.index)
            if data is None:
                continue
            if preset.select == "plan-steps":
                if isinstance(data.get("steps"), dict):
                    found[(preset.name, term.qualified, None)] = Candidate(preset, term, None)
            elif isinstance(data.get("criteria"), dict):
                for key in data["criteria"]:
                    found[(preset.name, term.qualified, str(key))] = Candidate(preset, term, str(key))
    by_name = {preset.name: preset for preset in configured}
    stray: list[tuple[Path, Block, str]] = []
    live = [p for p in built.docs if p not in built.historical and p.is_relative_to(built.config.root)]
    for path, block in MAP.find(live, built.index):
        if block.problem:
            stray.append((path, block, block.problem))
            continue
        named = by_name.get(block.attrs["preset"])
        if named is None:
            stray.append((path, block, f"no preset named {block.attrs['preset']} under maps: in ubiq.yaml"))
            continue
        preset = named
        owners = [t for t in built.glossary.by_file.get(path.resolve(), []) if t.ns == preset.owner]
        if len(owners) != 1:
            stray.append((path, block, (f"a {preset.name} map sits beside its owner: this file defines "
                                        f"no single {preset.owner} record")))
            continue
        key = block.attrs.get("key")
        if (key is None) != (preset.select == "plan-steps"):
            need = "takes no key=" if key is not None else "needs key=<criterion>"
            stray.append((path, block, f"a {preset.name} map {need}"))
            continue
        candidate = found.get((preset.name, owners[0].qualified, key))
        if candidate is None:
            missing = "no `steps` mapping" if key is None else f"no criterion {key}"
            stray.append((path, block, f"{owners[0].qualified} has {missing}"))
            continue
        candidate.blocks.append(block)
    # Stable: a goal's criteria keep their declared order.
    ordered = sorted(found.values(), key=lambda c: (c.preset.name, c.owner.qualified))
    data_cache: dict[Path, dict | None] = {}
    for candidate in ordered:
        data = data_cache.setdefault(candidate.owner.file, _record(candidate.owner, built.index))
        if data is not None:
            _select(built, candidate, data)
    return ordered, stray


def facts(view: View) -> set[tuple[str, str, str]]:
    """The arrows a map shows, each as its edge kind and the keys at its two ends (a step's
    name, a pull request's number) in the edge's declared direction: what a reader can edit
    and what carries back to frontmatter, without the labels and layout around them."""
    keys = {node.identity: node.key for node in view.nodes}
    return {(edge.kind, keys[edge.source], keys[edge.target]) for edge in view.edges}


def stale(candidate: Candidate, block: Block) -> bool:
    """The block's lines differ from its view, or its `base=` from the view's facts."""
    base = block.attrs.get("base")
    return ([line.rstrip() for line in block.body] != candidate.expected()
            or (base is not None and base != candidate.base()))


def rewrite(candidates_: list[Candidate]) -> dict[Path, str]:
    """The new text of each file whose managed blocks differ from their views."""
    pending: dict[Path, list[tuple[Block, Candidate]]] = {}
    for candidate in candidates_:
        if candidate.view is None:
            continue
        for block in candidate.blocks:
            if stale(candidate, block):
                pending.setdefault(candidate.owner.file, []).append((block, candidate))
    written = {}
    for path, changes in pending.items():
        text = path.read_text(encoding="utf-8")
        # From the bottom up, so that each block keeps the line numbers `parse` found.
        for block, candidate in sorted(changes, key=lambda change: -change[0].line):
            text = _reopen(replace(text, block, candidate.expected()), block.line, candidate.opening())
        written[path] = text
    return written


def _reopen(text: str, line: int, marker: str) -> str:
    """`text` with the opening marker at `line` replaced by `marker`, its indent and newline kept."""
    lines = text.splitlines(keepends=True)
    old = lines[line - 1]
    bare = old.rstrip("\r\n")
    lines[line - 1] = bare[:len(bare) - len(bare.lstrip())] + marker + old[len(bare):]
    return "".join(lines)


def check(built) -> list[Diagnostic]:
    """W016 for each managed map that cannot be generated or differs from its records, and for
    each view a required preset selects that has no managed block."""
    if not built.config.maps and not any(True for _ in MAP.find(
            (p for p in built.docs if p.is_relative_to(built.config.root)), built.index)):
        return []
    found, stray = candidates(built)
    diags = [Diagnostic(MAP.code, f"{MAP.label}: {problem}", path, block.line) for path, block, problem in stray]
    for candidate in found:
        for block in candidate.blocks:
            if candidate.view is None:
                message = f"{MAP.label}: {candidate.problem}; remove the block or record what it should show"
            elif stale(candidate, block):
                message = (f"{MAP.label} for {candidate.name} differs from its records — "
                           "regenerate it with `ubiq maps --write`")
            else:
                continue
            diags.append(Diagnostic(MAP.code, message, candidate.owner.file, block.line))
        if candidate.missing:
            diags.append(Diagnostic(MAP.code, (f"{MAP.label} for {candidate.name} is missing: preset "
                                               f"{candidate.preset.name} is required — add {candidate.marker} "
                                               "beside the record and run `ubiq maps --write`"),
                                    candidate.owner.file, 1))
    return diags


# -- release inclusion ----------------------------------------------------------------


def _git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=False)


def _tag(root: Path, tag: str) -> str:
    """The ref of `tag`. Raises ValueError when no tag has that name."""
    ref = f"refs/tags/{tag}"
    if _git(root, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}").returncode != 0:
        raise ValueError(f"no tag named {tag!r}: give a tag that exists in this clone (`git tag --list`)")
    return ref


def _subjects(root: Path, ref: str) -> tuple[str, str] | None:
    """The subject lines reachable from `ref`, and from every local ref; None in a shallow clone."""
    if _git(root, "rev-parse", "--is-shallow-repository").stdout.strip() != "false":
        return None
    return _git(root, "log", "--format=%s", ref).stdout, _git(root, "log", "--all", "--format=%s").stdout


def _inclusion(pr: int, subjects: tuple[str, str] | None) -> str:
    if subjects is None:
        return "unknown"
    merge = re.compile(rf"^Merge pull request #{pr}( |$)|\(#{pr}\)$", re.MULTILINE)
    tagged, everywhere = subjects
    if merge.search(tagged):
        return "included"
    # Any other local ref with the merge commit shows it exists but is not in the tag.
    return "not included" if merge.search(everywhere) else "unknown"


def release_inclusion(root: Path, pr: int, tag: str) -> str:
    """`included` when `tag` contains pull request `pr`'s merge commit, else `not included`.

    `unknown` when local history cannot decide: the clone is shallow, or no local commit
    is the pull request's merge (unmerged, rebase-merged, or not fetched). Raises
    ValueError when `tag` names no tag. The merge commit is found by GitHub's subject
    lines alone: `Merge pull request #<pr> ` for a merge commit and a trailing `(#<pr>)`
    for a squash merge. A body line that ends `(#<pr>)` does not count.
    """
    return _inclusion(pr, _subjects(root, _tag(root, tag)))


def releases(built, tag: str) -> list[str]:
    """One line per plan step with a `pr`: the step, its pull request, and its inclusion in `tag`.

    Raises ValueError when `tag` names no tag.
    """
    subjects = _subjects(built.config.root, _tag(built.config.root, tag))
    namespaces = {preset.owner for preset in presets(built.config.maps) if preset.select == "plan-steps"}
    lines = []
    for term in sorted({id(t): t for t in built.glossary.terms
                        if t.ns in namespaces and _local(built, t)}.values(), key=lambda t: t.qualified):
        data = _record(term, built.index)
        steps = data.get("steps") if data else None
        if data is None or not isinstance(steps, dict):
            continue
        for name, step in sorted(steps.items()):
            for number in step_prs(step) if isinstance(step, dict) else []:
                state = _inclusion(number, subjects)
                lines.append(f"{data['name']}/{name} (pr #{number}): {state} in {tag}")
    return lines
