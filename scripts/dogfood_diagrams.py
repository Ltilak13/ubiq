"""Render the dependency and evidence diagrams for Ubiq's no-code pilot."""

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from ubiq.schemas import load_data

ROOT = Path(__file__).resolve().parents[1]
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


def goal_answer(goal: dict) -> list[str]:
    """AC6's assessment, tracking issues and cited evidence in words, from the criterion record."""
    criterion = goal["criteria"]["AC6"]
    answer = [f"AC6 is {criterion['assessment']}."]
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


def plan_targets(plan: dict) -> list[Target]:
    steps, nodes = plan["steps"], plan_nodes(plan)
    targets = [Target(nodes[name], name, f"{name.split('/')[0]}.md") for name in external_requires(steps)]
    targets += [Target(nodes[name], step_title(name, step), f"{ISSUES}/{step['issue']}")
                for name, step in sorted(steps.items()) if "issue" in step]
    return targets


def goal_targets(goal: dict, root: Path = ROOT) -> list[Target]:
    criterion = goal["criteria"]["AC6"]
    targets = [Target(f"issue_{issue}", f"Tracking issue #{issue}", f"{ISSUES}/{issue}")
               for issue in criterion_issues(criterion)]
    for index, support in enumerate(criterion["support"], 1):
        feature, check = support["feature"], support["check"]
        line = anchor_line(root, check["path"], check["anchor"])
        targets += [Target(f"feature_{index}", feature, f"../../src/ubiq/features/{feature}.md"),
                    Target(f"check_{index}", check["path"] + "#" + check["anchor"],
                           f"../../{check['path']}#L{line}")]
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


def goal_lines(goal: dict, targets: list[Target]) -> list[str]:
    criterion = goal["criteria"]["AC6"]
    lines = ["flowchart TD",
             *accessibility_lines(f"Does {goal['name']} meet AC6, and what supports it?", goal_answer(goal)),
             f'  goal["{label(goal["name"])}"]',
             f'  ac6["AC6 ({label(criterion["assessment"])})"]', "  goal -->|criterion| ac6"]
    for issue in criterion_issues(criterion):
        lines += [f'  issue_{issue}["{label(f"Tracking issue #{issue}")}"]', f"  ac6 -->|tracked by| issue_{issue}"]
    if not criterion["support"]:
        lines += ['  evidence["No evidence recorded"]', "  ac6 -.-> evidence"]
    for index, support in enumerate(criterion["support"], 1):
        check = support["check"]
        lines += [f'  feature_{index}["{label(support["feature"])}"]',
                  f'  check_{index}["{label(check["path"] + "#" + check["anchor"])}"]',
                  f"  ac6 -->|supported by| feature_{index}", f"  feature_{index} -->|cites| check_{index}"]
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


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="refresh the two marked diagrams")
    args = parser.parse_args()
    plan = ROOT / "docs/plans/no-code-dogfood.md"
    goal = ROOT / "docs/goals/no-code-spec-goal.md"
    plan_record = load_data(plan, frontmatter=True)
    goal_record = load_data(goal, frontmatter=True)
    try:
        plan_view, goal_view = plan_targets(plan_record), goal_targets(goal_record)
        generated = {
            plan: render_block(plan, plan_lines(plan_record, plan_view), plan_view),
            goal: render_block(goal, goal_lines(goal_record, goal_view), goal_view),
        }
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    stale = [path for path, text in generated.items() if path.read_text(encoding="utf-8") != text]
    for path in stale:
        if args.write:
            path.write_text(generated[path], encoding="utf-8")
        else:
            print(f"{path.relative_to(ROOT)}: stale diagram; run python scripts/dogfood_diagrams.py --write")
    return int(bool(stale) and not args.write)


if __name__ == "__main__":
    raise SystemExit(main())
