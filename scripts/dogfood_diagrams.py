"""Render the dependency and evidence diagrams for Ubiq's no-code pilot."""

import argparse
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote

import yaml

from ubiq.build import build
from ubiq.records import Glossary, Term, normalize
from ubiq.schemas import load_data

ROOT = Path(__file__).resolve().parents[1]
PRESET = "scripts/dogfood_diagrams.yaml"
BEGIN = "<!-- ubiq:dogfood-diagram -->"
END = "<!-- /ubiq:dogfood-diagram -->"
BLOCK = re.compile(rf"^{re.escape(BEGIN)}\n.*?^{re.escape(END)}$", re.MULTILINE | re.DOTALL)
ISSUES = "https://github.com/Ltilak13/ubiq/issues"


def label(value: str) -> str:
    return re.sub(r'[#"<>&\r\n]', lambda match: f"#{ord(match[0])};", value)


def accessible(text: str) -> str:
    """One line of accessibility text: no line breaks, and no braces that would end an `accDescr` block."""
    return re.sub(r"\s+", " ", text).replace("{", "(").replace("}", ")").replace(";", ",").strip()


def accessibility_lines(question: str, answer: list[str]) -> list[str]:
    """`accTitle` asks the question the diagram answers; `accDescr` gives the answer, one sentence a line."""
    return [f"  accTitle: {accessible(question)}", "  accDescr {",
            *(f"    {accessible(sentence)}" for sentence in answer), "  }"]


def series(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + f" and {names[-1]}"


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


def external_requires(steps: dict) -> list[str]:
    """Qualified `<plan>/<step>` prerequisites that another plan defines."""
    return sorted({r for spec in steps.values() for r in spec["requires"] if "/" in r})


def load_preset(root: Path) -> dict:
    """The configured view: which plan, goal, criterion and namespaces to map."""
    try:
        preset = yaml.safe_load((root / PRESET).read_text(encoding="utf-8"))
        return {"plan": preset["plan"], "goal": preset["goal"], "features": preset["features"]}
    except (OSError, KeyError, TypeError, yaml.YAMLError) as error:
        raise ValueError(f"{PRESET}: cannot read preset: {error}") from None


def record(glossary: Glossary, ns: str, name: str) -> Term:
    """Resolve a record once, retaining its canonical qualified identity."""
    found = glossary.resolve(name, ns)
    if len(found) != 1:
        raise ValueError(f"no single {ns} record named {name} ({len(found)} found)")
    return found[0]


def record_path(glossary: Glossary, ns: str, name: str) -> Path:
    return record(glossary, ns, name).file


def relative_url(target: Path, doc: Path) -> str:
    return quote(Path(os.path.relpath(target, doc.parent)).as_posix(), safe="/")


def anchor_line(root: Path, path: str, anchor: str) -> int:
    """The 1-based line of the first line in `path` that contains `anchor`."""
    for number, line in enumerate((root / path).read_text(encoding="utf-8").splitlines(), 1):
        if anchor in line:
            return number
    raise ValueError(f"{path}: anchor not found: {anchor}")


def step_title(name: str, step: dict) -> str:
    return name if "issue" not in step else f"{name} (#{step['issue']})"


def select_plan(plan: dict, glossary: Glossary, doc: Path, ns: str) -> View:
    """Select owner-qualified steps and declared prerequisite edges once."""
    steps = plan["steps"]
    if not steps:
        raise ValueError(f"{plan['name']}: nothing selected; the plan has no steps")
    owner = plan["name"]
    owner_matches = glossary.resolve(owner, ns)
    owner_id = (owner_matches[0].qualified if len(owner_matches) == 1 else f"{normalize(ns)}:{normalize(owner)}")
    nodes = []
    qualified = {}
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
            external_plan = load_data(term.file, frontmatter=True)
            external_steps = external_plan["steps"]
        except (OSError, KeyError, TypeError, ValueError, yaml.YAMLError) as exc:
            raise ValueError(f"{name}: cannot read prerequisite plan: {exc}") from exc
        if not isinstance(external_steps, dict) or key not in external_steps:
            raise ValueError(f"{name}: prerequisite step not found in {term.file}")
        ident = f"{term.qualified}/step:{key}"
        qualified[name] = ident
        if not any(node.identity == ident for node in nodes):
            nodes.append(Node(ident, "external-step", name, name, f"ext_{len(nodes) + 1}",
                              relative_url(term.file, doc)))
    for index, (name, step) in enumerate(sorted(steps.items()), 1):
        target = f"{ISSUES}/{step['issue']}" if "issue" in step else None
        nodes.append(Node(f"{owner_id}/step:{name}", "step", name, step_title(name, step),
                          f"step_{index}", target))
    by_key = {node.key: node for node in nodes}
    by_identity = {node.identity: node for node in nodes}
    edges = []
    for name, step in sorted(steps.items()):
        for prerequisite in sorted(step["requires"]):
            canonical = qualified.get(prerequisite, prerequisite)
            target = by_key.get(canonical) or by_identity.get(canonical)
            if target is None:
                raise ValueError(f"{name} requires undeclared step {prerequisite}")
            edges.append(Edge(by_key[name].identity, target.identity, "requires",
                              f"{doc}#steps/{name}/requires"))
    return View(owner, "plan", tuple(nodes), tuple(edges))


def select_criterion(goal: dict, criterion: str) -> dict:
    selected = goal["criteria"].get(criterion)
    if selected is None:
        raise ValueError(f"{goal['name']}: criterion {criterion} not found")
    if not criterion_issues(selected) and not selected["support"]:
        raise ValueError(f"{goal['name']}: nothing selected; {criterion} has no issues or support")
    return selected


def select_goal(goal: dict, criterion: str, glossary: Glossary, doc: Path, ns: str,
                root: Path = ROOT, goal_ns: str = "goal") -> View:
    """Select each feature once and each distinct check anchor once."""
    selected = select_criterion(goal, criterion)
    owner = goal["name"]
    matches = glossary.resolve(owner, goal_ns)
    goal_id = matches[0].qualified if len(matches) == 1 else f"{normalize(goal_ns)}:{normalize(owner)}"
    criterion_id = f"{goal_id}/criterion:{criterion}"
    # A criterion that cites tests stores no assessment: its tests decide whether it holds.
    state = selected.get("assessment") or ("checked by cited tests" if selected.get("checks") else "unassessed")
    nodes = [Node(goal_id, "goal", owner, owner, "goal"),
             Node(criterion_id, "criterion", criterion, f"{criterion} ({state})", "criterion", detail=state)]
    edges = [Edge(criterion_id, goal_id, "part_of", f"{doc}#criteria/{criterion}")]
    for issue in criterion_issues(selected):
        ident = f"issue:{issue}"
        node = Node(ident, "issue", str(issue), f"Tracking issue #{issue}", f"issue_{issue}", f"{ISSUES}/{issue}")
        nodes.append(node)
        issue_field = ("issue" if selected.get("issue") == issue else
                       f"issues/{selected.get('issues', []).index(issue)}")
        edges.append(Edge(criterion_id, ident, "tracked_by", f"{doc}#criteria/{criterion}/{issue_field}"))
    features, checks = {}, {}
    for index, support in enumerate(selected["support"], 1):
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
            line = anchor_line(root, check["path"], check["anchor"])
            node = Node(check_id, "check", check["path"], check["path"] + "#" + check["anchor"],
                        f"check_{len(checks) + 1}", relative_url(root / check["path"], doc) + f"#L{line}",
                        check["anchor"])
            checks[check_id] = node
            nodes.append(node)
        location = f"{doc}#criteria/{criterion}/support/{index - 1}"
        edges.append(Edge(criterion_id, feature_id, "supported_by", location))
        edges.append(Edge(feature_id, check_id, "cites", location + "/check"))
    return View(owner, "goal", tuple(nodes), tuple(edges))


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
        citation = next(e for e in view.edges if e.kind == "cites" and e.provenance == edge.provenance + "/check")
        check = nodes[citation.target]
        answer.append(f"Supported by {nodes[edge.target].key}, which cites {check.key} "
                      f"{check.detail.removeprefix('def ').rstrip('(')}.")
    return answer


def question(view: View) -> str:
    """The reader's question the view answers."""
    if view.kind == "plan":
        return f"Which {view.owner} steps wait on which?"
    criterion = next(node for node in view.nodes if node.kind == "criterion")
    return f"Does {view.owner} meet {criterion.key}, and what supports it?"


def diagram(view: View) -> list[str]:
    nodes = {node.identity: node for node in view.nodes}
    answer, direction = (plan_answer(view), "LR") if view.kind == "plan" else (goal_answer(view), "TD")
    lines = [f"flowchart {direction}", *accessibility_lines(question(view), answer)]
    lines.extend(f'  {node.alias}["{label(node.label)}"]' for node in view.nodes)
    seen = set()
    for edge in view.edges:
        source, target = nodes[edge.source], nodes[edge.target]
        if edge.kind == "requires":
            line = f"  {target.alias} --> {source.alias}"
        elif edge.kind == "part_of":
            line = f"  {target.alias} -->|criterion| {source.alias}"
        else:
            relation = {"supported_by": "supported by", "tracked_by": "tracked by", "cites": "cites"}[edge.kind]
            line = f"  {source.alias} -->|{relation}| {target.alias}"
        if line not in seen:
            lines.append(line)
            seen.add(line)
    lines.extend(f'  click {node.alias} "{node.target}"' for node in targets(view))
    return lines


def render_block(path: Path, view: View) -> str:
    """Return `path` with its marked block replaced by the diagram and its links."""
    text = path.read_text(encoding="utf-8")
    navigation = ["", "**Open the records**", "", *links(view)] if targets(view) else []
    replacement = "\n".join([BEGIN, "```mermaid", *diagram(view), "```", *navigation, END])
    result, count = BLOCK.subn(lambda _: replacement, text)
    if count != 1:
        raise ValueError(f"{path}: expected exactly one diagram block")
    return result


def generate(root: Path) -> dict[Path, tuple[View, str]]:
    """Each file that holds a pilot diagram, with its selected view and regenerated text."""
    preset = load_preset(root)
    glossary = build(root).glossary
    plan_ns, goal_ns = preset["plan"]["ns"], preset["goal"]["ns"]
    plan = record_path(glossary, plan_ns, preset["plan"]["record"])
    goal = record_path(glossary, goal_ns, preset["goal"]["record"])
    plan_record, goal_record = load_data(plan, frontmatter=True), load_data(goal, frontmatter=True)
    criterion = preset["goal"]["criterion"]
    plan_view = select_plan(plan_record, glossary, plan, plan_ns)
    goal_view = select_goal(goal_record, criterion, glossary, goal, preset["features"]["ns"], root, goal_ns)
    return {
        plan: (plan_view, render_block(plan, plan_view)),
        goal: (goal_view, render_block(goal, goal_view)),
    }


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="update the managed diagram blocks; without it, only preview them")
    args = parser.parse_args(argv)
    root = root.resolve()
    try:
        generated = generate(root)
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    stale = []
    for path, (view, text) in generated.items():
        current = path.read_text(encoding="utf-8") == text
        stale += [] if current else [path]
        print(f"{view.kind} map: {question(view)} -> {path.relative_to(root)} "
              f"({len(view.nodes)} nodes, {len(view.edges)} edges, {'current' if current else 'stale'})")
    for path in stale:
        if args.write:
            path.write_text(generated[path][1], encoding="utf-8")
        else:
            print(f"{path.relative_to(root)}: stale diagram; run python scripts/dogfood_diagrams.py --write")
    return int(bool(stale) and not args.write)


if __name__ == "__main__":
    raise SystemExit(main())
