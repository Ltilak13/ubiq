"""Render the dependency and evidence diagrams for Ubiq's no-code pilot."""

import argparse
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import yaml

from ubiq.cli import build
from ubiq.records import Glossary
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


def plan_answer(plan: dict) -> list[str]:
    """The plan's dependencies in words, from the same `requires` fields that draw the arrows."""
    steps = plan["steps"]
    local = {name: sorted(r for r in spec["requires"] if "/" not in r) for name, spec in steps.items()}
    free = sorted(name for name, spec in steps.items() if not spec["requires"])
    external: dict[tuple[str, ...], list[str]] = {}
    for name in sorted(steps):
        if steps[name]["requires"] and not local[name]:
            external.setdefault(tuple(sorted(steps[name]["requires"])), []).append(name)
    answer = [f"{plan['name']} has {len(steps)} step{'s' if len(steps) != 1 else ''}."]
    if free:
        answer.append(f"No prerequisites: {series(free)}.")
    answer += [f"Waiting only on other plans, for {series(list(requires))}: {series(names)}."
               for requires, names in sorted(external.items())]
    answer += [f"{name} waits on {series(sorted(steps[name]['requires']))}."
               for name in sorted(steps) if local[name]]
    needed = {r for spec in steps.values() for r in spec["requires"]}
    if last := sorted(set(steps) - needed):
        answer.append(f"Nothing waits on {series(last)}.")
    return answer


def goal_answer(name: str, criterion: dict) -> list[str]:
    """A criterion's assessment, tracking issues and cited evidence in words, from its record."""
    answer = [f"{name} is {criterion['assessment']}."]
    issues = criterion_issues(criterion)
    if issues:
        answer.append(f"Tracked by {series([f'issue #{issue}' for issue in issues])}.")
    if not criterion["support"]:
        answer.append("No evidence is recorded.")
    answer += [f"Supported by {support['feature']}, which cites {support['check']['path']} "
               f"{support['check']['anchor'].removeprefix('def ').rstrip('(')}."
               for support in criterion["support"]]
    return answer


def issue_link(node: str, issue: int) -> str:
    return f'  click {node} "{ISSUES}/{issue}"'


def external_requires(steps: dict) -> list[str]:
    """Qualified `<plan>/<step>` prerequisites that another plan defines."""
    return sorted({r for spec in steps.values() for r in spec["requires"] if "/" in r})


def criterion_issues(criterion: dict) -> list[int]:
    """Tracking issues recorded on a criterion, from `issue` and `issues`."""
    return sorted(set(criterion.get("issues", [])) | ({criterion["issue"]} if "issue" in criterion else set()))


@dataclass(frozen=True)
class Target:
    """A diagram node that links somewhere; the diagram and the link list both render it."""

    node: str
    label: str
    url: str


def load_preset(root: Path) -> dict:
    """The configured view: which plan, goal, criterion and namespaces to map."""
    try:
        preset = yaml.safe_load((root / PRESET).read_text(encoding="utf-8"))
        return {"plan": preset["plan"], "goal": preset["goal"], "features": preset["features"]}
    except (OSError, KeyError, TypeError, yaml.YAMLError) as error:
        raise ValueError(f"{PRESET}: cannot read preset: {error}") from None


def record_path(glossary: Glossary, ns: str, name: str) -> Path:
    """The file of the one `ns` record called `name`, found as `ubiq graph` and `ubiq check` find it."""
    found = glossary.resolve(name, ns)
    if len(found) != 1:
        raise ValueError(f"no single {ns} record named {name} ({len(found)} found)")
    return found[0].file


def relative_url(target: Path, doc: Path) -> str:
    return Path(os.path.relpath(target, doc.parent)).as_posix()


def anchor_line(root: Path, path: str, anchor: str) -> int:
    """The 1-based line of the first line in `path` that contains `anchor`."""
    for number, line in enumerate((root / path).read_text(encoding="utf-8").splitlines(), 1):
        if anchor in line:
            return number
    raise ValueError(f"{path}: anchor not found: {anchor}")


def plan_nodes(plan: dict) -> dict[str, str]:
    steps = plan["steps"]
    nodes = {name: f"step_{index}" for index, name in enumerate(sorted(steps), 1)}
    nodes.update({name: f"ext_{index}" for index, name in enumerate(external_requires(steps), 1)})
    return nodes


def step_title(name: str, step: dict) -> str:
    return name if "issue" not in step else f"{name} (#{step['issue']})"


def plan_targets(plan: dict, glossary: Glossary, doc: Path, ns: str) -> list[Target]:
    steps, nodes = plan["steps"], plan_nodes(plan)
    if not steps:
        raise ValueError(f"{plan['name']}: nothing selected; the plan has no steps")
    targets = [Target(nodes[name], name, relative_url(record_path(glossary, ns, name.split("/")[0]), doc))
               for name in external_requires(steps)]
    targets += [Target(nodes[name], step_title(name, step), f"{ISSUES}/{step['issue']}")
                for name, step in sorted(steps.items()) if "issue" in step]
    return targets


def select_criterion(goal: dict, criterion: str) -> dict:
    """The preset's criterion, or an error when the record lacks it or has nothing to show."""
    selected = goal["criteria"].get(criterion)
    if selected is None:
        raise ValueError(f"{goal['name']}: criterion {criterion} not found")
    if not criterion_issues(selected) and not selected["support"]:
        raise ValueError(f"{goal['name']}: nothing selected; {criterion} has no issues or support")
    return selected


def goal_targets(goal: dict, criterion: str, glossary: Glossary, doc: Path, ns: str,
                 root: Path = ROOT) -> list[Target]:
    criterion = select_criterion(goal, criterion)
    targets = [Target(f"issue_{issue}", f"Tracking issue #{issue}", f"{ISSUES}/{issue}")
               for issue in criterion_issues(criterion)]
    for index, support in enumerate(criterion["support"], 1):
        feature, check = support["feature"], support["check"]
        line = anchor_line(root, check["path"], check["anchor"])
        targets += [Target(f"feature_{index}", feature, relative_url(record_path(glossary, ns, feature), doc)),
                    Target(f"check_{index}", check["path"] + "#" + check["anchor"],
                           relative_url(root / check["path"], doc) + f"#L{line}")]
    return targets


def click_lines(targets: list[Target]) -> list[str]:
    return [f'  click {target.node} "{target.url}"' for target in targets]


def links(targets: list[Target]) -> list[str]:
    return [f"- [{target.label.replace('[', chr(92) + '[').replace(']', chr(92) + ']')}]({target.url})"
            for target in targets]


def plan_lines(plan: dict, targets: list[Target]) -> list[str]:
    steps, nodes = plan["steps"], plan_nodes(plan)
    lines = ["flowchart LR",
             *accessibility_lines(f"Which {plan['name']} steps wait on which?", plan_answer(plan))]
    for name in external_requires(steps):
        lines.append(f'  {nodes[name]}["{label(name)}"]')
    for name, step in sorted(steps.items()):
        lines.append(f'  {nodes[name]}["{label(step_title(name, step))}"]')
    for name, node in nodes.items():
        for prerequisite in sorted(steps[name]["requires"]) if name in steps else []:
            if prerequisite not in nodes:
                raise ValueError(f"{name} requires undeclared step {prerequisite}")
            lines.append(f"  {nodes[prerequisite]} --> {node}")
    return lines + click_lines(targets)


def goal_lines(goal: dict, name: str, targets: list[Target]) -> list[str]:
    criterion = select_criterion(goal, name)
    lines = ["flowchart TD",
             *accessibility_lines(f"Does {goal['name']} meet {name}, and what supports it?",
                                  goal_answer(name, criterion)),
             f'  goal["{label(goal["name"])}"]',
             f'  criterion["{label(name)} ({label(criterion["assessment"])})"]', "  goal -->|criterion| criterion"]
    for issue in criterion_issues(criterion):
        lines += [f'  issue_{issue}["{label(f"Tracking issue #{issue}")}"]', f"  criterion -->|tracked by| issue_{issue}"]
    for index, support in enumerate(criterion["support"], 1):
        check = support["check"]
        lines += [f'  feature_{index}["{label(support["feature"])}"]',
                  f'  check_{index}["{label(check["path"] + "#" + check["anchor"])}"]',
                  f"  criterion -->|supported by| feature_{index}", f"  feature_{index} -->|cites| check_{index}"]
    return lines + click_lines(targets)


def render_block(path: Path, lines: list[str], targets: list[Target]) -> str:
    """Return `path` with its marked block replaced by the diagram and its links."""
    text = path.read_text(encoding="utf-8")
    navigation = ["", "**Open the records**", "", *links(targets)] if targets else []
    replacement = "\n".join([BEGIN, "```mermaid", *lines, "```", *navigation, END])
    result, count = BLOCK.subn(lambda _: replacement, text)
    if count != 1:
        raise ValueError(f"{path}: expected exactly one diagram block")
    return result


def generate(root: Path) -> dict[Path, str]:
    """The regenerated text of each file that holds a pilot diagram."""
    preset = load_preset(root)
    glossary = build(root).glossary
    plan_ns, goal_ns = preset["plan"]["ns"], preset["goal"]["ns"]
    plan = record_path(glossary, plan_ns, preset["plan"]["record"])
    goal = record_path(glossary, goal_ns, preset["goal"]["record"])
    plan_record, goal_record = load_data(plan, frontmatter=True), load_data(goal, frontmatter=True)
    criterion = preset["goal"]["criterion"]
    plan_view = plan_targets(plan_record, glossary, plan, plan_ns)
    goal_view = goal_targets(goal_record, criterion, glossary, goal, preset["features"]["ns"], root)
    return {
        plan: render_block(plan, plan_lines(plan_record, plan_view), plan_view),
        goal: render_block(goal, goal_lines(goal_record, criterion, goal_view), goal_view),
    }


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="refresh the two marked diagrams")
    args = parser.parse_args(argv)
    root = root.resolve()
    try:
        generated = generate(root)
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    stale = [path for path, text in generated.items() if path.read_text(encoding="utf-8") != text]
    for path in stale:
        if args.write:
            path.write_text(generated[path], encoding="utf-8")
        else:
            print(f"{path.relative_to(root)}: stale diagram; run python scripts/dogfood_diagrams.py --write")
    return int(bool(stale) and not args.write)


if __name__ == "__main__":
    raise SystemExit(main())
