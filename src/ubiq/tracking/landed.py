"""Plan steps whose work landed but whose `pr` does not say so.

A step's `pr` is how a reader, and `ubiq next` without GitHub, sees that its work merged. A step
that is proved, or whose issue is closed, and names no `pr` looks free to start: W019 reports it.
`covers` decides which merged pull requests did a step's work, for `ubiq sync github --record-prs`
and the `restarted-step` finding, and `set_step_pr` writes the number into the plan's frontmatter,
so no person has to.
"""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .. import revision
from ..base import Diagnostic

if TYPE_CHECKING:
    from .github import GitHub

# The pull request fields that name the issues it works on (see `GitHub.pulls` and `closed_pulls`).
ISSUE_FIELDS = ('closes', 'keyword_closes', 'closing_intent', 'refs', 'mentions')


def plan_marker(plan: str) -> str:
    """The text of the marker that the sync puts in the issue it opens for a plan."""
    return f'ubiq-plan: {plan}'


def step_marker(plan: str, step: str) -> str:
    """The text of the marker that the sync puts in a step's issue body."""
    return f'{plan_marker(plan)} {step}'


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


def landed_numbers(pulls: Iterable[Mapping[str, Any]]) -> list[int]:
    """The numbers of the `pulls` that `landed`, in order."""
    return sorted(p['number'] for p in pulls if landed(p))


def landed_pulls(closed: Iterable[Mapping[str, Any]], plan: str, step: str, branch: str = '',
                 issues: Iterable[int] = (), listed: Iterable[int] = ()) -> list[int]:
    """The numbers of the `closed` pull requests that `landed` and either the step lists in `listed`
    or `covers` the step, in order."""
    issues, listed = list(issues), set(listed)
    return sorted(p['number'] for p in closed
                  if landed(p) and (p['number'] in listed or covers(p, plan, step, branch, issues)))


def _frontmatter_end(lines: Sequence[str]) -> int | None:
    if not lines or lines[0].strip() != '---':
        return None
    return next((i for i in range(1, len(lines)) if lines[i].strip() == '---'), None)


def step_spans(lines: Sequence[str]) -> list[tuple[str, int, int]]:
    """`(step, start, stop)` for each block-style step under `steps:` in the frontmatter, in order:
    the index of its key line and of the line after its block (the next sibling or top-level key,
    or the end of the frontmatter). Blank and comment lines before that belong to the step."""
    end = _frontmatter_end(lines)
    if end is None:
        return []
    found: list[tuple[str, int, int]] = []
    in_steps, indent, open_step = False, '', None

    def close(i: int) -> None:
        nonlocal open_step
        if open_step is not None:
            found.append((open_step[0], open_step[1], i))
            open_step = None

    for i in range(1, end):
        row = lines[i]
        if row and not row[0].isspace():
            close(i)
            in_steps, indent = row.startswith('steps:'), ''
            continue
        if not in_steps or not row.strip() or row.lstrip().startswith('#'):
            continue
        lead = row[:len(row) - len(row.lstrip())]
        indent = indent or lead
        if lead != indent:
            continue
        close(i)
        key = re.match(rf'{indent}([^\s#][^:]*):', row)
        if key:
            open_step = (key.group(1).strip('\'"'), i)
    close(end)
    return found


def step_span(lines: Sequence[str], step: str) -> tuple[int, int] | None:
    """The index of a step's key line under `steps:` and the end of its block (blank lines trimmed).

    None when the frontmatter has no block-style step of that name.
    """
    start, stop = next(((start, stop) for name, start, stop in step_spans(lines) if name == step), (None, 0))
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


# A cited test (`tests/x.py::test_y`), a formal citation (`tla:specs/x.tla#Name`), `scenario: true`, or
# `status: done` line in a step: the work that proves it.
PROOF_LINE_RE = re.compile(r'^\s+(?:-\s+(?:\S+::\S+|[\x22\x27]?[a-z][a-z0-9_]*:[^\s:#]+#\S+)|scenario:\s*true|status:\s*done)'
                           r'\s*(?:#.*)?$')


def _proof_commits(root: Path, path: str, step: str) -> dict[str, set[str]]:
    """The commits that last changed each line of a step that states its proof, from `git blame`,
    each with the lines it wrote there (stripped)."""
    try:
        text = (root / path).read_text(encoding='utf-8')
    except OSError:
        return {}
    span = step_span(text.split('\n'), step)
    if span is None:
        return {}
    done = revision.run_git(root, 'blame', '--line-porcelain', '-L', f'{span[0] + 1},{span[1]}', '--', path)
    commits: dict[str, set[str]] = {}
    sha = ''
    for row in done.stdout.decode('utf-8', errors='replace').splitlines():
        if re.match(r'^[0-9a-f]{40} ', row):
            sha = row.split(' ', 1)[0]
        elif row.startswith('\t') and PROOF_LINE_RE.match(row[1:]) and sha.strip('0'):
            commits.setdefault(sha, set()).add(row[1:].strip())
    return commits


def _adds_lines(github: GitHub, number: int, path: str, lines: set[str]) -> bool:
    """Whether a pull request's own diff (against its base) adds one of `lines` to `path`."""
    return any(
        changed.get('filename') == path and any(
            row.startswith('+') and row[1:].strip() in lines
            for row in (changed.get('patch') or '').splitlines())
        for changed in github.pull_files(number))


def _commit_pulls(github: GitHub, sha: str, path: str, lines: set[str]) -> list[int]:
    """The merged pull request that brought a commit's `lines` to `path`.

    A squash merge names one pull request. Once a stack merges upward, every layer below the commit's
    own holds it too, so among several only those whose own diff adds the lines count, and of those
    the first to merge.
    """
    merged = [p for p in github.commit_pulls(sha) if p.get('merged_at')]
    if len(merged) > 1:
        merged = [p for p in merged if _adds_lines(github, p['number'], path, lines)]
    return [min(merged, key=lambda p: (p['merged_at'], p['number']))['number']] if merged else []


def _stacked_source(github: GitHub, closed: Sequence[Mapping[str, Any]], number: int, path: str, lines: set[str]) -> list[int]:
    """The layers of a stack merged into pull request `number` whose own diff adds `lines` to `path`.

    A stack that merges upward lands through its bottom pull request, which GitHub may name alone
    for the commit. The layer that wrote the lines did the work, so it is the one to record.
    """
    heads = {p['number']: p['head'] for p in closed}
    found: list[int] = []
    bases, seen = [heads.get(number)], {number}
    while bases:
        base = bases.pop()
        for pull in closed:
            if pull.get('merged') and pull['base'] == base and pull['number'] not in seen:
                seen.add(pull['number'])
                bases.append(pull['head'])
                if _adds_lines(github, pull['number'], path, lines):
                    found.append(pull['number'])
    return sorted(found)


# `(plan, step, why, opened, issues)`: a step `unrecorded` finds, the issue the sync opened for it, and the issues that track it.
Unrecorded = tuple[Mapping[str, Any], str, str, 'int | None', list[int]]


def covering(closed: Iterable[Mapping[str, Any]], found: Unrecorded) -> list[Mapping[str, Any]]:
    """The closed pull requests that `covers` an unrecorded step."""
    plan_record, step, _, _, issues = found
    return [p for p in closed if covers(p, plan_record['name'], step, plan_record['steps'][step].get('branch', ''), issues)]


def record_prs(root: Path, github: GitHub, steps: Sequence[Unrecorded], closed_pulls: Sequence[Mapping[str, Any]],
               plan_issues: Sequence[tuple[Mapping[str, Any], int]] = (),
               unissued: Sequence[tuple[Mapping[str, Any], str, int]] = (),
               finished: Sequence[tuple[Mapping[str, Any], str, str]] = ()) -> int:
    """`ubiq sync github --record-prs`: write `pr:` into each of the `steps` that `unrecorded` finds.

    A step's pull requests are the merged ones that reached the trunk and `covers` it, read
    from the recent closed pull requests. When none does, they are the pull requests that brought
    the commits which last changed the step's cited tests, `scenario: true`, or `status: done` line on
    this checkout, or the layer of a stack merged into one of them that wrote those lines.
    A step with neither is printed as unmatched and left alone. A step with no `issue` whose marker an
    issue the sync opened carries also gets that `issue`, since a step with a `pr` and no `issue`
    tracks no issue. An active plan with no `issue` gets the issue the sync opened for it, which
    carries its marker. A step that already names a `pr` and no `issue`, which an earlier run recorded
    before the sync opened its issue, gets that issue too (`unissued`). An active plan whose every
    step is proved gets `status: done`, and a planned feature whose proof passed `status: shipped`
    (`finished`). Prints what it wrote as JSON: `recorded` (pull requests and issues), `finished`
    (status), and `unmatched`.
    """
    recorded: list[dict[str, Any]] = []
    unmatched: list[dict[str, Any]] = []
    written: list[dict[str, Any]] = []
    for plan_record, step, number in unissued:
        entry = {'plan': plan_record['name'], 'step': step, 'path': plan_record['path'], 'issue': number,
                 'why': "the sync opened the step's issue"}
        path = root / plan_record['path']
        try:
            path.write_text(set_step_issue(path.read_text(encoding='utf-8'), step, number), encoding='utf-8')
        except (OSError, ValueError) as exc:
            unmatched.append({**entry, 'reason': str(exc)})
            continue
        recorded.append(entry)
    for plan_record, plan_issue in plan_issues:
        entry = {'plan': plan_record['name'], 'path': plan_record['path'], 'issue': plan_issue,
                 'why': "the sync opened the plan's issue"}
        path = root / plan_record['path']
        try:
            path.write_text(set_plan_issue(path.read_text(encoding='utf-8'), plan_issue), encoding='utf-8')
        except (OSError, ValueError) as exc:
            unmatched.append({**entry, 'reason': str(exc)})
            continue
        recorded.append(entry)
    for unrecorded_step in steps:
        plan_record, step, why, opened, _ = unrecorded_step
        prs = landed_numbers(covering(closed_pulls, unrecorded_step))
        if not prs:
            found: set[int] = set()
            for commit, lines in _proof_commits(root, plan_record['path'], step).items():
                for n in _commit_pulls(github, commit, plan_record['path'], lines):
                    found.update(_stacked_source(github, closed_pulls, n, plan_record['path'], lines) or [n])
            prs = sorted(found)
        entry = {'plan': plan_record['name'], 'step': step, 'path': plan_record['path'], 'why': why}
        if not prs:
            unmatched.append({**entry, 'reason': 'no merged pull request covers the step'})
            continue
        path = root / plan_record['path']
        try:
            path.write_text(set_step_pr(path.read_text(encoding='utf-8'), step, prs, opened), encoding='utf-8')
        except (OSError, ValueError) as exc:
            unmatched.append({**entry, 'reason': str(exc)})
            continue
        recorded.append({**entry, 'pr': prs, **({'issue': opened} if opened else {})})
    for record, status, why in finished:
        kind = 'plan' if status == 'done' else 'feature'
        entry = {kind: record['name'], 'path': record['path'], 'status': status, 'why': why}
        path = root / record['path']
        try:
            path.write_text(set_status(path.read_text(encoding='utf-8'), status), encoding='utf-8')
        except (OSError, ValueError) as exc:
            unmatched.append({**entry, 'reason': str(exc)})
            continue
        written.append(entry)
    print(json.dumps({'recorded': recorded, 'finished': written, 'unmatched': unmatched}, indent=2))
    for entry in unmatched:
        name = '/'.join(entry[k] for k in ('plan', 'step', 'feature') if k in entry)
        print(f"unmatched: {name} ({entry['why']}): {entry['reason']}", file=sys.stderr)
    return 0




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
