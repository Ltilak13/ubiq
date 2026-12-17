"""Plan steps whose work landed but whose `pr` does not say so.

A step's `pr` is how a reader, and `ubiq next` without GitHub, sees that its work merged. A step
that is proved, or whose issue is closed, and names no `pr` looks free to start: W019 reports it.
`covers` decides which merged pull requests did a step's work, for `ubiq sync github --record-prs`
and the `restarted-step` finding, and `set_step_pr` writes the number into the plan's frontmatter,
so no person has to.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import Any

from .base import Diagnostic

# The pull request fields that name the issues it works on (see `GitHub.pulls` and `closed_pulls`).
ISSUE_FIELDS = ('closes', 'keyword_closes', 'closing_intent', 'refs', 'mentions')


def step_marker(plan: str, step: str) -> str:
    """The text of the marker that the sync puts in a step's issue body."""
    return f'ubiq-plan: {plan} {step}'


def covers(pull: Mapping[str, Any], plan: str, step: str, branch: str = '', issues: Iterable[int] = ()) -> bool:
    """Whether a pull request works on a step: its head is the step's `branch`, it references one of
    the step's `issues` (a closing keyword, `Refs #n`, an `issue-<n>` branch), carries the step's
    marker, or edits the step in the plan's frontmatter."""
    named = {n for field in ISSUE_FIELDS for n in pull.get(field, ())}
    return bool((branch and pull.get('head') == branch)
                or named.intersection(issues)
                or step_marker(plan, step) in pull.get('markers', ())
                or (plan, step) in pull.get('steps', ()))


def landed(pull: Mapping[str, Any]) -> bool:
    """Whether a closed pull request merged into the trunk, or into a base whose commits reached it."""
    return bool(pull.get('merged') and (pull.get('trunk') or pull.get('reachable')))


def _frontmatter_end(lines: Sequence[str]) -> int | None:
    if not lines or lines[0].strip() != '---':
        return None
    return next((i for i in range(1, len(lines)) if lines[i].strip() == '---'), None)


def step_span(lines: Sequence[str], step: str) -> tuple[int, int] | None:
    """The index of a step's key line under `steps:` and the end of its block (blank lines trimmed).

    None when the frontmatter has no block-style step of that name.
    """
    end = _frontmatter_end(lines)
    if end is None:
        return None
    in_steps, indent, start = False, '', None
    stop = end
    for i in range(1, end):
        row = lines[i]
        if row and not row[0].isspace():
            if start is not None:
                stop = i
                break
            in_steps, indent = row.startswith('steps:'), ''
            continue
        if not in_steps or not row.strip() or row.lstrip().startswith('#'):
            continue
        lead = row[:len(row) - len(row.lstrip())]
        indent = indent or lead
        if lead != indent:
            continue
        if start is not None:
            stop = i
            break
        key = re.match(rf'{indent}([^\s#][^:]*):', row)
        if key and key.group(1).strip('\'"') == step:
            start = i
    if start is None:
        return None
    while stop - 1 > start and not lines[stop - 1].strip():
        stop -= 1
    return start, stop


def step_line(text: str, step: str) -> int:
    """The 1-based line of a step's key in a plan file, or 1 when it cannot be found."""
    span = step_span(text.split('\n'), step)
    return span[0] + 1 if span else 1


def set_step_pr(text: str, step: str, prs: Sequence[int], issue: int | None = None) -> str:
    """`text` with `pr: <n>` (or `pr: [<n>, ...]`) added as the last field of a step, and `issue: <n>`
    before it when `issue` is given: a step with a `pr` and no `issue` stops tracking its issue.

    Raises ValueError when the step is missing, is written in flow style, or already has a `pr`.
    """
    lines = text.split('\n')
    span = step_span(lines, step)
    if span is None:
        raise ValueError(f'no block-style step {step} in the frontmatter')
    start, stop = span
    fields = [row for row in lines[start + 1:stop] if row.strip() and not row.lstrip().startswith('#')]
    if not fields:
        raise ValueError(f'step {step} is written on one line')
    indent = fields[0][:len(fields[0]) - len(fields[0].lstrip())]
    if any(re.match(rf'{indent}pr:', row) for row in fields):
        raise ValueError(f'step {step} already has a pr')
    value = str(prs[0]) if len(prs) == 1 else '[' + ', '.join(map(str, prs)) + ']'
    added = [f'{indent}issue: {issue}'] if issue is not None else []
    lines[stop:stop] = [*added, f'{indent}pr: {value}']
    return '\n'.join(lines)


def set_step_issue(text: str, step: str, issue: int) -> str:
    """`text` with `issue: <n>` added as the last field of a step.

    Raises ValueError when the step is missing, is written in flow style, or already has an `issue`.
    """
    lines = text.split('\n')
    span = step_span(lines, step)
    if span is None:
        raise ValueError(f'no block-style step {step} in the frontmatter')
    start, stop = span
    fields = [row for row in lines[start + 1:stop] if row.strip() and not row.lstrip().startswith('#')]
    if not fields:
        raise ValueError(f'step {step} is written on one line')
    indent = fields[0][:len(fields[0]) - len(fields[0].lstrip())]
    if any(re.match(rf'{indent}issue:', row) for row in fields):
        raise ValueError(f'step {step} already has an issue')
    lines[stop:stop] = [f'{indent}issue: {issue}']
    return '\n'.join(lines)


def set_plan_issue(text: str, issue: int) -> str:
    """`text` with `issue: <n>` added to the plan's frontmatter after its `status`.

    Raises ValueError when the frontmatter has no top-level `status` or already has an `issue`.
    """
    lines = text.split('\n')
    try:
        end = lines.index('---', 1)
    except ValueError:
        raise ValueError('no frontmatter') from None
    top = lines[1:end]
    if any(row.startswith('issue:') for row in top):
        raise ValueError('the plan already has an issue')
    status = next((n for n, row in enumerate(top, 1) if row.startswith('status:')), None)
    if status is None:
        raise ValueError('no top-level status in the frontmatter')
    lines[status + 1:status + 1] = [f'issue: {issue}']
    return '\n'.join(lines)


def set_status(text: str, status: str) -> str:
    """`text` with the record's top-level `status` set to `status`; a step's own `status` is left alone.

    Raises ValueError when the frontmatter has no top-level `status`.
    """
    lines = text.split('\n')
    end = _frontmatter_end(lines)
    if end is None:
        raise ValueError('no frontmatter')
    row = next((n for n in range(1, end) if lines[n].startswith('status:')), None)
    if row is None:
        raise ValueError('no top-level status in the frontmatter')
    comment = re.match(r'status:[^#]*?(\s+#.*)?$', lines[row])
    lines[row] = f'status: {status}' + (comment.group(1) or '' if comment else '')
    return '\n'.join(lines)


def unrecorded(plans: Iterable[Mapping[str, Any]], proved: Mapping[tuple[str, str], bool],
               closed: Iterable[int] = ()) -> list[tuple[Mapping[str, Any], str, str]]:
    """`(plan, step, why)` for each step of an active or done plan that names no `pr` while it is
    proved (`proved`) or its `issue` is closed (`closed`). `why` is `proved` or `issue closed`."""
    closed = set(closed)
    found = []
    for plan in plans:
        if plan.get('status') not in ('active', 'done') or not isinstance(plan.get('steps'), Mapping):
            continue
        for step, spec in plan['steps'].items():
            if not isinstance(spec, Mapping) or spec.get('pr'):
                continue
            if proved.get((plan['name'], step)):
                found.append((plan, step, 'proved'))
            elif spec.get('issue') in closed:
                found.append((plan, step, 'issue closed'))
    return found


def diagnostics(root: Path, found: Iterable[tuple[Mapping[str, Any], str, str]]) -> list[Diagnostic]:
    """W019 for each step `unrecorded` returns, at the step's line in its plan file."""
    out = []
    for plan, step, why in found:
        path = root / plan['path']
        try:
            line = step_line(path.read_text(encoding='utf-8'), step)
        except OSError:
            line = 1
        state = ('its proof passed' if why == 'proved'
                 else f"its issue #{plan['steps'][step]['issue']} is closed")
        out.append(Diagnostic('W019', f"plan {plan['name']} step {step} landed ({state}) but names no pr, so it "
                                      f"looks free to start; add the merged pull request as pr (`ubiq sync github "
                                      f"--record-prs` does this on main)", path, line))
    return out
