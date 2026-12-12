"""Mirror records to GitHub issues (`ubiq sync github`).

The sync is a diff. `desired_from_config` reads the records and returns what
GitHub should hold (`Desired`). `plan` compares that with a snapshot of the
repository's issues and returns actions; only `noop` actions mean the mirror is
in sync, and any other action is drift. `plan` is pure. `GitHub` is the thin
adapter: it reads the snapshot and performs actions through an injectable
transport.

Each mirrored fact is one function in `FACTS`: given a desired item and the
issues that track it, return the actions that make GitHub match. A later fact
(blocked-by link, sub-issue) adds one function there and one handler in
`GitHub.handlers`; the matching, drift, and CLI code do not change. `_fact_priority`
is the model: it mirrors `priority` as one `<sync.label_prefix>Pn` label. Facts that
need the open pull requests include `_fact_status`, which derives the
`status: in review` and `status: in progress` labels, and `_fact_stack`, which reports a pull request whose base is not its
required record's branch (a `stack` action; the sync reports and never retargets).

Current behavior, from the goal-issue script this generalizes: the sync creates
issues and closes issues that a criterion lists in `issues:` or that carry its
marker and were opened by the workflow bot. It never reopens an issue or edits a
title.
"""
from __future__ import annotations

import base64
import contextlib
import json
import os
import re
import subprocess
import sys
import textwrap
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import landed, proof, revision, xref
from .config import Config, InvalidConfig, load_config
from .files import fail
from .globs import GlobError
from .index import Index
from .markdown import HTML_COMMENT_RE, blank_code
from .plan import PlanError, feature_status
from .records import DEFAULT_NS, ConflictingGlossary, normalize
from .schemas import RecordError, RecordFile, record_files, schema_files

# A criterion line and its indented continuation lines.
CRITERION_RE = re.compile(r'^\d+\. (AC\d+): .+(?:\n[ \t]+\S.*)*', re.MULTILINE)
# Anyone can write a marker into an issue; only the workflow's own issues count.
BOT = 'github-actions[bot]'
MARKER_RE = re.compile(r'^<!-- (ubiq-(?:goal|plan|feature): [^>\n]+?) -->[ \t]*\r?$', re.MULTILINE)
# The marker that ends a closing comment, such as `ubiq-goal-closed: <goal> <AC>`.
CLOSED_MARKER_RE = re.compile(r'<!-- (ubiq-[a-z]+-closed: [^>]+?) -->')
CLOSED_MARKER = '<!-- ubiq-goal-closed: {name} {ac} -->'

DEFAULT_LABEL_PREFIX = 'priority: '

Action = dict[str, Any]
Issue = Mapping[str, Any]


class SyncError(Exception):
    """A record the sync cannot read."""


@dataclass(frozen=True)
class Desired:
    """What GitHub should hold for one record item (today, one goal criterion).

    `ident` is copied into every action about the item. `marker` is the text
    inside the generated body marker that finds the issue again. `state` is
    `closed` when the record is done, else `open`. `priority` (`P1`, `P2`, `P3`, or
    empty when the record sets none) is mirrored as the label `label_prefix + priority`.
    A nonzero `parent_issue` identifies the issue that owns this item’s sub-issues.
    `creates` is false when an open item with no issue should stay without one.
    """
    kind: str
    ident: Mapping[str, str]
    marker: str
    title: str
    body: str
    state: str
    listed: tuple[int, ...] = ()
    close_comment: str = ''
    priority: str = ''
    label_prefix: str = DEFAULT_LABEL_PREFIX
    # `requires`, split: issue numbers of the tracked records it names (None when the
    # record sets no `requires`, which leaves links and the generated line unmanaged)
    # and the pull requests it lists as `pr: <n>`.
    requires: tuple[int, ...] | None = None
    requires_prs: tuple[int, ...] = ()
    # Links to other issues, for the facts that mirror them (blocked-by, sub-issue).
    # `requires_markers` holds the `marker` of each item this one waits on; `parent_issue`
    # is the number of the issue this one belongs under (0 for none). Plan steps set both.
    requires_markers: tuple[str, ...] = ()
    parent_issue: int = 0
    parent: str = ''
    creates: bool = True
    # How `_fact_state` closes the issues: `completed`, or `not_planned` for a deferred
    # criterion (`deferred`, which also makes a not-planned issue expected, not drift).
    close_reason: str = 'completed'
    deferred: bool = False
    # A scenario-bound criterion whose scenario failed on this revision: when every
    # tracked issue is closed, open a new one instead of reopening (the sync never reopens).
    regression: bool = False
    # A proved item can add its `close_comment` to an issue that already closed (`_fact_confirm`).
    confirm_closed: bool = False
    # A plan step's `moved_from`, as the marker of the step it was: the step adopts the issue it
    # lists, so that marker there is no orphan, and `_fact_body` rewrites it to `marker`.
    adopts: str = ''
    # `pr`: the record's implementing pull requests, and for each record it `requires`
    # that has a `pr`, that record's name and pull requests (see `Stack`).
    prs: tuple[int, ...] = ()
    required_prs: tuple[tuple[str, tuple[int, ...]], ...] = ()

    # A generated comment on each issue in `listed`: `comment` is its whole body and starts
    # with `comment_marker`. Decision records set both; empty means no comment is mirrored.
    comment: str = ''
    comment_marker: str = ''

    # The branch a plan step works on. The issue is `status: in progress` while it exists.
    branch: str = ''
    # Plan steps compare the base of merged pull requests with the plan's trunk.
    trunk: str = ''
    # A plan whose every step is proved while the plan is not `done` (`_fact_plan_complete`).
    complete: bool = False


@dataclass(frozen=True)
class Stack:
    """A record's pull requests and the pull requests of the records it requires."""
    ident: Mapping[str, str]
    prs: tuple[int, ...]
    required: tuple[tuple[str, tuple[int, ...]], ...]


@dataclass(frozen=True)
class Tracked:
    """What a schema-bound frontmatter record says about its tracking."""
    issue: int | None
    prs: tuple[int, ...]
    requires: tuple[str, ...]


# -- desired state: records -> Desired ---------------------------------------------

def _record_marker(kind: str, name: str, item: str = '') -> str:
    return f"ubiq-{kind}: {name}" + (f" {item}" if item else '')


def _goal_body(goal: Mapping[str, Any], ac: str, criterion: Mapping[str, Any], marker: str) -> str:
    checks = [s['check'] for s in criterion['support']]
    evidence = '\n'.join(f"- `{c['path']}`: `{c['anchor']}`" for c in checks) or '- None cited yet.'
    paths = ' '.join(dict.fromkeys(c['path'] for c in checks)) or 'tests/test_goals.py'
    return (f"Criterion from `{goal['path']}`:\n\n"
            f"> {goal['text'].get(ac, ac)}\n\n"
            f"## Gap\n\n{criterion['gap']}\n\n## Cited checks\n\n{evidence}\n\n"
            "## Verify\n\n```sh\nubiq check\n"
            f"python3 -m pytest {paths}\n```\n\n"
            "Then review the cited tests against the criterion. When it holds, set the "
            "criterion to `met` with its support and a `review` record. The merge closes "
            f"this issue.\n\n<!-- {marker} -->\n")


def _scenario_body(goal: Mapping[str, Any], ac: str, feature: str, marker: str, failed: bool) -> str:
    state = (f"## Regression\n\nA scenario tagged `@{ac}` failed on `main`.\n\n" if failed else '')
    return (f"Criterion from `{goal['path']}`:\n\n"
            f"> {goal['text'].get(ac, ac)}\n\n{state}"
            f"## Acceptance\n\nThe scenarios tagged `@{ac}` in `{feature}` accept this criterion. "
            "It is met when all of them pass on `main`; nobody marks it by hand.\n\n"
            "## Verify\n\n```sh\nubiq check\n"
            f"python3 -m pytest tests/scenarios -p ubiq.pytest_plugin --ubiq-results results.json\n"
            f"ubiq sync github --dry-run --results results.json\n```\n\n"
            "When the scenarios pass on `main`, the sync closes this issue.\n\n"
            f"<!-- {marker} -->\n")


def _checks_body(goal: Mapping[str, Any], ac: str, criterion: Mapping[str, Any], marker: str,
                 failed: bool) -> str:
    tests = proof.cited(criterion)
    state = "## Regression\n\nA cited test failed on `main`.\n\n" if failed else ''
    listed = '\n'.join(f"- `{node}`" for node in tests)
    return (f"Criterion from `{goal['path']}`:\n\n"
            f"> {goal['text'].get(ac, ac)}\n\n{state}"
            f"## Acceptance\n\nThese tests accept this criterion:\n\n{listed}\n\n"
            "It is met when all of them pass on `main`; nobody marks it by hand.\n\n"
            "## Verify\n\n```sh\nubiq check\n"
            f"python3 -m pytest {' '.join(tests)}\n```\n\n"
            "When the tests pass on `main`, the sync closes this issue.\n\n"
            f"<!-- {marker} -->\n")


def _criterion_met(goal: Mapping[str, Any], ac: str,
                  results: Mapping[tuple[str, str], str] | None) -> bool | None:
    """Whether a criterion holds: True, False, or None when nothing can say yet.

    A scenario-bound criterion holds when its scenarios passed in `results`; without
    results its state is unknown. Any other criterion holds when its assessment is `met`.
    """
    criterion = goal['criteria'][ac]
    if proof.executable(criterion):
        if results is None:
            return None
        return _executable_outcome(criterion, _feature_path(goal), ac, results) == 'passed'
    return criterion.get('assessment') == 'met'


def _executable_outcome(spec: Mapping[str, Any], feature: str, tag: str,
                        results: Mapping[tuple[str, str], str] | None) -> str | None:
    """The outcome of every executable proof a record declares, taken together.

    Each declared proof must pass: tagged scenarios (`scenario: true`) and cited tests
    (`checks:`). One failure fails the record; anything not yet run withholds a pass.
    """
    outcomes = []
    if spec.get('scenario') is True:
        outcomes.append((results or {}).get((feature, tag)))
    if proof.cited(spec):
        outcomes.append(proof.outcome(results, proof.cited(spec)))
    if 'failed' in outcomes:
        return 'failed'
    return 'passed' if outcomes and all(o == 'passed' for o in outcomes) else None


def _executable_text(spec: Mapping[str, Any], feature: str, tag: str, sha: str) -> str:
    """What proved a record whose executable proof passed, for its closing comment."""
    parts = []
    if spec.get('scenario') is True:
        parts.append(f"Every scenario tagged `@{tag}` in `{feature}` passed at {sha or 'the merged commit'}.")
    if proof.cited(spec):
        parts.append(proof.describe(proof.cited(spec), sha))
    return ' '.join(parts)


def _feature_path(goal: Mapping[str, Any]) -> str:
    return str(Path(goal['path']).with_suffix('.feature').as_posix())


def goal_issue_desired(goals: Sequence[Mapping[str, Any]], sha: str = '',
                       results: Mapping[tuple[str, str], str] | None = None) -> list[Desired]:
    """A goal's own `issue` closes when every one of its criteria holds.

    A criterion with `assessed_in` holds when the criterion it names does. The goal issue
    is never created here, and stays open while any criterion is unknown or unmet.
    """
    by_name = {g['name']: g for g in goals}

    def holds(goal: Mapping[str, Any], ac: str) -> bool | None:
        target = goal['criteria'][ac].get('assessed_in')
        if target:
            other = by_name.get(target['goal'])
            if other is None or target['criterion'] not in other['criteria']:
                return False
            return _criterion_met(other, target['criterion'], results)
        return _criterion_met(goal, ac, results)

    items = []
    for goal in goals:
        if not goal.get('issue'):
            continue
        done = all(holds(goal, ac) is True for ac in goal['criteria'])
        items.append(Desired(
            kind='goal', ident={'goal': goal['name']}, marker=_record_marker('goal', goal['name']),
            title=goal['name'], body='', state='closed' if done else 'open',
            listed=(goal['issue'],), creates=False, confirm_closed=True,
            close_comment=(f"Every criterion of goal `{goal['name']}` holds at {sha or 'the merged commit'}.\n\n"
                           f"<!-- ubiq-goal-closed: {goal['name']} -->") if done else ''))
    return items


def resolve_priority(item: Mapping[str, Any], container: Mapping[str, Any]) -> str:
    """An item's own `priority` wins; without one it takes its container's (plan or goal)."""
    return item.get('priority') or container.get('priority') or ''


def load_goal(file: RecordFile) -> dict[str, Any]:
    """A goal record's name, repository path, criteria, and criterion lines."""
    try:
        body = file.path.read_text(encoding='utf-8')  # the criterion lines follow the frontmatter
    except (OSError, ValueError) as exc:
        raise file.error(str(exc)) from exc
    text = {m.group(1): ' '.join(m.group(0).split()) for m in CRITERION_RE.finditer(body)}
    return {'name': file.require('name', str), 'path': file.relative, 'criteria': file.require('criteria', dict),
            'text': text, 'issue': file.data.get('issue', 0), 'priority': file.data.get('priority', '')}


def goal_desired(goal: Mapping[str, Any], sha: str = '',
                 label_prefix: str = DEFAULT_LABEL_PREFIX,
                 numbers: Mapping[str, int] | None = None,
                 pulls: Mapping[str, tuple[int, ...]] | None = None,
                 goal_issues: Mapping[str, int] | None = None,
                 prioritized_only: bool = False,
                 results: Mapping[tuple[str, str], str] | None = None) -> list[Desired]:
    """One `Desired` per criterion: open until the criterion is `met`, then closed.

    A criterion with `scenario: true` is met when every scenario tagged with its label in
    `<goal>.feature` passed in `results` (`_criterion_met`). Without results it stays open.
    A failed scenario marks a regression, which opens a new issue once all are closed.

    A criterion with `assessed_in` is assessed by the criterion it names, so it has none.
    With `prioritized_only` (`sync.create: prioritized`), a criterion opens a new issue
    only when it or its goal sets a `priority`; a listed or marked issue is still tracked
    and closed when the criterion is `met`.

    A criterion's `issue` is tracked like each number in its `issues` list. `numbers`
    maps a normalized record name to its issue, to resolve the criterion's `requires`;
    `pulls` maps it to the record's `pr`, for the stack check. `goal_issues` maps goal
    names to parent issue numbers for `part_of`.
    """
    goal_issues = {normalize(k): n for k, n in {goal['name']: goal.get('issue', 0), **(goal_issues or {})}.items()}
    items = []
    for ac, criterion in goal['criteria'].items():
        if 'assessed_in' in criterion:
            continue
        marker = _record_marker('goal', goal['name'], ac)
        title = goal['text'].get(ac, ac).split(': ', 1)[-1]
        bound = proof.executable(criterion)
        met = _criterion_met(goal, ac, results) is True
        failed = bound and results is not None and _executable_outcome(criterion, _feature_path(goal), ac, results) == 'failed'
        comment = ''
        deferred = criterion.get('assessment') == 'deferred'
        if deferred:
            comment = (f"Goal `{goal['name']}` {ac} is `deferred` at {sha or 'the merged commit'}: "
                       f"{criterion['gap']}\n\n" + CLOSED_MARKER.format(name=goal['name'], ac=ac))
        elif met and criterion.get('scenario') is True and not proof.cited(criterion):
            comment = (f"Goal `{goal['name']}` {ac} is `met` at {sha or 'the merged commit'}: every "
                       f"scenario tagged `@{ac}` in `{_feature_path(goal)}` passed.\n\n"
                       + CLOSED_MARKER.format(name=goal['name'], ac=ac))
        elif met and bound:
            comment = (f"Goal `{goal['name']}` {ac} is `met` at {sha or 'the merged commit'}. "
                       f"{_executable_text(criterion, _feature_path(goal), ac, sha)}\n\n"
                       + CLOSED_MARKER.format(name=goal['name'], ac=ac))
        elif met:
            review = criterion['review']
            comment = (f"Goal `{goal['name']}` {ac} is `met` at {sha or 'the merged commit'}. "
                       f"Review by {review['by']}: {review['note']}\n\n"
                       + CLOSED_MARKER.format(name=goal['name'], ac=ac))
        parent = (criterion.get('part_of') or [goal['name']])[0]
        items.append(Desired(
            kind='goal', ident={'goal': goal['name'], 'criterion': ac}, marker=marker,
            title=textwrap.shorten(f"{goal['name']} {ac}: {title}", 200),
            body=(_scenario_body(goal, ac, _feature_path(goal), marker, failed) if criterion.get('scenario') is True
                  else _checks_body(goal, ac, criterion, marker, failed) if bound
                  else _goal_body(goal, ac, criterion, marker)),
            state='closed' if met or deferred else 'open', regression=failed,
            # A deferred issue the owner already closed keeps its own words: no comment is added.
            confirm_closed=not deferred, deferred=deferred,
            close_reason='not_planned' if deferred else 'completed',
            listed=tuple(dict.fromkeys([*criterion.get('issues', []), *([criterion['issue']]
                                                                       if 'issue' in criterion else [])])),
            close_comment=comment, priority=resolve_priority(criterion, goal),
            creates=failed or not prioritized_only or bool(resolve_priority(criterion, goal)),
            label_prefix=label_prefix, parent=parent, parent_issue=goal_issues.get(normalize(parent), 0),
            prs=xref.pr_numbers(criterion.get('pr', [])),
            required_prs=_required_prs(criterion, pulls or {}),
            **_requires(criterion, numbers or {})))
    return items


def _requires(criterion: Mapping[str, Any], numbers: Mapping[str, int]) -> dict[str, Any]:
    """Split `requires` into blocker issue numbers and `pr: <n>` entries.

    A name that resolves to no tracked record (one without an `issue`) makes no link.
    """
    if 'requires' not in criterion:
        return {}
    prs: list[int] = []
    blockers: list[int] = []
    for value in criterion['requires']:
        pr = xref.pr_entry(value)
        if pr is not None:
            prs.append(pr)
        elif normalize(value) in numbers:
            blockers.append(numbers[normalize(value)])
    return {'requires': tuple(dict.fromkeys(blockers)), 'requires_prs': tuple(dict.fromkeys(prs))}


def _required_prs(item: Mapping[str, Any], pulls: Mapping[str, tuple[int, ...]]) -> tuple[tuple[str, tuple[int, ...]], ...]:
    """The records `item` requires that list a `pr`, as (name, pull requests)."""
    names = dict.fromkeys(normalize(v) for v in item.get('requires', ()) if xref.pr_entry(v) is None)
    return tuple((name, pulls[name]) for name in names if pulls.get(name))


def tracked_records(cfg: Config, *, index: Index | None = None) -> dict[str, Tracked]:
    """Normalized record name -> its tracking fields, for each schema-bound frontmatter record.

    Records are read through `index`, a new one when omitted."""
    found: dict[str, Tracked] = {}
    for file in schema_files(index or Index(cfg)):
        data = file.data
        if not isinstance(data.get('name'), str):
            continue
        number = data.get('issue')
        prs, requires = data.get('pr'), data.get('requires')
        found.setdefault(normalize(data['name']), Tracked(
            number if isinstance(number, int) and not isinstance(number, bool) else None,
            xref.pr_numbers(prs),
            tuple(v for v in requires if isinstance(v, str)) if isinstance(requires, list) else ()))
    return found


def load_plan(file: RecordFile) -> dict[str, Any]:
    """A plan record's name, repository path, status, issue, and steps."""
    return {'name': file.require('name', str), 'path': file.relative, 'status': file.require('status'),
            'issue': file.require('issue'), 'steps': file.require('steps', dict),
            'trunk': file.data.get('trunk', 'main'), 'priority': file.data.get('priority', '')}


def _step_body(plan_record: Mapping[str, Any], step: str, spec: Mapping[str, Any], marker: str) -> str:
    rows = [('Plan', f"`{plan_record['path']}` (#{plan_record['issue']})"),
            ('Requires', ', '.join(f'`{r}`' for r in spec.get('requires', [])) or 'nothing'),
            ('Branch', f"`{spec['branch']}`" if spec.get('branch') else 'not started'),
            ('Base', f"`{spec['base']}`" if spec.get('base') else 'not set')]
    lines = '\n'.join(f'- {k}: {v}' for k, v in rows)
    return (f"Step `{step}` of plan `{plan_record['name']}`.\n\n{lines}\n\n"
            "The plan record is the source for these facts; update it in the pull request "
            f"that changes them.\n\n<!-- {marker} -->\n")


def _step_review(spec: Mapping[str, Any]) -> str:
    return _review_text(spec) if spec.get('status') == 'done' else ''


def _review_text(spec: Mapping[str, Any]) -> str:
    review = spec.get('review')
    if not isinstance(review, Mapping):
        return ''
    if not all(isinstance(value := review.get(key), str) and value.strip()
               for key in ('by', 'note', 'at', 'date')):
        return ''
    if not (re.fullmatch(r'[0-9a-f]{40}', review['at'])
            and re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', review['date'])):
        return ''
    return f"Review by {review['by']} at {review['at']}: {review['note']}"


def _step_proof(plan_record: Mapping[str, Any], name: str, sha: str = '',
                results: Mapping[tuple[str, str], str] | None = None) -> str:
    """How a plan step is proved, or '' while it is not.

    A step that declares executable proof (tagged scenarios, cited tests) is proved when all
    of it passed; a review cannot stand in for it. Any other step is proved by
    `status: done` with a review.
    """
    spec = plan_record['steps'][name]
    feature = _feature_path(plan_record)
    if proof.executable(spec):
        if _executable_outcome(spec, feature, name, results) != 'passed':
            return ''
        return _executable_text(spec, feature, name, sha)
    return _step_review(spec)


def plan_desired(plan_record: Mapping[str, Any], label_prefix: str = DEFAULT_LABEL_PREFIX,
                 step_issues: Mapping[str, int] | None = None, *,
                 sha: str = '', results: Mapping[tuple[str, str], str] | None = None) -> list[Desired]:
    """One `Desired` per plan step, a sub-issue of the plan's issue that waits on its `requires`.

    `requires` becomes `Desired.requires` (`_fact_requires` mirrors it as blocked-by links).
    A step of this plan resolves to its `issue`; `<plan>/<step>` resolves through
    `step_issues` (`<plan>/<step>` -> issue). A required step with no issue is named by its
    marker in `requires_markers`, which `plan` resolves; a step that omits `requires` has
    `requires=None` (links left alone), and `requires: []` means no blockers.

    An `abandoned` plan mirrors nothing. A `proposed` plan mirrors only the steps that name an
    `issue`, and never creates one (`proposed` only stops issues being created), so its steps do not
    wait on a step of it that names no issue. A step closes its own issues
    when its declared scenarios pass or when it is marked done with a review.
    A step without its own `priority` takes the plan's (`resolve_priority`).
    A step that names a `pr` and no `issue` is tracked by that pull request, so it gets no
    issue. Its issue-backed steps become sub-issues of the plan issue.
    """
    if plan_record['status'] == 'abandoned':
        return []
    proposed = plan_record['status'] == 'proposed'
    steps = plan_record['steps']
    tracked = {name: spec for name, spec in steps.items() if spec.get('issue') or not spec.get('pr')}
    marker_of = {name: _record_marker('plan', plan_record['name'], name) for name in steps}
    feature = _feature_path(plan_record)

    def issue_of(required: str) -> int | None:
        return steps[required].get('issue') if required in steps else (step_issues or {}).get(required)

    items = []
    for name, spec in steps.items():
        if proposed and not spec.get('issue'):
            continue
        ident = {'plan': plan_record['name'], 'step': name}
        prs = xref.pr_numbers(spec.get('pr', []))
        trunk = plan_record.get('trunk', '')
        comment = _step_proof(plan_record, name, sha, results)
        state = 'closed' if comment else 'open'
        failed = (proof.executable(spec) and not comment
                  and _executable_outcome(spec, feature, name, results) == 'failed')
        if name not in tracked:
            # A PR-only step contributes landing drift without reconciling issues.
            items.append(Desired('plan-step', ident, '', '', '', state, creates=False, prs=prs, trunk=trunk))
            continue
        if comment:
            comment = (f"Step `{name}` of plan `{plan_record['name']}` is done. {comment}\n\n"
                       f"<!-- ubiq-step-closed: {plan_record['name']} {name} -->")
        items.append(Desired(
            kind='plan-step', ident=ident, marker=marker_of[name],
            title=textwrap.shorten(f"{plan_record['name']}: {name}", 200),
            body=_step_body(plan_record, name, spec, marker_of[name]),
            state=state, listed=(spec['issue'],) if spec.get('issue') else (),
            close_comment=comment, confirm_closed=bool(comment),
            creates=not proposed and (plan_record['status'] != 'done' or failed), regression=failed,
            label_prefix=label_prefix, priority=resolve_priority(spec, plan_record),
            requires_markers=tuple(_step_marker(r, tracked, marker_of)
                                   for r in spec.get('requires', [])
                                   # a proposed plan's step without an issue never gets one
                                   if not issue_of(r) and ((r in tracked and not proposed) or '/' in r)),
            requires=(tuple(dict.fromkeys(n for r in spec['requires'] if (n := issue_of(r))))
                      if 'requires' in spec else None),
            parent=plan_record['name'], parent_issue=plan_record['issue'],
            branch=spec.get('branch', ''), prs=prs, trunk=trunk, adopts=_adopted_marker(spec)))
    return items


def _adopted_marker(spec: Mapping[str, Any]) -> str:
    """The marker of the step that `spec` was, from its `moved_from`, when it names its own issue."""
    moved = spec.get('moved_from')
    if not spec.get('issue') or not isinstance(moved, Mapping):
        return ''
    return _record_marker('plan', moved['plan'], moved['step'])


def plan_issue_desired(plan_record: Mapping[str, Any], label_prefix: str = DEFAULT_LABEL_PREFIX,
                       sha: str = '', results: Mapping[tuple[str, str], str] | None = None) -> list[Desired]:
    """The plan's own `issue`: its priority label is mirrored, and a `done` plan closes it.

    The close comment lists each step and its proof. A plan that is not `done` while every
    step is proved gets a `plan-complete` note, never drift. The issue is never created, so it holds for a
    `proposed` plan too.
    """
    if plan_record['status'] == 'abandoned':
        return []
    name = plan_record['name']
    proofs = {step: _step_proof(plan_record, step, sha, results) for step in plan_record['steps']}
    done = plan_record['status'] == 'done'
    lines = '\n'.join(f"- `{step}`: {text or 'no proof'}" for step, text in proofs.items())
    return [Desired(kind='plan', ident={'plan': name}, marker='',
                    title='', body='', state='closed' if done else 'open', listed=(plan_record['issue'],),
                    close_comment=(f"Plan `{name}` is done. Its steps:\n\n{lines}\n\n"
                                   f"<!-- ubiq-plan-closed: {name} -->") if done else '',
                    label_prefix=label_prefix, priority=plan_record.get('priority', ''), creates=False,
                    complete=not done and bool(proofs) and all(proofs.values()))]


def _decision_comment(decision: Mapping[str, Any], replacement: Mapping[str, Any] | None) -> str:
    """The generated comment body for an accepted, superseded, or rejected decision, between its markers."""
    name = decision['name']
    status = decision['status'] if replacement is None else (
        f"{decision['status']} by `{replacement['name']}` (answers #{replacement['question']}, "
        f"decided {replacement['decided']})")
    options = ', '.join(decision['options'])
    outcome = '\n'.join(f'- {line}' for line in decision['outcome'])
    return (f"<!-- ubiq-decision: {name} -->\n"
            f"**Decision `{name}`** ({status}), decided {decision['decided']} by {decision['by']}.\n\n"
            f"Options considered: {options}.\n\n**Outcome**\n\n{outcome}\n\n"
            f"Rationale: `{decision['path']}`. Generated by `ubiq sync github` from that record; "
            "edit the record, not this comment.\n"
            f"<!-- /ubiq-decision: {name} -->")


def decision_desired(decisions: Sequence[Mapping[str, Any]],
                     label_prefix: str = DEFAULT_LABEL_PREFIX) -> list[Desired]:
    """One `Desired` per decision, tracking the issue its `question` names.

    An `accepted`, `superseded`, or `rejected` decision is `closed` (so its question issue closes, never
    reopens) unless the record sets `closes: false`, and carries a generated comment; a `proposed` decision mirrors nothing. A
    superseded decision's comment names the decision that replaced it, and a rejected one's the accepted or superseded decision that rejects it.
    """
    from .decisions import REJECTER_STATUSES
    replaced_by = {d['rejects']: d for d in decisions if d.get('rejects') and d['status'] in REJECTER_STATUSES}
    replaced_by.update({d['supersedes']: d for d in decisions if d.get('supersedes')})
    items = []
    for d in decisions:
        done = d['status'] in ('accepted', 'superseded', 'rejected')
        comment = _decision_comment(d, replaced_by.get(d['name'])) if done else ''
        items.append(Desired(
            kind='decision', ident={'decision': d['name']}, marker='', title=d['name'], body='',
            state='closed' if done and d.get('closes', True) else 'open', listed=(d['question'],), label_prefix=label_prefix,
            comment=comment, comment_marker=f"<!-- ubiq-decision: {d['name']} -->" if done else ''))
    return items


def _step_marker(required: str, tracked: Mapping[str, Any], marker_of: Mapping[str, str]) -> str:
    """The marker of a required step: one in this plan, or `<plan>/<step>` in another."""
    if required in tracked:
        return marker_of[required]
    other, _, step = required.partition('/')
    return _record_marker('plan', other, step)


def backed_issue_numbers(cfg: Config, *, index: Index | None = None) -> set[int]:
    """Every issue number that a record selected by `sync.records` names as `issue`, `issues`, or `question`.

    This includes plan steps and criteria of any status, whether or not the sync mirrors them.
    """
    found: set[int] = set()

    def walk(value: Any, key: str = '') -> None:
        if isinstance(value, Mapping):
            for k, v in value.items():
                walk(v, str(k))
        elif isinstance(value, list):
            for v in value:
                walk(v, key)
        elif type(value) is int and value > 0 and key in ('issue', 'issues', 'question'):
            found.add(value)

    assert cfg.sync is not None
    index = index or Index(cfg)
    for kind in dict.fromkeys(record.kind for record in cfg.sync.records):
        for file in record_files(index, kind, skip_unreadable=True):  # E009 reports the rest
            walk(file.data)
    return found


def record_stacks(records: Mapping[str, Tracked]) -> list[Stack]:
    """A `Stack` for each record that lists a `pr`; a record's name is its ident."""
    pulls = {name: t.prs for name, t in records.items()}
    return [Stack({'record': name}, t.prs, _required_prs({'requires': t.requires}, pulls))
            for name, t in records.items() if t.prs]


def _load_feature(file: RecordFile) -> dict[str, Any]:
    """A feature record's frontmatter plus its repository path."""
    file.require('name', str)
    file.require('summary', str)
    return {**file.data, 'path': file.relative}


def feature_desired(feature: Mapping[str, Any], sha: str = '',
                    label_prefix: str = DEFAULT_LABEL_PREFIX,
                    results: Mapping[tuple[str, str], str] | None = None) -> list[Desired]:
    """One `Desired` for a feature record: open while `planned`, closed once `shipped`.

    A record with no `status` is shipped. `issue` is tracked like a goal criterion's.
    A record with `scenario: true` ships exactly when every scenario tagged with its name in
    `<feature>.feature` passed in `results`; a failed one opens a regression once the issue
    closed. A shipped record with a `review` closes with the review in its comment.
    """
    name = feature['name']
    marker = _record_marker('feature', name)
    try:
        status_shipped = feature_status(feature) == 'shipped'
    except PlanError as exc:
        raise SyncError(f"{feature['path']}: {exc}") from exc
    where = _feature_path(feature)
    bound = proof.executable(feature)
    outcome = _executable_outcome(feature, where, name, results) if bound else None
    shipped = outcome == 'passed' if bound else status_shipped
    if bound and feature.get('scenario') is True and not proof.cited(feature):
        proved = f"every scenario tagged `@{name}` in `{where}` passed"
    elif bound:
        proved = _executable_text(feature, where, name, sha).rstrip('.')
    else:
        proved = _review_text(feature) if shipped else ''
    requires = ', '.join(f"`{r}`" for r in feature.get('requires') or []) or 'none'
    body = (f"Feature `{name}`, planned in `{feature['path']}`.\n\n{feature['summary']}\n\n"
            f"Specified in `{feature.get('docs', '')}`. Requires: {requires}.\n\n"
            + (f"The scenarios tagged `@{name}` in `{where}` prove it. It ships when all of them "
               "pass on `main`; nobody marks it by hand.\n\n" if feature.get('scenario') is True and not proof.cited(feature) else
               "The tests it cites in `checks:` prove it"
               + (f", with the scenarios tagged `@{name}` in `{where}`" if feature.get('scenario') is True else "")
               + ". It ships when all of them pass on `main`; nobody marks it by hand.\n\n" if bound else
               "When the feature ships, set `status: shipped` in the record. The merge closes "
               "this issue.\n\n")
            + f"<!-- {marker} -->\n")
    comment = (f"Feature `{name}` is `shipped` at {sha or 'the merged commit'}"
               + (f": {proved}." if proved else ".") + f"\n\n<!-- ubiq-feature-closed: {name} -->")
    return [Desired(
        kind='feature', ident={'feature': name}, marker=marker,
        title=textwrap.shorten(f"{name}: {feature['summary']}", 200), body=body,
        state='closed' if shipped else 'open',
        listed=(feature['issue'],) if 'issue' in feature else (),
        close_comment=comment if shipped else '', priority=feature.get('priority', ''),
        label_prefix=label_prefix, regression=outcome == 'failed',
        confirm_closed=bool(proved) and shipped)]


def desired_from_config(cfg: Config, sha: str = '',
                        records: Mapping[str, Tracked] | None = None,
                        results: Mapping[tuple[str, str], str] | None = None, *,
                        index: Index | None = None) -> list[Desired]:
    """Desired state for every record file that `sync.records` selects, read through `index`
    (a new one when omitted).

    `results` holds scenario outcomes (`scenarios.load_results`); without them, scenario-bound
    criteria and the goals that contain them have no scenario proof.
    """
    index = index or Index(cfg)
    return _Records(cfg, index).desired(sha, tracked_records(cfg, index=index) if records is None else records,
                                        results)


# -- record kinds: one adapter per kind, and the records one sync run reads -------------

@dataclass(frozen=True)
class _Context:
    """What a sync run gives every kind to build its desired items."""
    sha: str
    label_prefix: str
    numbers: Mapping[str, int]  # normalized record name -> `issue`, to resolve `requires`
    pulls: Mapping[str, tuple[int, ...]]  # normalized record name -> `pr`, for stacks
    prioritized_only: bool
    results: Mapping[tuple[str, str], str] | None


class _Kind:
    """One record kind in the sync: how its records load, the items they mirror, and
    the markers that find their issues. A new kind is one subclass in `_KINDS`."""
    name = ''
    # Its scenarios are tagged with record or step names (`@demo`), not criterion labels.
    named_tags = False

    def load(self, index: Index) -> list[dict[str, Any]]:
        """Its records in path order. A record that cannot be read as this kind is a SyncError."""
        try:
            return [self.read(file) for file in record_files(index, self.name)]
        except RecordError as exc:
            raise SyncError(str(exc)) from exc

    def read(self, file: RecordFile) -> dict[str, Any]:
        """One record of this kind; raises RecordError, as `file.require` does."""
        raise NotImplementedError

    def desired(self, records: list[dict[str, Any]], context: _Context) -> list[Desired]:
        raise NotImplementedError

    def markers(self, records: list[dict[str, Any]]) -> set[str]:
        """Markers of its current records, including those that mirror no issue yet."""
        return set()


class _Decisions(_Kind):
    name = 'decision'

    def read(self, file: RecordFile) -> dict[str, Any]:
        from .decisions import decision_record
        return decision_record(file)

    def desired(self, records: list[dict[str, Any]], context: _Context) -> list[Desired]:
        return decision_desired(records, context.label_prefix)


class _Goals(_Kind):
    name = 'goal'

    def read(self, file: RecordFile) -> dict[str, Any]:
        return load_goal(file)

    def desired(self, records: list[dict[str, Any]], context: _Context) -> list[Desired]:
        goal_issues = {g['name']: g['issue'] for g in records}
        items: list[Desired] = []
        for goal in records:
            items += goal_desired(goal, context.sha, context.label_prefix, context.numbers, context.pulls,
                                  goal_issues, prioritized_only=context.prioritized_only, results=context.results)
        return items + goal_issue_desired(records, context.sha, context.results)

    def markers(self, records: list[dict[str, Any]]) -> set[str]:
        return {marker for goal in records
                for marker in (_record_marker('goal', goal['name']),
                               *(_record_marker('goal', goal['name'], ac) for ac in goal['criteria']))}


class _Plans(_Kind):
    name = 'plan'
    named_tags = True

    def read(self, file: RecordFile) -> dict[str, Any]:
        return load_plan(file)

    def desired(self, records: list[dict[str, Any]], context: _Context) -> list[Desired]:
        names = [p['name'] for p in records]
        for name in dict.fromkeys(n for n in names if names.count(n) > 1):
            files = ', '.join(p['path'] for p in records if p['name'] == name)
            print(f"warning: plan name '{name}' is used by {files}; a `requires` through it may name the wrong step",
                  file=sys.stderr)
        step_issues = {f"{p['name']}/{step}": spec['issue'] for p in records for step, spec in p['steps'].items()
                       if spec.get('issue')}
        items: list[Desired] = []
        for plan_record in records:
            items += plan_issue_desired(plan_record, context.label_prefix, context.sha, context.results)
            items += plan_desired(plan_record, context.label_prefix, step_issues,
                                  sha=context.sha, results=context.results)
        return items

    def markers(self, records: list[dict[str, Any]]) -> set[str]:
        return {_record_marker('plan', p['name'], step) for p in records for step in p['steps']}


class _Features(_Kind):
    name = 'feature'
    named_tags = True

    def read(self, file: RecordFile) -> dict[str, Any]:
        return _load_feature(file)

    def desired(self, records: list[dict[str, Any]], context: _Context) -> list[Desired]:
        return [item for feature in records
                for item in feature_desired(feature, context.sha, context.label_prefix, context.results)]

    def markers(self, records: list[dict[str, Any]]) -> set[str]:
        return {_record_marker('feature', f['name']) for f in records}


# Desired items follow this order.
_KINDS: tuple[_Kind, ...] = (_Decisions(), _Goals(), _Plans(), _Features())


def _fails(kind: _Kind, record: dict[str, Any], context: _Context) -> bool:
    try:
        kind.desired([record], context)
    except (KeyError, TypeError, AttributeError):
        return True
    return False


class _Records:
    """The records `sync.records` selects for one sync run; each kind loads once."""

    def __init__(self, cfg: Config, index: Index | None = None):
        assert cfg.sync is not None
        self.cfg = cfg
        self.index = index or Index(cfg)
        self._loaded: dict[str, list[dict[str, Any]]] = {}

    def configured(self, kind: _Kind) -> bool:
        assert self.cfg.sync is not None
        return any(record.kind == kind.name for record in self.cfg.sync.records)

    def of(self, kind: _Kind) -> list[dict[str, Any]]:
        if kind.name not in self._loaded:
            self._loaded[kind.name] = kind.load(self.index) if self.configured(kind) else []
        return self._loaded[kind.name]

    def desired(self, sha: str, tracked: Mapping[str, Tracked],
                results: Mapping[tuple[str, str], str] | None) -> list[Desired]:
        sync = self.cfg.sync
        assert sync is not None
        context = _Context(sha, sync.label_prefix,
                           {name: t.issue for name, t in tracked.items() if t.issue is not None},
                           {name: t.prs for name, t in tracked.items()},
                           sync.create == 'prioritized', results)
        return [item for kind in _KINDS for item in self._kind_desired(kind, context)] + _part_of_records(self.index)

    def _kind_desired(self, kind: _Kind, context: _Context) -> list[Desired]:
        """A kind's items. A record whose nested field has the wrong shape is a SyncError that names it."""
        records = self.of(kind)
        try:
            return kind.desired(records, context)
        except (KeyError, TypeError, AttributeError) as exc:
            culprit = next((r for r in records if _fails(kind, r, context)), None)
            where = f"{culprit['path']}: " if culprit and 'path' in culprit else f'{kind.name} records: '
            raise SyncError(f'{where}malformed {kind.name} record ({type(exc).__name__}: {exc}); '
                            'run ubiq check for the schema error') from exc

    def markers(self) -> set[str]:
        """Markers for current records, including records that do not currently mirror issues."""
        return {marker for kind in _KINDS for marker in kind.markers(self.of(kind))}

    def named_tags(self) -> bool:
        """Whether scenario results may tag a record or step name."""
        return any(kind.named_tags and self.configured(kind) for kind in _KINDS)


def tracked_kinds_and_records(cfg: Config, *, index: Index | None = None) -> list[tuple[str, dict[str, Any]]]:
    """(kind, record) for each goal, plan, and feature record that `sync.records` selects, read through `index`."""
    records = _Records(cfg, index)
    return [(kind.name, record) for kind in _KINDS if kind.name in ('goal', 'plan', 'feature')
            for record in records.of(kind)]


def _part_of_records(index: Index) -> list[Desired]:
    cfg = index.config
    record_issues: dict[tuple[str, str], set[int]] = {}
    children: set[tuple[str, int, str, str]] = set()
    by_path: dict[Path, tuple[dict[str, Any], set[str]]] = {}
    for file in schema_files(index):
        namespaces = {a.ref.ns for a in file.annotations
                      if a.ref.edge == 'part_of' and a.steps == (('key', 'part_of'),)}
        by_path.setdefault(file.path, (file.data, set()))[1].update(namespaces)
    for path, (data, parent_namespaces) in sorted(by_path.items(), key=lambda item: item[0]):
        name, number = data.get('name'), data.get('issue')
        if not isinstance(name, str) or type(number) is not int or number < 1:
            continue
        for rule in cfg.glossary:
            if rule.glob.matches(path):
                key = (normalize(rule.ns or DEFAULT_NS), normalize(name))
                record_issues.setdefault(key, set()).add(number)
        parents = data.get('part_of')
        if (len(parent_namespaces) == 1 and isinstance(parents, list)
                and len(parents) == 1 and isinstance(parents[0], str)):
            children.add((name, number, parents[0], next(iter(parent_namespaces))))
    items = []
    for name, number, parent, namespace in sorted(children):
        parent_numbers = record_issues.get((normalize(namespace), normalize(parent)), set())
        if len(parent_numbers) == 1:
            items.append(Desired('record', {'record': name}, '', '', '', 'open', listed=(number,),
                                 parent=parent, parent_issue=next(iter(parent_numbers))))
    return items


# -- planner: desired vs snapshot -> actions ---------------------------------------

def _marked(snapshot: Iterable[Issue]) -> dict[str, list[Issue]]:
    index: dict[str, list[Issue]] = {}
    for issue in snapshot:
        if (issue.get('user') or {}).get('login') != BOT:
            continue
        raw = (issue.get('body') or '').rstrip()
        if raw.endswith(BLOCKED_END):
            before, start, _ = raw.rpartition(BLOCKED_BEGIN)
            if start:
                raw = before.rstrip()
        fences: list[tuple[str, int, int]] = []
        body = blank_code(raw, fences)
        markers = dict.fromkeys(match.group(1) for match in MARKER_RE.finditer(body))
        # Generated issue metadata follows the copied prose, even if that prose leaves
        # a fence open to the end of the body, and even if lines were added after it.
        if fences and fences[-1][2] == len(raw):
            markers.update(dict.fromkeys(m.group(1) for m in MARKER_RE.finditer(raw, fences[-1][1])))
        if footer := MARKER_RE.fullmatch(raw.rsplit('\n', 1)[-1]):
            markers[footer.group(1)] = None
        for marker in markers:
            index.setdefault(marker, []).append(issue)
    return index


def _tracking_marked(issues: Sequence[Issue]) -> list[int]:
    """The numbers of the issues that carry a record's marker and that the record tracks.

    A closed `not_planned` duplicate is not tracked while an open issue carries the same
    marker: the open one is the record's issue, and the duplicate was closed on purpose.
    """
    any_open = any(i.get('state') == 'open' for i in issues)
    return [i['number'] for i in issues
            if not (any_open and i.get('state') == 'closed' and i.get('state_reason') == 'not_planned')]


def _fact_exists(item: Desired, tracked: Sequence[int], issues: Mapping[int, Issue]) -> list[Action]:
    """An open record needs an issue; create one when none tracks it."""
    if item.state != 'open' or not item.creates:
        return []
    if tracked and not (item.regression and all(issues.get(n, {}).get('state') == 'closed' for n in tracked)):
        return []
    labels = [item.label_prefix + item.priority] if _mirrors_priority(item) else []
    body = set_blocked_by(item.body, item.requires_prs)
    title = textwrap.shorten(f"Regression: {item.title}", 200) if tracked else item.title
    return [{'action': 'create', **item.ident, 'title': title, 'body': body,
             **({'labels': labels} if labels else {}),
             **({'parent_issue': item.parent_issue} if item.parent_issue else {})}]


def _fact_state(item: Desired, tracked: Sequence[int], issues: Mapping[int, Issue]) -> list[Action]:
    """A done record closes its open issues. Never reopen: an open record leaves state alone.

    A deferred criterion closes them with `reason: not_planned`.
    """
    if item.state != 'closed':
        return []
    extra = {} if item.close_reason == 'completed' else {'reason': item.close_reason}
    return [{'action': 'close', **item.ident, 'issue': n, 'comment': item.close_comment, **extra}
            for n in tracked if issues.get(n, {}).get('state') == 'open']


def _fact_not_planned(item: Desired, tracked: Sequence[int], issues: Mapping[int, Issue]) -> list[Action]:
    """A goal criterion's issue closed as not planned on GitHub while the record is not `deferred` is drift.

    The sync never reopens, so it only warns: defer the criterion in frontmatter, or reopen the issue.
    """
    if item.kind != 'goal' or 'criterion' not in item.ident or item.deferred:
        return []
    return [{'action': 'warn', **item.ident, 'issue': n,
             'reason': 'issue is closed as not planned but the criterion is not deferred; '
                       'set `assessment: deferred` with the reason in `gap`, or reopen the issue'}
            for n in tracked if issues.get(n, {}).get('state') == 'closed'
            and issues[n].get('state_reason') == 'not_planned']


def _fact_plan_complete(item: Desired, tracked: Sequence[int], issues: Mapping[int, Issue]) -> list[Action]:
    """A plan with every step proved that is not `done` gets a note: set its status to `done`.

    Whether the plan is finished is a person's call (it may still gain steps), so the note is
    never drift and never fails a run, like `needs-attention`."""
    if not item.complete:
        return []
    return [{'action': 'plan-complete', **item.ident,
             'reason': 'every step is proved; set the plan status to done so its issue closes'}]


def _holds_open(item: Desired, number: int) -> bool:
    """Whether the open record `item` needs issue `number` open until the record is proved.

    The plan's own issue is judged by its completion, and a failed scenario opens a new issue.
    A criterion's work items (its listed issues) may close before it is met; only its own counts.
    """
    if item.state != 'open' or item.regression or item.kind == 'plan':
        return False
    return not ('criterion' in item.ident and number in item.listed)


def _fact_closed_unproved(item: Desired, tracked: Sequence[int], issues: Mapping[int, Issue]) -> list[Action]:
    """A tracked issue closed while its record is not done is drift: prove the record or reopen the issue.

    Work items a criterion lists in `issues:` may close before the criterion is met, so only
    its own issue counts. A failed scenario opens a new issue, and a criterion issue closed as
    not planned has its own `warn` (`_fact_not_planned`).
    """
    return [{'action': 'closed-unproved', **item.ident, 'issue': n,
             'reason': 'issue is closed but the record is not done; prove the record, or reopen the issue'}
            for n in tracked if _holds_open(item, n) and issues.get(n, {}).get('state') == 'closed'
            and not (item.kind == 'goal' and 'criterion' in item.ident
                     and issues[n].get('state_reason') == 'not_planned')]


def _closed_marker(comment: str) -> str:
    match = CLOSED_MARKER_RE.search(comment.rsplit('\n', 1)[-1])
    return match.group(1) if match else ''


def _proof_markers(comments: Iterable[Issue]) -> set[str]:
    return {m.group(1) for c in comments if (c.get('user') or {}).get('login') == BOT
            for m in CLOSED_MARKER_RE.finditer(c.get('body') or '')}


def _has_proof_comment(comment: str, comments: Sequence[Issue]) -> bool:
    # An exact copy already states the verified proof, including when --apply used a personal token.
    return any(c.get('body') == comment for c in comments) or _closed_marker(comment) in _proof_markers(comments)


def _fact_confirm(item: Desired, tracked: Sequence[int], issues: Mapping[int, Issue]) -> list[Action]:
    """A proved item's issue that closed without the sync's comment gets it now.

    GitHub closes an issue when a pull request that names it with a closing keyword
    merges, before the sync runs, and a person can close one by hand. The comment records
    the proof. It reads the comments that `with_comments` added to the snapshot
    (`ubiq_comments`); without them nothing is known, so nothing is done.
    """
    if item.state != 'closed' or not item.confirm_closed or not item.close_comment:
        return []
    return [{'action': 'comment', **item.ident, 'issue': n, 'comment': item.close_comment}
            for n in tracked
            if issues.get(n, {}).get('state') == 'closed'
            and 'ubiq_comments' in issues[n]
            and not _has_proof_comment(item.close_comment, issues[n]['ubiq_comments'])]


def confirmable(desired: Iterable[Desired], snapshot: Sequence[Issue]) -> list[int]:
    """Closed issues whose bot comments `_fact_confirm` must read."""
    by_marker = _marked(snapshot)
    state = {i['number']: i.get('state') for i in snapshot}
    found: list[int] = []
    for item in desired:
        if item.state == 'closed' and item.confirm_closed:
            numbers = [*item.listed, *(i['number'] for i in by_marker.get(item.marker, []))]
            found += [n for n in numbers if state.get(n) == 'closed']
    return list(dict.fromkeys(found))


def _mirrors_priority(item: Desired) -> bool:
    # An empty prefix would own every label, so it owns none.
    return bool(item.priority and item.label_prefix.strip())


def _label_names(issue: Issue) -> list[str]:
    return [label['name'] if isinstance(label, Mapping) else str(label)
            for label in issue.get('labels') or []]


def _fact_priority(item: Desired, tracked: Sequence[int], issues: Mapping[int, Issue]) -> list[Action]:
    """An open issue carries exactly one label with the prefix: `label_prefix + priority`.

    Only labels that start with the prefix are added or removed; every other label is
    left alone, and so is the issue when the record sets no `priority`. A label that
    someone changed on GitHub is a `label` action, which is drift. Names compare
    without regard to case, as GitHub does.
    """
    if not _mirrors_priority(item) or item.state != 'open':
        return []
    prefix, want = item.label_prefix.casefold(), (item.label_prefix + item.priority)
    actions: list[Action] = []
    for n in tracked:
        issue = issues.get(n)
        if issue is None or issue.get('state') != 'open':
            continue
        names = _label_names(issue)
        remove = [x for x in names if x.casefold().startswith(prefix) and x.casefold() != want.casefold()]
        add = [] if any(x.casefold() == want.casefold() for x in names) else [want]
        if add or remove:
            actions.append({'action': 'label', **item.ident, 'issue': n, 'add': add, 'remove': remove})
    return actions


# -- requires: blocked-by links and the generated "Blocked by" line ----------------

BLOCKED_BEGIN = '<!-- ubiq-blocked-by:begin -->'
BLOCKED_END = '<!-- ubiq-blocked-by:end -->'
BLOCKED_SPAN_RE = re.compile(f'{re.escape(BLOCKED_BEGIN)}.*?{re.escape(BLOCKED_END)}', re.DOTALL)


def set_blocked_by(body: str, prs: Sequence[int]) -> str:
    """`body` with the generated section naming `prs`; text outside the markers is untouched.

    GitHub rejects a pull request as a blocker, so a `pr: <n>` entry is only text. An
    existing section is replaced in place, or removed when `prs` is empty; a missing
    one is appended after the body.
    """
    if not prs:
        return BLOCKED_SPAN_RE.sub('', body, count=1)
    section = (f"{BLOCKED_BEGIN}\nBlocked by: {', '.join(f'#{n}' for n in prs)} "
               f"(pull requests, generated from `requires`)\n{BLOCKED_END}")
    if BLOCKED_SPAN_RE.search(body):
        return BLOCKED_SPAN_RE.sub(lambda _: section, body, count=1)
    return (body if body.endswith('\n') else body + '\n') + '\n' + section + '\n'


def _fact_requires(item: Desired, tracked: Sequence[int], issues: Mapping[int, Issue]) -> list[Action]:
    """An open issue is blocked by exactly the issues its record `requires`.

    Missing links are `link` actions and extra links are `unlink` actions (drift). A
    record that sets no `requires` leaves links alone. A required record whose issue is
    not in the snapshot is a `warn`.
    """
    if item.requires is None or item.state != 'open':
        return []
    actions: list[Action] = []
    for n in tracked:
        issue = issues.get(n)
        if issue is None or issue.get('state') != 'open':
            continue
        have = {b['number']: b for b in issue.get('blocked_by') or []}
        want = [b for b in item.requires if b != n]
        for b in want:
            blocker = issues.get(b)
            if blocker is None or 'id' not in blocker:
                actions.append({'action': 'warn', **item.ident, 'issue': b,
                                'reason': 'required record has no issue'})
            elif b not in have:
                actions.append({'action': 'link', **item.ident, 'issue': n, 'blocked_by': b,
                                'issue_id': blocker['id']})
        actions += [{'action': 'unlink', **item.ident, 'issue': n, 'blocked_by': b, 'issue_id': link.get('id')}
                    for b, link in have.items() if b not in want]
    return actions


def _fact_body(item: Desired, tracked: Sequence[int], issues: Mapping[int, Issue]) -> list[Action]:
    """An open issue's body holds the generated "Blocked by" section for the `pr:` entries,
    and the item's own marker in place of the one it `adopts`."""
    if item.state != 'open':
        return []
    actions: list[Action] = []
    for n in tracked:
        issue = issues.get(n)
        if issue is None or issue.get('state') != 'open':
            continue
        body = issue.get('body') or ''
        new = set_blocked_by(_readopt(body, item), item.requires_prs)
        if new != body:
            actions.append({'action': 'body', **item.ident, 'issue': n, 'body': new})
    return actions


def _readopt(body: str, item: Desired) -> str:
    """`body` with the marker comment of the step `item` adopts replaced by `item`'s own marker."""
    if not item.adopts or not item.marker:
        return body
    return body.replace(f"<!-- {item.adopts} -->", f"<!-- {item.marker} -->")


# -- pull requests: the stack check and the derived `status: in review` label --------

STATUS_PREFIX = 'status: '
CLOSED_PULL_PAGES = 3  # closed pull requests read per sync: the 300 most recently updated
IN_REVIEW = STATUS_PREFIX + 'in review'
IN_PROGRESS = STATUS_PREFIX + 'in progress'
# `Closes #12`, `fixed: #12`, `Resolves owner/repo#12`: GitHub's closing keywords.
CLOSING_RE = re.compile(r'\b(?:close[sd]?|fix(?:e[sd]?)?|resolve[sd]?)\b:?[ \t]+(?:([\w.-]+/[\w.-]+))?#(\d+)',
                        re.IGNORECASE)

# `Re-lands #12`: a pull request that brings a stranded pull request's work to the trunk.
RELANDS_RE = re.compile(r'\bre-?lands?\b:?[ \t]+(?:([\w.-]+/[\w.-]+))?#(\d+)', re.IGNORECASE)
REFS_RE = re.compile(r'\b(?:refs?|references|part[ \t]+of)\b:?[ \t]+(?:([\w.-]+/[\w.-]+))?#(\d+)', re.IGNORECASE)
BRANCH_ISSUE_RE = re.compile(r'(?:^|[/_-])issue-(\d+)(?=$|[/_-])', re.IGNORECASE)

Pull = Mapping[str, Any]


def referenced_numbers(text: str | None, repo: str = '') -> tuple[int, ...]:
    """Issue numbers a commit message names with `Refs #n` / `Part of #n` or a closing keyword."""
    prose = blank_code(text or '')
    return tuple(dict.fromkeys(int(m.group(2)) for regex in (REFS_RE, CLOSING_RE) for m in regex.finditer(prose)
                               if not m.group(1) or m.group(1).casefold() == repo.casefold()))


def branch_numbers(branch: str) -> tuple[int, ...]:
    """Issue numbers a branch name carries as `issue-<n>`, e.g. `feature/issue-70-records`."""
    return tuple(dict.fromkeys(int(n) for n in BRANCH_ISSUE_RE.findall(branch)))


def _body_numbers(regex: re.Pattern[str], body: str | None, repo: str) -> tuple[int, ...]:
    """Numbers `regex` names in a pull request body, outside code, comments and quotes."""
    prose = blank_code(body or '')
    prose = HTML_COMMENT_RE.sub('', prose)
    prose = re.sub(r'(?m)^[ \t]{0,3}>[^\n]*', '', prose)
    return tuple(dict.fromkeys(int(m.group(2)) for m in regex.finditer(prose)
                               if not m.group(1) or m.group(1).casefold() == repo.casefold()))


def closing_numbers(body: str | None, repo: str = '') -> tuple[int, ...]:
    """Issue numbers that a pull request body closes in `repo` (a bare `#n` or `repo#n`)."""
    return _body_numbers(CLOSING_RE, body, repo)


def relanded_numbers(body: str | None, repo: str = '') -> tuple[int, ...]:
    """Pull request numbers that a pull request body says it re-lands (`Re-lands #n`)."""
    return _body_numbers(RELANDS_RE, body, repo)


HUNK_RE = re.compile(r'^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@')


def edited_steps(text: str, patch: str) -> set[str]:
    """The steps whose frontmatter lines a unified diff `patch` changes; `text` is the file after it.

    A deleted line counts for the line above it, so deleting a whole step names the step before.
    """
    touched: set[int] = set()
    line = 0
    for row in patch.splitlines():
        hunk = HUNK_RE.match(row)
        if hunk:
            line = int(hunk.group(1))
        elif row.startswith('-'):
            touched.add(line - 1)
        elif row.startswith('+'):
            touched.add(line)
            line += 1
        elif not row.startswith('\\'):  # `\ No newline at end of file` is not a line
            line += 1
    lines = text.splitlines()
    owner: dict[int, str] = {}
    if not lines or lines[0].strip() != '---':
        return set()
    in_steps, indent, step = False, '', ''
    for number, row in enumerate(lines[1:], start=2):
        if row.strip() == '---':
            break
        if row and not row[0].isspace():
            in_steps, indent, step = row.startswith('steps:'), '', ''
            continue
        if in_steps and row.strip() and not row.lstrip().startswith('#'):
            indent = indent or row[:len(row) - len(row.lstrip())]
            key = re.match(rf'{indent}([^\s#][^:]*):', row)
            step = key.group(1).strip('\'"') if key else step
        if step:
            owner[number] = step
    return {owner[n] for n in touched if n in owner}


def _contested_steps(items: Iterable[tuple[Desired, Sequence[int]]], pulls: Mapping[int, Pull]) -> list[Action]:
    """A `contested-step` note for each plan step that two or more open pull requests work on.

    A pull request works on a step when it references one of the step's issues (`Refs`, a closing
    keyword, an `issue-<n>` branch), carries the step's marker in its body, or edits the step in the
    plan's frontmatter. Pull requests the step lists in its `pr` are expected, so a step whose working
    pull requests are all listed is quiet.
    """
    notes: list[Action] = []
    for item, tracked in items:
        if item.kind != 'plan-step':
            continue
        own = _record_marker('plan', item.ident['plan'], item.ident['step'])
        working = [n for n, pull in sorted(pulls.items())
                   if set(tracked) & {i for k in ('closes', 'keyword_closes', 'closing_intent', 'refs', 'mentions')
                                      for i in pull.get(k, ())}
                   or own in pull.get('markers', ())
                   or (item.ident['plan'], item.ident['step']) in pull.get('steps', ())]
        if len(working) > 1 and not set(working) <= set(item.prs):
            names = ', '.join(f'#{n}' for n in working)
            notes.append({'action': 'contested-step', **item.ident, 'prs': working,
                          'reason': f"open pull requests {names} all work on step {item.ident['step']} of plan "
                                    f"{item.ident['plan']}; agree which one goes on, or list them in its pr"})
    return notes


def _restarted_steps(items: Iterable[tuple[Desired, Sequence[int]]], pulls: Mapping[int, Pull],
                     closed: Sequence[Pull], issues: Mapping[int, Issue]) -> list[Action]:
    """A `restarted-step` finding for each landed plan step (proved, or one of its issues closed) that
    an open pull request works on while a merged pull request that covers it is missing from its `pr`.

    A missing `pr` makes a landed step look free, so an agent can start it again. The open pull request
    works on the step when the step lists it in `pr`, or `landed.covers` it; a merged one landed the
    step when it reached the trunk and covers it. Listing the merged pull request in the step's `pr`
    answers it: the step then says its work landed, and the open one adds to it. A step still in
    progress, whose work lands across several pull requests, is not reported.
    """
    found: list[Action] = []
    for item, tracked in items:
        if item.kind != 'plan-step' or not (
                item.state == 'closed' or any(issues.get(n, {}).get('state') == 'closed' for n in tracked)):
            continue
        plan_name, step = item.ident['plan'], item.ident['step']
        merged = sorted(p['number'] for p in closed if landed.landed(p) and p['number'] not in item.prs
                        and landed.covers(p, plan_name, step, item.branch, tracked))
        working = sorted(n for n, pull in pulls.items()
                         if n in item.prs or landed.covers(pull, plan_name, step, item.branch, tracked))
        if merged and working:
            done = ', '.join(f'#{n}' for n in merged)
            names = ', '.join(f'#{n}' for n in working)
            found.append({'action': 'restarted-step', **item.ident, 'prs': working, 'landed': merged,
                          'listed': list(item.prs),
                          'reason': f"step {step} of plan {plan_name} already landed in {done}, which its pr does "
                                    f"not list, and open pull request {names} works on it; check the merged work "
                                    f"before starting, then list {done} in the step's pr or close {names}"})
    return found


def _stack_of(item: Desired) -> Stack:
    return Stack(item.ident, item.prs, item.required_prs)


def _bases_below(base: str, pulls: Mapping[int, Pull]) -> set[str]:
    """`base` and every branch under it in a stack: follow each open pull request whose
    head is the branch down to its own base, until a branch no open pull request heads."""
    base_of = {p['head']: p['base'] for p in pulls.values()}
    seen: set[str] = set()
    while base not in seen:
        seen.add(base)
        if base not in base_of:
            break
        base = base_of[base]
    return seen


def _stack_findings(stack: Stack, pulls: Mapping[int, Pull]) -> list[Action]:
    """A `stack` action when an open pull request of the record is not stacked on the
    head branch of an open pull request of a record it requires.

    The required head may be the base itself or any branch below it in the stack, so a
    linear stack may hold unrelated pull requests between the two. A record whose
    required records have no open pull request makes no claim (those merged, and the
    pull request targets the trunk). With several required records, the stack may hold
    any of their heads. Report only: the sync never retargets a pull request.
    """
    wanted = {r: pulls[r]['head'] for _, prs in stack.required for r in prs
              if r in pulls and r not in stack.prs}
    if not wanted:
        return []
    heads = set(wanted.values())
    names = [name for name, prs in stack.required if any(r in wanted for r in prs)]
    return [{'action': 'stack', **stack.ident, 'pr': n, 'base': pulls[n]['base'],
             'expected': sorted(heads), 'requires': names,
             'reason': "pull request is not stacked on the head branch of a required record's pull request"}
            for n in stack.prs if n in pulls and not heads & _bases_below(pulls[n]['base'], pulls)]


def _step_landed_at(item: Desired, closed: Sequence[Pull]) -> str:
    """When a closed plan step landed: the latest `merged_at` of its listed pull requests.

    Empty while the step is open, lists none, or any listed one is not a merged pull request
    among `closed`. A landed step's branch is spent, so `step-pr` skips pull requests from it
    created later: sessions reuse a branch name for unrelated work.
    """
    merged = {p['number']: p.get('merged_at') or '' for p in closed if p.get('merged')}
    if item.state != 'closed' or not item.prs or not all(merged.get(n) for n in item.prs):
        return ''
    return max(merged[n] for n in item.prs)


def _landing_findings(closed: Sequence[Pull], open_pulls: Mapping[int, Pull], by_number: Mapping[int, Issue],
                     tracker: Mapping[int, Mapping[str, str]]) -> list[Action]:
    """Findings from closed pull requests that did not merge into the trunk (a stacked base).

    `pr-landed`: a merged stacked pull request, reachable from the trunk, said it closes an
    issue that is still open (GitHub only acts on a closing keyword for the default branch).
    `stranded`: a pull request merged into a branch that had already landed, so its head is
    not on the trunk, unless a pull request merged into the trunk says `Re-lands #<n>` for it.
    `base-landed`: an open pull request still based on a landed branch.
    Report only: the record stays the source, so the fix is to prove the record or retarget.
    """
    landed = {p['head'] for p in closed if p.get('merged') and p.get('trunk')}
    relanded = {n for p in closed if p.get('merged') and p.get('trunk') for n in p.get('relands', ())}
    found: list[Action] = []
    for pull in closed:
        if not pull.get('merged') or pull.get('trunk'):
            continue
        if pull.get('reachable'):
            found += [{'action': 'pr-landed', 'issue': n, 'pr': pull['number'], 'record': dict(tracker[n]) if n in tracker else None,
                       'reason': 'pull request closed this issue on a stacked base and its commits reached the trunk; '
                                 'prove the record or add one'}
                      for n in pull.get('closes', ()) if by_number.get(n, {}).get('state') == 'open']
        elif pull.get('reachable') is False and pull['base'] in landed and pull['number'] not in relanded:
            found.append({'action': 'stranded', 'pr': pull['number'], 'base': pull['base'], 'commit': pull.get('sha', ''),
                          'reason': 'pull request merged into a branch that had already landed; its commits are not on the trunk'})
    found += [{'action': 'base-landed', 'pr': n, 'base': pull['base'],
               'reason': 'the base branch already landed; change the base of the pull request to the trunk'}
              for n, pull in open_pulls.items() if pull['base'] in landed]
    return found


def _fact_status(ident: Mapping[str, str], tracked: Sequence[int], issues: Mapping[int, Issue],
                in_review: set[int], started: set[int], keep_manual: bool = False) -> list[Action]:
    """An open issue carries one derived status label: `status: in review` while an
    implementing pull request is open, else `status: in progress` while a branch for it exists.

    The labels are derived, so they are stored nowhere in the record. A closed issue, or an
    open one with neither a pull request nor a branch, carries neither. Every other
    `status: ` label is left alone. They are independent of `sync.label_prefix`. With
    `keep_manual` (issues no record tracks) an open issue only gains a label: a hand-added
    one stays, except `in progress` once the pull request's `in review` replaces it.
    """
    actions: list[Action] = []
    for n in tracked:
        issue = issues.get(n)
        if issue is None:
            continue
        names, add, remove = _label_names(issue), [], []
        is_open = issue.get('state') == 'open'
        for label, wanted in ((IN_REVIEW, is_open and n in in_review),
                              (IN_PROGRESS, is_open and n not in in_review and n in started)):
            have = [x for x in names if x.casefold() == label]
            if wanted and not have:
                add.append(label)
            elif have and not wanted and not (keep_manual and is_open and not (label == IN_PROGRESS and n in in_review)):
                remove += have
        if add or remove:
            actions.append({'action': 'label', **ident, 'issue': n, 'add': add, 'remove': remove})
    return actions


def _fact_stack(item: Desired, tracked: Sequence[int], issues: Mapping[int, Issue],
               pulls: Mapping[int, Pull]) -> list[Action]:
    return _stack_findings(_stack_of(item), pulls)


# Each pull-request fact: (item, tracked issue numbers, issues, open pulls by number) -> actions.
PR_FACTS: tuple[Callable[[Desired, Sequence[int], Mapping[int, Issue], Mapping[int, Pull]], list[Action]], ...] = (
    _fact_stack,)

def _fact_part_of(item: Desired, tracked: Sequence[int], issues: Mapping[int, Issue]) -> list[Action]:
    """Each issue that tracks the record is a sub-issue of the parent record's issue.

    An issue missing from the parent's `sub_issues` (the snapshot's list of its children)
    is a `link`; GitHub allows one parent per issue, so the link replaces any other parent.
    A record whose parent has no `issue` plans nothing, and a parent that is not an issue
    gets a `warn`. A sub-issue that GitHub holds but no record asks for is `unlink`,
    planned across items by `_unexpected_sub_issues`.
    """
    if not item.parent_issue:
        return []
    parent = issues.get(item.parent_issue)
    if parent is None:
        return [{'action': 'warn', **item.ident, 'issue': item.parent_issue,
                 'reason': f'parent issue of {item.parent} is not an issue'}]
    children = set(parent.get('sub_issues') or ())
    return [{'action': 'link', **item.ident, 'issue': n, 'parent': item.parent_issue,
             'sub_issue_id': issues[n].get('id')}
            for n in tracked if n in issues and n != item.parent_issue and n not in children]


def _keyword_warnings(items: Iterable[Desired], by_marker: Mapping[str, list[Issue]],
                     pulls: Mapping[int, Pull]) -> list[Action]:
    """A `warn` for an open pull request that closes an unmet goal criterion's own issue by keyword.

    The criterion's own issue is the one the sync opened for it (it carries the marker).
    GitHub would close it on merge whether or not the criterion holds; the sync closes it
    when the criterion is met. Name it with `Refs #n` instead. Issues a criterion lists in
    `issues:` are work items that their pull requests may close.
    """
    owned = {i['number']: item for item in items if item.confirm_closed and item.state == 'open'
             for i in by_marker.get(item.marker, []) if i.get('state') == 'open'}
    return [{'action': 'warn', **owned[n].ident, 'issue': n, 'pr': p,
             'reason': f'pull request #{p} closes #{n} by keyword; the sync closes it when the '
                       f'criterion is met, so write `Refs #{n}`'}
            for p, pull in sorted(pulls.items()) for n in pull.get('keyword_closes', ()) if n in owned]


def _unexpected_sub_issues(items: Sequence[tuple[Desired, list[int]]], issues: Mapping[int, Issue]) -> list[Action]:
    """Sub-issues on a parent issue that no record puts there: added by hand on GitHub.

    An issue that a record moves to another parent is not unexpected: its `link` replaces the old parent.
    An unexpected sub-issue missing from the snapshot has no id to unlink by, so it only `warn`s.
    """
    expected = {n for item, tracked in items if item.parent_issue for n in tracked}
    found: list[Action] = []
    for parent in sorted({d.parent_issue for d, _ in items if d.parent_issue in issues}):
        for n in issues[parent].get('sub_issues') or ():
            if n in expected:
                continue
            if issues.get(n, {}).get('id') is None:
                found.append({'action': 'warn', 'issue': n, 'parent': parent,
                              'reason': f'sub-issue #{n} of #{parent} is not in the issue snapshot, so it '
                                        'cannot be unlinked; no record puts it there'})
            else:
                found.append({'action': 'unlink', 'issue': n, 'parent': parent,
                              'sub_issue_id': issues[n]['id'],
                              'reason': 'sub-issue is not part_of the parent record'})
    return found


def _bot_comments(issue: Issue, marker: str) -> list[Issue]:
    """Comments by `BOT` that start with `marker`; anyone else's comment is never ours."""
    return [c for c in issue.get('ubiq_comments') or []
            if (c.get('user') or {}).get('login') == BOT and (c.get('body') or '').lstrip().startswith(marker)]


def _same(a: str, b: str) -> bool:
    return a.replace('\r\n', '\n').strip() == b.replace('\r\n', '\n').strip()


def _fact_comment(item: Desired, tracked: Sequence[int], issues: Mapping[int, Issue]) -> list[Action]:
    """Each issue in `listed` holds exactly one bot comment that equals `item.comment`.

    A missing comment is a `decision-comment` action and a changed one a
    `decision-comment-update`. Only
    comments by `BOT` that start with the marker are read or edited; a person's comment,
    even one that quotes the marker, is left alone. An issue whose comments were not read
    (`ubiq_comments` absent) is skipped. A second generated comment is a `warn`.
    """
    if not item.comment:
        return []
    actions: list[Action] = []
    for n in item.listed:
        issue = issues.get(n)
        if issue is None or 'ubiq_comments' not in issue:
            continue
        mine = _bot_comments(issue, item.comment_marker)
        if not mine:
            actions.append({'action': 'decision-comment', **item.ident, 'issue': n, 'body': item.comment})
            continue
        if not _same(mine[0].get('body') or '', item.comment):
            actions.append({'action': 'decision-comment-update', **item.ident, 'issue': n,
                            'comment_id': mine[0]['id'], 'body': item.comment})
        actions += [{'action': 'warn', **item.ident, 'issue': n, 'comment_id': extra['id'],
                     'reason': 'more than one generated comment'} for extra in mine[1:]]
    return actions


# Each mirrored fact: (item, tracked issue numbers, issues by number) -> actions.
FACTS: tuple[Callable[[Desired, Sequence[int], Mapping[int, Issue]], list[Action]], ...] = (
    _fact_exists, _fact_state, _fact_plan_complete, _fact_not_planned, _fact_closed_unproved, _fact_confirm, _fact_priority, _fact_part_of, _fact_requires, _fact_body,
    _fact_comment)


# What a record says about an issue's priority or links. When several records track one issue
# they must agree: the first one acts, and a disagreement is a `warn` that skips the fact.
CLAIMS: dict[Any, tuple[str, Callable[[Desired], Any]]] = {
    _fact_priority: ('priority', lambda item: item.label_prefix + item.priority
                    if _mirrors_priority(item) and item.state == 'open' else None),
    _fact_requires: ('requires', lambda item: tuple(sorted(item.requires))
                    if item.requires is not None and item.state == 'open' else None)}


# The facts a state disagreement skips: the close, and the warning that the close is unproved.
STATE_FACTS = (_fact_state, _fact_closed_unproved)


def _disagreements(items: Sequence[tuple[Desired, Sequence[int]]]) -> tuple[list[Action], dict[Any, set[int]]]:
    """A `warn` for each issue whose records claim different values, and those issues per fact."""
    warns: list[Action] = []
    skip: dict[Any, set[int]] = {fact: set() for fact in (*CLAIMS, *STATE_FACTS)}
    for fact, (name, claim) in CLAIMS.items():
        claimed: dict[int, dict[Any, list[str]]] = {}
        for item, tracked in items:
            if (value := claim(item)) is not None:
                for n in tracked:
                    claimed.setdefault(n, {}).setdefault(value, []).append('/'.join(item.ident.values()))
        for n, values in claimed.items():
            if len(values) > 1:
                skip[fact].add(n)
                said = '; '.join(f"{', '.join(names)} say {value}" for value, names in values.items())
                warns.append({'action': 'warn', 'issue': n, 'reason': f'records disagree on {name}: {said}'})
    # A done record closes an issue that an open record holds open: neither acts until they agree,
    # or the close and the closed-unproved warning would undo each other on every run.
    states: dict[int, dict[str, list[str]]] = {}
    for item, tracked in items:
        for n in tracked:
            state = 'closed' if item.state == 'closed' else 'open' if _holds_open(item, n) else None
            if state:
                states.setdefault(n, {}).setdefault(state, []).append('/'.join(item.ident.values()))
    for n, values in states.items():
        if len(values) > 1:
            for fact in STATE_FACTS:
                skip[fact].add(n)
            said = '; '.join(f"{', '.join(names)} say {value}" for value, names in values.items())
            warns.append({'action': 'warn', 'issue': n, 'reason': f'records disagree on state: {said}'})
    return warns, skip


def _resolve_requires(item: Desired, by_marker: Mapping[str, list[Issue]],
                      coming: Collection[str] = ()) -> tuple[Desired, list[Action]]:
    """Add the issues that carry `requires_markers` to `requires`. A marker no issue carries
    is a `warn`, and that item's links are left alone until it does. When this run creates
    an issue for every missing marker (`coming`), the warn is `pending`: the next run links it."""
    if not item.requires_markers:
        return item, []
    found = {m: _tracking_marked(by_marker.get(m, [])) for m in item.requires_markers}
    missing = [m for m, numbers in found.items() if not numbers]
    if missing:
        reason = f"required step has no issue yet ({', '.join(missing)}); links left alone"
        pending = {'pending': True} if set(missing) <= set(coming) else {}
        return replace(item, requires=None), [{'action': 'warn', **item.ident, 'reason': reason, **pending}]
    numbers = [n for ns in found.values() for n in ns]
    return replace(item, requires=tuple(dict.fromkeys([*(item.requires or ()), *numbers]))), []


def _orphan_hint(marker: str, number: int, items: Sequence[tuple[Desired, list[int]]]) -> dict[str, str]:
    """Return the orphan's `reason`, with the step to fix when the marker is a moved step's.

    A plan step that lists the issue without `moved_from` naming the marker leaves it an orphan;
    the reason names that step and the `moved_from` that would adopt the issue.
    """
    reason = 'marker has no current record'
    kind, _, rest = marker.partition(': ')
    old = rest.split(' ')
    if kind != 'ubiq-plan' or len(old) != 2:
        return {'reason': reason}
    for item, _ in items:
        if item.kind == 'plan-step' and number in item.listed:
            step = f"{item.ident['plan']}/{item.ident['step']}"
            return {**item.ident, 'reason': f"{reason}; step {step} lists this issue, so if it moved "
                                            f"from {old[0]}/{old[1]}, add moved_from to it"}
    return {'reason': reason}


def plan(desired: Iterable[Desired], snapshot: Sequence[Issue],
         pulls: Sequence[Pull] = (), stacks: Iterable[Stack] = (),
         records: Iterable[Tracked] = (), backed: Iterable[int] | None = None,
         branches: Iterable[str] = (), known_markers: Iterable[str] = (), *,
         merged_pulls: Mapping[int, str] | None = None, unbacked_drift: bool = False,
         unbacked_ignore_labels: Iterable[str] = (), stale_after_days: int | None = None,
         now: datetime | None = None, closed_pulls: Sequence[Pull] = ()) -> list[Action]:
    """Return actions for desired items and orphaned trusted markers.

    With `backed` (the numbers that records name, `backed_issue_numbers`), each open issue
    that no record tracks, lists, or marks is an `unbacked` action: information, not drift
    unless `unbacked_drift`. An issue with one of `unbacked_ignore_labels` is exempt.
    With `stale_after_days`, a tracked open issue with no open pull request or branch and no
    update for that long is a `stale` action: a list for the scheduled job, never drift.

    `known_markers` includes current records omitted from desired state; a trusted marker
    absent from both is an `orphan` finding for each open issue carrying it.

    `snapshot` holds dicts with `number`, `state`, `body`, and `user.login`. `pulls`
    holds the open pull requests (`number`, `head`, `base`, `closes`, optional
    `closing_intent` for stacked pull requests). `stacks` are further records whose
    pull requests are checked. `records` supplies explicit issue/PR pairings. `branches`
    are the repository's branch names: an open issue is in progress while a plan step's
    `branch`, or a branch named `issue-<n>`, is among them.
    `merged_pulls` maps merged pull request numbers to their base branch. `closed_pulls` are the
    closed pull requests (`_landing_findings`); with a plan step's `branch` they give `step-pr`,
    except for pull requests created after the step landed (`_step_landed_at`).
    Markers count only in issues opened by `BOT`. Issues that are neither listed
    by a record nor marked by `BOT` only receive derived status updates. A listed number that is not an
    existing issue (a pull request, a typo) gets a `warn`. Applying the result
    and planning again returns only `noop` actions.
    """
    by_number = {i['number']: i for i in snapshot}
    by_marker = _marked(snapshot)
    open_pulls = {p['number']: p for p in pulls}
    in_review = {n for pull in open_pulls.values()
                 for source in ('closes', 'closing_intent', 'refs') for n in pull.get(source, ())}
    in_review.update(record.issue for record in records
                     if record.issue is not None and any(pr in open_pulls for pr in record.prs))
    branches = set(branches)
    started = {n for b in branches for n in branch_numbers(b)}
    items: list[tuple[Desired, list[int]]] = []
    unresolved: list[Action] = []
    tracked_by = [(item, list(dict.fromkeys([*item.listed, *_tracking_marked(by_marker.get(item.marker, []))])))
                  for item in desired]
    coming = {item.marker for item, tracked in tracked_by if _fact_exists(item, tracked, by_number)}
    for item, tracked in tracked_by:
        item, warns = _resolve_requires(item, by_marker, coming)
        unresolved += warns
        items.append((item, tracked))
        if any(pr in open_pulls for pr in item.prs):
            in_review.update(tracked)
        if item.branch in branches:
            started.update(tracked)
    actions, skip = _disagreements(items)
    actions += unresolved
    tracked_issues: set[int] = set()
    tracker: dict[int, Mapping[str, str]] = {}
    for item, tracked in items:
        for n in tracked:
            tracker.setdefault(n, item.ident)
        labeled = tracked_issues.copy()  # an issue several records track gets one status label action
        tracked_issues.update(tracked)
        actions += [{'action': 'warn', **item.ident, 'issue': n, 'reason': 'listed number is not an issue'}
                    for n in item.listed if n not in by_number]
        found = [a for fact in FACTS
                 for a in fact(item, [n for n in tracked if n not in skip[fact]] if fact in skip else tracked, by_number)]
        open_marked = [i['number'] for i in by_marker.get(item.marker, []) if i.get('state') == 'open'] if item.marker else []
        if len(open_marked) > 1:
            found.append({'action': 'warn', **item.ident, 'issues': open_marked,
                          'reason': f"open issues {', '.join(f'#{n}' for n in open_marked)} all carry the marker "
                                    f"{item.marker}; the record tracks all of them, so close the duplicates"})
        for fact, (_, claim) in CLAIMS.items():
            if claim(item) is not None:
                skip[fact].update(tracked)  # the first record's say is the only one acted on
        found += _fact_status(item.ident, [n for n in tracked if n not in labeled], by_number, in_review, started)
        found += [a for pr_fact in PR_FACTS for a in pr_fact(item, tracked, by_number, open_pulls)]
        if item.trunk and item.state == 'open' and merged_pulls:
            found += [{'action': 'step-landed', **item.ident, 'pr': n,
                       'reason': 'pull request merged into the plan trunk without step proof'}
                      for n in item.prs if merged_pulls.get(n) == item.trunk]
        if item.kind == 'plan-step' and not item.marker:
            # A step tracked by its pull request alone never closes the issue that carries its marker.
            found += [{'action': 'warn', **item.ident, 'issue': i['number'],
                       'reason': f"the step names a pr and no issue, so open issue #{i['number']} that carries its "
                                 f"marker would never close; add issue: {i['number']} to the step"}
                      for i in by_marker.get(_record_marker('plan', item.ident['plan'], item.ident['step']), [])
                      if i.get('state') == 'open']
        if item.kind == 'plan-step' and item.branch:
            landed_at = _step_landed_at(item, closed_pulls)
            found += [{'action': 'step-pr', **item.ident, 'pr': n, 'branch': item.branch,
                       'reason': 'pull request from the step branch is not listed in its pr'}
                      for n in sorted({p['number'] for p in (*open_pulls.values(), *closed_pulls)
                                       if p['head'] == item.branch
                                       and not (landed_at and p.get('created_at', '') > landed_at)} - set(item.prs))]
        actions += found
        if not found and (item.marker or item.kind != 'plan-step'):
            reason = ('deferred' if item.deferred else 'met') + '; no open issue' if item.state == 'closed' else 'tracked'
            actions.append({'action': 'noop', **item.ident, 'reason': reason, 'issues': tracked})
    actions += _landing_findings(closed_pulls, open_pulls, by_number, tracker)
    actions += _keyword_warnings((item for item, _ in items), by_marker, open_pulls)
    actions += _contested_steps(items, open_pulls)
    actions += _restarted_steps(items, open_pulls, closed_pulls, by_number)
    current_markers = set(known_markers) | {item.marker for item, _ in items if item.marker}
    # A step tracked by its pull request alone still owns its marker; its warn above names the issue.
    current_markers |= {_record_marker('plan', item.ident['plan'], item.ident['step'])
                        for item, _ in items if item.kind == 'plan-step' and not item.marker}
    adopted = {(item.adopts, n) for item, _ in items if item.adopts for n in item.listed}
    orphans = [{'action': 'orphan', 'issue': issue['number'], 'marker': marker,
                **_orphan_hint(marker, issue['number'], items)}
               for marker, issues in by_marker.items() if marker not in current_markers
               for issue in issues if issue.get('state') == 'open' and (marker, issue['number']) not in adopted]
    actions += orphans
    orphan_numbers = {a['issue'] for a in orphans}
    orphan_only = orphan_numbers - tracked_issues
    actions += [a for a in _unexpected_sub_issues(items, by_number) if a['issue'] not in orphan_only]
    untracked = [n for n in by_number if n not in tracked_issues and n not in orphan_numbers]
    if untracked:
        actions += _fact_status({}, untracked, by_number, in_review, started, keep_manual=True)
    for stack in stacks:
        actions += _stack_findings(stack, open_pulls)
    if backed is not None:
        marked_issues = {issue['number'] for issues in by_marker.values() for issue in issues}
        known = tracked_issues | marked_issues | set(backed) | {r.issue for r in records if r.issue is not None}
        exempt = {x.casefold() for x in unbacked_ignore_labels}
        actions += [{'action': 'unbacked', 'issue': n, 'title': issue.get('title', ''), 'drift': unbacked_drift,
                     'reason': 'open issue that no record names' + (
                         '; track it as a feature, plan step, criterion, or decision, or close it' if unbacked_drift else '')}
                    for n, issue in by_number.items() if issue.get('state') == 'open' and n not in known
                    and not exempt.intersection(x.casefold() for x in _label_names(issue))]
    if stale_after_days:
        actions += _stale(by_number, tracked_issues - in_review - started, stale_after_days,
                              now or datetime.now(timezone.utc))
    return actions


def _stale(issues: Mapping[int, Issue], numbers: Iterable[int], days: int, now: datetime) -> list[Action]:
    """A tracked open issue idle for `days`. Its last update stands in for the last branch, pull request,
    or record change: an upgrade path is to read those from git, at the cost of a clone per run."""
    found: list[Action] = []
    for n in sorted(numbers):
        issue = issues.get(n, {})
        try:
            idle = (now - datetime.fromisoformat(issue['updated_at'].replace('Z', '+00:00'))).days
        except (KeyError, TypeError, ValueError):
            continue
        if issue.get('state') == 'open' and idle >= days:
            found.append({'action': 'stale', 'issue': n, 'idle_days': idle,
                          'reason': f'tracked issue has no branch, pull request, or update for {idle} days'})
    return found


def _derived_status(action: Action) -> bool:
    """A `label` action that only adds or removes the derived `status: in review`/`in progress`.

    Those labels follow the open pull requests, not the records, so they can lag a pull
    request that has just opened or closed until the sync applies.
    """
    changed = [x.casefold() for x in (*action.get('add', ()), *action.get('remove', ()))]
    return action['action'] == 'label' and bool(changed) and all(x in (IN_REVIEW, IN_PROGRESS) for x in changed)


# Notes ask a person for a judgment that no record states yet. They are printed, never drift,
# and never fail a run.
NOTES = ('needs-attention', 'plan-complete', 'contested-step', 'proposed-plan-proved')


def drift(actions: Iterable[Action], ignore_derived: bool = False) -> list[Action]:
    """The actions that differ from GitHub: everything but `noop`, `stale`, the notes (`NOTES`), and an `unbacked` issue the
    settings do not make drift. With `ignore_derived`,
    also not the derived status labels (`_derived_status`) nor a "met at" comment owed to an
    issue that GitHub closed by keyword: both wait only for the next sync of `main`."""
    return [a for a in actions if a['action'] not in ('noop', 'stale', *NOTES) and not (a['action'] == 'unbacked' and not a.get('drift'))
            and not (ignore_derived and (_derived_status(a) or a['action'] == 'comment'))]


# What `--apply` cannot fix: a person has to change a record or a pull request. An
# `unbacked` action is also one when the settings make it drift. A `pending` warn is
# not: it waits on an issue that the same run creates.
REPORT_ONLY = ('warn', 'stack', 'orphan', 'step-landed', 'closed-unproved', 'pr-landed',
               'stranded', 'base-landed', 'step-pr', 'restarted-step')


def _report_only(action: Action) -> bool:
    return ((action['action'] in REPORT_ONLY and not action.get('pending'))
            or bool(action['action'] == 'unbacked' and action.get('drift')))


def _compare_drift(base: Sequence[Action], head: Sequence[Action]) -> list[Action]:
    """The drift a pull request has to fix: what only its head has and `--apply` cannot fix.
    The rest of the head's own drift is pending on merge."""
    def identity(action: Action) -> Action:
        # Adding the record that `pr-landed` asks for names it; the finding is the same.
        return {k: v for k, v in action.items() if k != 'record' or action['action'] != 'pr-landed'}

    known = [identity(a) for a in base]
    return [a for a in head if _report_only(a) and identity(a) not in known]


# -- GitHub REST adapter -----------------------------------------------------------

Transport = Callable[[str, str, str, 'dict | None'], Any]


def _urllib_transport(method: str, url: str, token: str, payload: dict | None = None) -> Any:
    headers = {'Accept': 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28'}
    if token:
        headers['Authorization'] = f'Bearer {token}'
    data = None if payload is None else json.dumps(payload).encode()
    request = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.loads(response.read() or b'null')
    except urllib.error.HTTPError as exc:
        reason = _rate_limit_reason(exc)
        if reason is None:
            raise
        raise urllib.error.HTTPError(exc.url, exc.code, reason, exc.headers, None) from exc


def _rate_limit_reason(exc: urllib.error.HTTPError) -> str | None:
    """For a rate-limit refusal, a reason that names the quota left and when it resets; else None.

    GitHub answers an exhausted quota with 403 or 429 and says so only in its headers, so the
    bare error reads "Forbidden" (the GITHUB_TOKEN of a workflow shares one hourly quota per repository).
    """
    headers = exc.headers
    if exc.code not in (403, 429) or headers is None:
        return None
    if headers.get('x-ratelimit-remaining') == '0':
        try:
            when = datetime.fromtimestamp(int(headers.get('x-ratelimit-reset', '')),
                                          timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
        except (ValueError, OverflowError, OSError):
            # Missing, unreadable, or past the range the platform's clock can represent.
            when = 'an unknown time'
        return (f"GitHub API rate limit: 0 of {headers.get('x-ratelimit-limit', '?')} requests left "
                f"({headers.get('x-ratelimit-resource', 'core')}); the quota resets at {when}")
    if headers.get('retry-after'):
        return f"GitHub API secondary rate limit; retry after {headers['retry-after']} s"
    return None


class GitHub:
    """Read the issue snapshot and perform actions on one repository."""

    def __init__(self, repo: str, token: str = '', transport: Transport = _urllib_transport,
                 pause: float = 1.0) -> None:
        self.repo, self.token, self.transport, self.pause = repo, token, transport, pause
        self.base = f'https://api.github.com/repos/{repo}/issues'
        self.handlers: dict[str, Callable[[Action], None]] = {
            'create': self._create, 'close': self._close, 'label': self._label,
            'link': self._link, 'unlink': self._unlink, 'body': self._body, 'comment': self._comment,
            'decision-comment': self._decision_comment,
            'decision-comment-update': self._decision_comment_update}

    def _call(self, method: str, url: str, payload: dict | None = None) -> Any:
        return self.transport(method, url, self.token, payload)

    def snapshot(self, parents: Iterable[int] = ()) -> list[Issue]:
        """Every issue (not pull request) in the repository, open or closed."""
        issues: list[Issue] = []
        page = 1
        while True:
            batch = self._call('GET', f'{self.base}?state=all&per_page=100&page={page}')
            issues += [self._with_links(i) for i in batch if 'pull_request' not in i]
            if len(batch) < 100:
                break
            page += 1
        by_number: dict[int, Any] = {i['number']: i for i in issues}
        for parent in dict.fromkeys(parents):
            if parent in by_number:
                by_number[parent]['sub_issues'] = self._sub_issues(parent)
        # The list lags behind issues created minutes ago. Read each sub-issue it omits directly,
        # so that its body (markers) and id are known.
        for n in dict.fromkeys(n for i in list(by_number.values()) for n in i.get('sub_issues', ())):
            if n not in by_number and (fetched := self._issue(n)) is not None:
                by_number[n] = fetched
                issues.append(fetched)
        return issues

    def _issue(self, number: int) -> dict | None:
        """One issue, or None when it is not in this repository (a sub-issue may live elsewhere)."""
        try:
            issue = self._call('GET', f'{self.base}/{number}')
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            raise
        return self._with_links(issue)

    def _sub_issues(self, parent: int) -> list[int]:
        found: list[int] = []
        page = 1
        while True:
            batch = self._call('GET', f'{self.base}/{parent}/sub_issues?per_page=100&page={page}')
            found += [i['number'] for i in batch]
            if len(batch) < 100:
                return found
            page += 1

    def _attach(self, parent: int, sub_issue_id: Any) -> None:
        # One parent per issue: replace_parent moves an issue that has another parent.
        self._call('POST', f'{self.base}/{parent}/sub_issues',
                   {'sub_issue_id': sub_issue_id, 'replace_parent': True})

    def branches(self) -> list[str]:
        """The names of every branch in the repository."""
        found: list[str] = []
        page = 1
        while True:
            batch = self._call('GET', f'https://api.github.com/repos/{self.repo}/branches?per_page=100&page={page}')
            found += [b['name'] for b in batch]
            if len(batch) < 100:
                return found
            page += 1

    def pulls(self, plan_paths: Mapping[str, str] | None = None) -> list[Pull]:
        """Every open pull request, with separate closing and stacked-review references.

        With `plan_paths` (plan file path -> plan name), `steps` lists the `(plan, step)` pairs whose
        frontmatter each pull request edits (`_edited_plan_steps`); without it, `steps` is empty.
        """
        found: list[Pull] = []
        same_repo_heads: set[str] = set()
        pending_intent: list[tuple[dict[str, Any], tuple[int, ...]]] = []
        page = 1
        while True:
            batch = self._call('GET', f'https://api.github.com/repos/{self.repo}/pulls'
                                      f'?state=open&per_page=100&page={page}')
            for pull in batch:
                head = pull['head']['ref']
                base = pull['base']['ref']
                head_repo = (pull['head'].get('repo') or {}).get('full_name', '')
                if head_repo.casefold() == self.repo.casefold():
                    same_repo_heads.add(head)
                default = (pull['base'].get('repo') or {}).get('default_branch', base)
                references = closing_numbers(pull.get('body'), self.repo)
                messages = [((c.get('commit') or {}).get('message') or '') for c in self._commits(pull['number'])]
                entry: dict[str, Any] = {
                    'number': pull['number'], 'head': head, 'base': base, 'created_at': pull.get('created_at', ''),
                    'closes': references if base == default else (),
                    # Issues that GitHub closes by keyword when this merges (body, or commits
                    # that reach the default branch), for the keyword warning.
                    'keyword_closes': tuple(dict.fromkeys([*references, *(
                        n for m in messages for n in closing_numbers(m, self.repo))])),
                    # Issues it implements without closing them: `Refs #n` in a commit message,
                    # or `issue-<n>` in the branch name.
                    'refs': tuple(dict.fromkeys([
                        *(branch_numbers(head) if head_repo.casefold() == self.repo.casefold() else ()),
                        *(n for m in messages for n in referenced_numbers(m, self.repo))])),
                    # What the body says it works on, for `_contested_steps`: `Refs #n`, and record markers.
                    'mentions': _body_numbers(REFS_RE, pull.get('body'), self.repo),
                    'markers': tuple(MARKER_RE.findall(pull.get('body') or '')),
                    'steps': self._edited_plan_steps(pull, plan_paths) if plan_paths else ()}
                found.append(entry)
                if base != default and references:
                    pending_intent.append((entry, references))
            if len(batch) < 100:
                break
            page += 1
        for entry, references in pending_intent:
            if entry['base'] in same_repo_heads:
                entry['closing_intent'] = references
        return found

    def _edited_plan_steps(self, pull: Mapping[str, Any], plan_paths: Mapping[str, str]) -> tuple[tuple[str, str], ...]:
        """The `(plan, step)` pairs whose frontmatter the pull request's diff changes."""
        found: list[tuple[str, str]] = []
        page = 1
        while True:
            batch = self._call('GET', f"https://api.github.com/repos/{self.repo}/pulls/{pull['number']}"
                                      f"/files?per_page=100&page={page}")
            batch = batch if isinstance(batch, list) else []
            for changed in batch:
                name = plan_paths.get(changed.get('filename', ''))
                if name is None or not changed.get('patch') or changed.get('status') == 'removed':
                    continue
                head = self._call('GET', f"https://api.github.com/repos/{self.repo}/contents/"
                                         f"{urllib.parse.quote(changed['filename'])}?ref={pull['head'].get('sha', '')}")
                text = base64.b64decode(head.get('content', '')).decode('utf-8', 'replace')
                found += [(name, step) for step in sorted(edited_steps(text, changed['patch']))]
            if len(batch) < 100:
                return tuple(found)
            page += 1

    def closed_pulls(self, pages: int = CLOSED_PULL_PAGES) -> list[Pull]:
        """The most recently updated closed pull requests (`pages` of 100), for the landing checks.

        Each has `head`, `sha`, `base`, `merged`, `merged_at`, `created_at`, `trunk` (based on the
        default branch), its closing references, and what it says it works on (`refs`, `mentions`, `markers`). A merged stacked one also has `reachable`:
        whether its head is on the trunk, read only when it names issues or its base landed, to
        keep the compare calls few.
        """
        found: list[Pull] = []
        for page in range(1, pages + 1):
            batch = self._call('GET', f'https://api.github.com/repos/{self.repo}/pulls'
                                      f'?state=closed&sort=updated&direction=desc&per_page=100&page={page}')
            for pull in batch:
                base = pull['base']['ref']
                default = (pull['base'].get('repo') or {}).get('default_branch', base)
                found.append({'number': pull['number'], 'head': pull['head']['ref'], 'sha': pull['head'].get('sha', ''),
                              'base': base, 'default': default, 'trunk': base == default,
                              'merged': bool(pull.get('merged_at')), 'merged_at': pull.get('merged_at') or '',
                              'created_at': pull.get('created_at', ''),
                              'closes': closing_numbers(pull.get('body'), self.repo),
                              'relands': relanded_numbers(pull.get('body'), self.repo),
                              # What it worked on, for `landed.covers`: an `issue-<n>` head, `Refs #n`
                              # in the body, and record markers.
                              'refs': branch_numbers(pull['head']['ref']),
                              'mentions': _body_numbers(REFS_RE, pull.get('body'), self.repo),
                              'markers': tuple(MARKER_RE.findall(pull.get('body') or ''))})
            if len(batch) < 100:
                break
        landed = {p['head'] for p in found if p['merged'] and p['trunk']}
        for index, pull in enumerate(found):
            if pull['merged'] and not pull['trunk'] and (pull['closes'] or pull['base'] in landed):
                try:
                    status = self._call('GET', f"https://api.github.com/repos/{self.repo}/compare/"
                                               f"{pull['default']}...{pull['sha']}").get('status')
                except urllib.error.HTTPError as exc:
                    if exc.code != 404:
                        raise
                    status = None  # the commit is gone: not reachable
                found[index] = {**pull, 'reachable': status in ('identical', 'behind')}
        return found

    def merged_pulls(self, numbers: Iterable[int]) -> dict[int, str]:
        """Return the base branch of each listed pull request that actually merged."""
        found = {}
        for number in dict.fromkeys(numbers):
            try:
                pull = self._call('GET', f'https://api.github.com/repos/{self.repo}/pulls/{number}')
            except urllib.error.HTTPError as exc:
                if exc.code == 404:  # A listed number may be missing or name an issue.
                    continue
                raise
            if pull.get('merged') is True:
                found[number] = pull['base']['ref']
        return found

    def _commits(self, number: int) -> list[dict[str, Any]]:
        batch = self._call('GET', f'https://api.github.com/repos/{self.repo}/pulls/{number}/commits?per_page=100')
        return [c for c in batch if isinstance(c, dict)] if isinstance(batch, list) else []

    def _comment(self, action: Action) -> None:
        number = action['issue']
        comment = action['comment']
        if not _has_proof_comment(comment, self.comments(number)):
            self._call('POST', f'{self.base}/{number}/comments', {'body': comment})

    def _with_links(self, issue: dict) -> dict:
        """`issue` plus `blocked_by`: the issues that block it, read only when it has any.

        The summary's `blocked_by` counts open blockers only; `total_blocked_by` includes closed ones.
        """
        summary = issue.get('issue_dependencies_summary') or {}
        if not (summary.get('total_blocked_by') or summary.get('blocked_by')):
            return issue
        links: list[Issue] = []
        page = 1
        while True:
            batch = self._call('GET', f"{self.base}/{issue['number']}/dependencies/blocked_by"
                                      f'?per_page=100&page={page}')
            links += batch
            if len(batch) < 100:
                return {**issue, 'blocked_by': [{'number': b['number'], 'id': b.get('id')} for b in links]}
            page += 1

    def _link(self, action: Action) -> None:
        if 'parent' in action:
            self._attach(action['parent'], action['sub_issue_id'])
            return
        self._call('POST', f"{self.base}/{action['issue']}/dependencies/blocked_by",
                   {'issue_id': action['issue_id']})

    def _unlink(self, action: Action) -> None:
        try:
            if 'parent' in action:
                self._call('DELETE', f"{self.base}/{action['parent']}/sub_issue",
                           {'sub_issue_id': action['sub_issue_id']})
                return
            self._call('DELETE', f"{self.base}/{action['issue']}/dependencies/blocked_by/{action['issue_id']}")
        except urllib.error.HTTPError as exc:
            if exc.code != 404:  # already gone is the state we want
                raise

    def _body(self, action: Action) -> None:
        self._call('PATCH', f"{self.base}/{action['issue']}", {'body': action['body']})

    def comments(self, number: int) -> list[Issue]:
        """Every comment on one issue."""
        found: list[Issue] = []
        page = 1
        while True:
            batch = self._call('GET', f'{self.base}/{number}/comments?per_page=100&page={page}')
            found += batch
            if len(batch) < 100:
                return found
            page += 1

    def with_comments(self, snapshot: Sequence[Issue], numbers: Iterable[int]) -> list[Issue]:
        """`snapshot` with `ubiq_comments` added to the issues in `numbers`, for `_fact_comment`."""
        wanted = set(numbers)
        return [{**i, 'ubiq_comments': self.comments(i['number'])} if i['number'] in wanted else i
                for i in snapshot]

    def _decision_comment(self, action: Action) -> None:
        created = self._call('POST', f"{self.base}/{action['issue']}/comments", {'body': action['body']})
        action['comment_id'] = (created or {}).get('id')

    def _decision_comment_update(self, action: Action) -> None:
        self._call('PATCH', f"{self.base}/comments/{action['comment_id']}", {'body': action['body']})

    def _create(self, action: Action) -> None:
        payload = {'title': action['title'], 'body': action['body']}
        if action.get('labels'):
            payload['labels'] = action['labels']
        issue = self._call('POST', self.base, payload)
        action['issue'] = issue['number']
        if action.get('parent_issue'):
            self._attach(action['parent_issue'], issue['id'])

    def _label(self, action: Action) -> None:
        url = f"{self.base}/{action['issue']}/labels"
        for name in action['remove']:
            try:
                self._call('DELETE', f"{url}/{urllib.parse.quote(name, safe='')}")
            except urllib.error.HTTPError as exc:
                if exc.code != 404:  # already gone is the state we want
                    raise
        if action['add']:
            self._call('POST', url, {'labels': action['add']})

    def _close(self, action: Action) -> None:
        url = f"{self.base}/{action['issue']}"
        self._call('PATCH', url, {'state': 'closed', 'state_reason': action.get('reason', 'completed')})
        if not action['comment']:  # a decision's own comment says why; nothing more to post
            return
        time.sleep(self.pause)
        self._comment(action)

    def apply(self, actions: Iterable[Action], done: list[Action]) -> None:
        """Perform each action, appending finished ones to `done`. `noop` and `warn` do nothing."""
        for action in actions:
            handler = self.handlers.get(action['action'])
            if handler is None:
                continue
            handler(action)
            done.append(action)
            time.sleep(self.pause)  # Space out writes for GitHub's secondary rate limit.


# -- command -----------------------------------------------------------------------

GUIDANCE = ("sync is not configured. Add a `sync:` section to ubiq.yaml, for example:\n"
            "  sync:\n    repo: owner/name\n    records:\n"
            "      - {glob: \"docs/goals/*-goal.md\", kind: goal}")


def _dump(value: Any) -> None:
    print(json.dumps(value, indent=2))


def _head(root: Path, rev: str | None = None) -> str:
    sha = None if rev else os.environ.get('GITHUB_SHA')
    if sha:
        return sha
    done = subprocess.run(['git', 'rev-parse', rev or 'HEAD'], cwd=root, capture_output=True,
                          text=True, check=False)
    return done.stdout.strip()


@contextlib.contextmanager
def revision_root(root: Path, rev: str) -> Iterator[Path]:
    """A temporary directory holding `ubiq.yaml` and the records used by sync as they are at `rev`.

    Only those files are read, with `git show`, and only regular files are written
    (symlinks are skipped), so nothing in the revision can point outside the
    directory. The repository itself is not touched.
    """
    with contextlib.ExitStack() as stack:
        try:
            snapshot = stack.enter_context(revision.files(root, rev))
            if snapshot.has('ubiq.yaml'):
                snapshot.fetch('ubiq.yaml')
            cfg = load_config(snapshot.root)
            if cfg.sync is not None:
                patterns = [record.glob for record in cfg.sync.records]
                patterns.extend(pattern for spec in cfg.schemas if spec.format == 'frontmatter'
                                for pattern in spec.files)
                schemas = {spec.schema.partition('#')[0] for spec in cfg.schemas}
                regular = snapshot.regular()
                matched = {path for path in regular
                           if any(pattern.matches(snapshot.root / path) for pattern in patterns)}
                from .scenarios import feature_of
                features = {feature_of(Path(path)).as_posix() for path in matched}
                for path in regular & (schemas | matched | features):
                    snapshot.fetch(path)
        except revision.RevisionError as exc:
            raise SyncError(str(exc)) from exc
        yield snapshot.root


def cmd_sync(args, transport: Transport = _urllib_transport, pause: float = 1.0) -> int:
    """`ubiq sync github`: print the plan (default), `--apply` it, or `--check` for drift.

    `--ref REV` reads the records and `ubiq.yaml` at REV using the running
    version of ubiq. Pull request CI runs the base revision's version of ubiq
    from a worktree at that revision.
    """
    root = Path(args.root).resolve()
    ref = getattr(args, 'ref', None)
    try:
        if not ref:
            return _sync(args, root, root, transport, pause)
        with revision_root(root, ref) as snapshot:
            return _sync(args, root, snapshot, transport, pause)
    except (SyncError, InvalidConfig, ConflictingGlossary, GlobError) as exc:
        return fail(str(exc), code=2)


def _report_unbacked(actions: Sequence[Action]) -> None:
    unbacked = [a['issue'] for a in actions if a['action'] == 'unbacked']
    if unbacked:
        print(f"unbacked: no record names open issue(s) {', '.join(f'#{n}' for n in unbacked)}", file=sys.stderr)


def _attention(plans: Sequence[Mapping[str, Any]], goals: Sequence[Mapping[str, Any]], sha: str,
               results: Mapping[tuple[str, str], str] | None) -> list[Action]:
    """`needs-attention` for each proved step whose advanced criterion is neither met nor deferred.

    A criterion that nothing can decide yet (`_criterion_met` is None: its tests or scenarios
    have no results) is not reported, since it may be met."""
    from .advances import needs_attention
    return needs_attention(plans, goals, lambda p, step: _step_proof(p, step, sha, results),
                           lambda g, ac: (_criterion_met(g, ac, results) is not False
                                          or g['criteria'][ac].get('assessment') == 'deferred'))


def _proposed_plans_proved(plans: Sequence[Mapping[str, Any]], sha: str,
                          results: Mapping[tuple[str, str], str] | None) -> list[Action]:
    """A `proposed-plan-proved` note for each `proposed` plan with more than half of its steps proved.

    A proposed plan mirrors nothing, so work that is mostly proved contradicts the status: set the
    plan to `active`. It needs the proof results, so `ubiq check` cannot see it. Like the other notes,
    it is never drift and never fails a run."""
    found: list[Action] = []
    for p in plans:
        steps = p['steps']
        done = sum(bool(_step_proof(p, step, sha, results)) for step in steps)
        if p.get('status') == 'proposed' and steps and done * 2 > len(steps):
            found.append({'action': 'proposed-plan-proved', 'plan': p['name'], 'proved': done, 'steps': len(steps),
                          'reason': f'{done} of {len(steps)} steps are proved but the plan is proposed; '
                                    f'set its status to active'})
    return found


def _report_attention(actions: Sequence[Action]) -> None:
    from .advances import describe
    for action in actions:
        if action['action'] == 'needs-attention':
            print(describe(action), file=sys.stderr)
        elif action['action'] == 'plan-complete':
            print(f"plan complete: {action['plan']}: {action['reason']}", file=sys.stderr)
        elif action['action'] == 'contested-step':
            print(f"contested step: {action['plan']}/{action['step']}: {action['reason']}", file=sys.stderr)
        elif action['action'] == 'proposed-plan-proved':
            print(f"proposed plan: {action['plan']}: {action['reason']}", file=sys.stderr)


def _report_stale(actions: Sequence[Action]) -> None:
    stale = [a for a in actions if a['action'] == 'stale']
    if stale:
        print('stale: ' + ', '.join(f"#{a['issue']} ({a['idle_days']}d)" for a in stale), file=sys.stderr)


def ready_work(plans: Sequence[Mapping[str, Any]], open_pulls: Sequence[Pull] | None = None,
               results: Mapping[tuple[str, str], str] | None = None,
               closed_pulls: Sequence[Pull] | None = None) -> list[dict[str, Any]]:
    """The work that can start in each `active` or `proposed` plan, for `ubiq next`.

    A step is done when `_step_proof` proves it, as the sync closes its issue. `ready` lists
    the open steps whose `requires` are all done, each with the open pull requests that cover
    it: its `pr`, or one whose head is its `branch`. With `open_pulls` None (GitHub not read),
    every `pr` counts. `undecided` lists the steps that would be ready but declare executable
    proof that no `results` decide. `no_issue` lists a proposed plan's steps without an issue.
    With `closed_pulls`, a step that would be ready but whose work already merged goes in `landed`
    instead, with those pull requests: one it lists in `pr`, or one that `landed.covers` it. A missing
    `pr` is not evidence that a step is free.
    """
    proved = {(p['name'], step): bool(_step_proof(p, step, '', results)) for p in plans for step in p['steps']}
    open_numbers = None if open_pulls is None else {pull['number'] for pull in open_pulls}
    report = []
    for p in plans:
        if p['status'] not in ('active', 'proposed'):
            continue
        ready, undecided, merged = [], [], []
        for step, spec in p['steps'].items():
            needed = [tuple(r.split('/', 1)) if '/' in r else (p['name'], r) for r in spec.get('requires', [])]
            if proved[p['name'], step] or not all(proved.get(key) for key in needed):
                continue
            if results is None and proof.executable(spec):
                undecided.append(step)
                continue
            branch = spec.get('branch')
            listed = xref.pr_numbers(spec.get('pr', []))
            issues = [spec['issue']] if spec.get('issue') else []
            done_by = sorted(pull['number'] for pull in closed_pulls or () if landed.landed(pull) and (
                pull['number'] in listed or landed.covers(pull, p['name'], step, branch or '', issues)))
            if done_by:
                merged.append({'step': step, 'issue': spec.get('issue'), 'merged': done_by})
                continue
            covered = [n for n in xref.pr_numbers(spec.get('pr', [])) if open_numbers is None or n in open_numbers]
            covered += [pull['number'] for pull in open_pulls or () if branch and pull['head'] == branch
                        and pull['number'] not in covered]
            ready.append({'step': step, 'issue': spec.get('issue'), 'priority': resolve_priority(spec, p),
                          'covered_by': covered})
        report.append({'plan': p['name'], 'status': p['status'], 'ready': ready, 'undecided': undecided,
                       'landed': merged,
                       'no_issue': [s for s, spec in p['steps'].items()
                                    if p['status'] == 'proposed' and not spec.get('issue')]})
    return report


def _ready_text(report: Sequence[Mapping[str, Any]]) -> str:
    lines = []
    for p in report:
        lines.append(f"{p['plan']} ({p['status']})")
        for s in p['ready']:
            issue = f" #{s['issue']}" if s['issue'] else ''
            priority = f" [{s['priority']}]" if s['priority'] else ''
            covered = ', '.join(f'#{n}' for n in s['covered_by'])
            lines.append(f"  {s['step']}{issue}{priority}: {f'pr {covered}' if covered else 'ready'}")
        for s in p['landed']:
            issue = f" #{s['issue']}" if s['issue'] else ''
            merged = ', '.join(f'#{n}' for n in s['merged'])
            lines.append(f"  {s['step']}{issue}: landed in {merged} without proof; not free, prove it or record it")
        if p['undecided']:
            lines.append(f"  undecided without --results: {', '.join(p['undecided'])}")
        if p['no_issue']:
            lines.append(f"  no issue: {', '.join(p['no_issue'])}")
    return '\n'.join(lines)


def cmd_next(args, transport: Transport = _urllib_transport) -> int:
    """`ubiq next`: print `ready_work`. A report: it always exits 0 and names what it could not read."""
    root = Path(args.root).resolve()
    try:
        cfg = load_config(root)
        plans = _Plans().load(Index(cfg))
    except (SyncError, InvalidConfig, ConflictingGlossary) as exc:
        print(f'note: cannot read the plans: {exc}', file=sys.stderr)
        return 0
    if not plans:
        print('note: no plan records; add a `kind: plan` entry under sync.records', file=sys.stderr)
        return 0
    results = None
    if args.results:
        from .scenarios import load_results
        try:
            results = load_results(Path(args.results), root, plan_tags=True)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            print(f'note: --results ignored: {exc}', file=sys.stderr)
    repo = args.repo or (cfg.sync.repo if cfg.sync else '') or os.environ.get('GITHUB_REPOSITORY')
    token = os.environ.get('GITHUB_TOKEN', '')
    pulls = closed = None
    if repo and token:
        try:
            github = GitHub(repo, token, transport, 0)
            pulls, closed = github.pulls(), github.closed_pulls()
        except (OSError, SyncError) as exc:
            print(f'note: cannot read the pull requests of {repo}: {exc}', file=sys.stderr)
    if pulls is None:
        print("note: pull requests not read (that needs GITHUB_TOKEN and a repository); a step's `pr` "
              "counts as covering it, open or not, and merged work that no `pr` names is not seen, so "
              "check the merged pull requests before calling a step free", file=sys.stderr)
    try:
        report = ready_work(plans, pulls, results, closed)
    except (KeyError, TypeError, AttributeError) as exc:
        print(f'note: cannot read the plans: a field has the wrong type ({type(exc).__name__}: {exc}); '
              'run ubiq check for the schema error', file=sys.stderr)
        return 0
    print(json.dumps(report, indent=2) if args.json else _ready_text(report))
    if results is not None:
        _report_attention(_proposed_plans_proved(plans, _head(root), results))
    return 0


# A cited test (`tests/x.py::test_y`), `scenario: true`, or `status: done` line in a step: the work that proves it.
PROOF_LINE_RE = re.compile(r'^\s+(?:-\s+\S+::\S+|scenario:\s*true|status:\s*done)\s*(?:#.*)?$')


def _proof_commits(root: Path, path: str, step: str) -> dict[str, set[str]]:
    """The commits that last changed each line of a step that states its proof, from `git blame`,
    each with the lines it wrote there (stripped)."""
    try:
        text = (root / path).read_text(encoding='utf-8')
    except OSError:
        return {}
    span = landed.step_span(text.split('\n'), step)
    if span is None:
        return {}
    done = subprocess.run(['git', 'blame', '--line-porcelain', '-L', f'{span[0] + 1},{span[1]}', '--', path],
                          cwd=root, capture_output=True, text=True, check=False)
    commits: dict[str, set[str]] = {}
    sha = ''
    for row in done.stdout.splitlines():
        if re.match(r'^[0-9a-f]{40} ', row):
            sha = row.split(' ', 1)[0]
        elif row.startswith('\t') and PROOF_LINE_RE.match(row[1:]) and sha.strip('0'):
            commits.setdefault(sha, set()).add(row[1:].strip())
    return commits


def _adds_lines(github: GitHub, number: int, path: str, lines: set[str]) -> bool:
    """Whether a pull request's own diff (against its base) adds one of `lines` to `path`."""
    page = 1
    while True:
        batch = github._call('GET', f'https://api.github.com/repos/{github.repo}/pulls/{number}/files'
                                    f'?per_page=100&page={page}')
        batch = batch if isinstance(batch, list) else []
        for changed in batch:
            if changed.get('filename') == path and any(
                    row.startswith('+') and row[1:].strip() in lines
                    for row in (changed.get('patch') or '').splitlines()):
                return True
        if len(batch) < 100:
            return False
        page += 1


def _commit_pulls(github: GitHub, sha: str, path: str, lines: set[str]) -> list[int]:
    """The merged pull request that brought a commit's `lines` to `path`.

    A squash merge names one pull request. Once a stack merges upward, every layer below the commit's
    own holds it too, so among several only those whose own diff adds the lines count, and of those
    the first to merge.
    """
    try:
        batch = github._call('GET', f'https://api.github.com/repos/{github.repo}/commits/{sha}/pulls')
    except urllib.error.HTTPError as exc:
        if exc.code in (404, 422):
            return []
        raise
    merged = [p for p in batch if isinstance(p, dict) and p.get('merged_at')] if isinstance(batch, list) else []
    if len(merged) > 1:
        merged = [p for p in merged if _adds_lines(github, p['number'], path, lines)]
    return [min(merged, key=lambda p: (p['merged_at'], p['number']))['number']] if merged else []


def _stacked_source(github: GitHub, closed: Sequence[Pull], number: int, path: str, lines: set[str]) -> list[int]:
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


def _record_prs(root: Path, github: GitHub, plans: Sequence[Mapping[str, Any]], sha: str,
                results: Mapping[tuple[str, str], str] | None, snapshot: Sequence[Issue],
                closed_pulls: Sequence[Pull]) -> int:
    """`ubiq sync github --record-prs`: write `pr:` into each step `landed.unrecorded` finds.

    A step's pull requests are the merged ones that reached the trunk and `landed.covers` it, read
    from the recent closed pull requests. When none does, they are the pull requests that brought
    the commits which last changed the step's cited tests, `scenario: true`, or `status: done` line on
    this checkout, or the layer of a stack merged into one of them that wrote those lines.
    A step with neither is printed as unmatched and left alone. A step with no `issue` whose marker an
    issue the sync opened carries also gets that `issue`, since a step with a `pr` and no `issue`
    tracks no issue. Prints what it wrote as JSON.
    """
    proved = {(p['name'], step): bool(_step_proof(p, step, sha, results)) for p in plans for step in p['steps']}
    closed_issues = {i['number'] for i in snapshot if i.get('state') == 'closed'}
    marked = _marked(snapshot)
    recorded, unmatched = [], []
    for plan_record, step, why in landed.unrecorded(plans, proved, closed_issues):
        spec = plan_record['steps'][step]
        # The issue the sync opened for a step with no `issue`: keep tracking it once the step has a pr.
        opened = None if spec.get('issue') else next(
            iter(_tracking_marked(marked.get(_record_marker('plan', plan_record['name'], step), []))), None)
        issues = [spec['issue']] if spec.get('issue') else [opened] if opened else []
        prs = sorted(p['number'] for p in closed_pulls if landed.landed(p)
                     and landed.covers(p, plan_record['name'], step, spec.get('branch', ''), issues))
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
            path.write_text(landed.set_step_pr(path.read_text(encoding='utf-8'), step, prs, opened), encoding='utf-8')
        except (OSError, ValueError) as exc:
            unmatched.append({**entry, 'reason': str(exc)})
            continue
        recorded.append({**entry, 'pr': prs, **({'issue': opened} if opened else {})})
    _dump({'recorded': recorded, 'unmatched': unmatched})
    for entry in unmatched:
        print(f"unmatched: {entry['plan']}/{entry['step']} ({entry['why']}): {entry['reason']}", file=sys.stderr)
    return 0


def unrecorded_pr_diagnostics(root: Path, results_path: str | None, read_github: bool,
                              transport: Transport = _urllib_transport) -> list[Any]:
    """W019 for `ubiq check --results FILE` and `--github`: each step of an active or done plan that
    landed (its proof passed in the results, or its issue is closed on GitHub) and names no `pr`."""
    cfg = load_config(root)
    if cfg.sync is None:
        return []
    records = _Records(cfg)
    plans = records.of(_Plans())
    results = None
    if results_path:
        from .scenarios import load_results
        results = load_results(Path(results_path), root, plan_tags=records.named_tags())
    proved = {(p['name'], step): bool(_step_proof(p, step, '', results)) for p in plans for step in p['steps']}
    closed: set[int] = set()
    if read_github:
        repo = cfg.sync.repo or os.environ.get('GITHUB_REPOSITORY', '')
        if not repo:
            raise SyncError('--github needs sync.repo or GITHUB_REPOSITORY')
        github = GitHub(repo, os.environ.get('GITHUB_TOKEN', ''), transport, 0)
        candidates = {spec['issue'] for p in plans if p['status'] in ('active', 'done')
                      for spec in p['steps'].values()
                      if isinstance(spec, Mapping) and spec.get('issue') and not spec.get('pr')}
        for number in sorted(candidates):
            issue = github._issue(number)
            if issue and issue.get('state') == 'closed':
                closed.add(number)
    return landed.diagnostics(root, landed.unrecorded(plans, proved, closed))


_NAMED = ('goal', 'criterion', 'plan', 'step', 'decision', 'feature', 'record')


def _finding(action: Action) -> str:
    """One finding as its record name and its issue or pull request number, e.g. `plan/step (#458)`."""
    name = '/'.join(action[k] for k in _NAMED if isinstance(action.get(k), str))
    numbers = [action['issue']] if 'issue' in action else action.get('issues') or (
        [action['pr']] if 'pr' in action else [])
    refs = ' '.join(f'#{n}' for n in numbers)
    return f'{name} ({refs})' if name and refs else name or refs or '?'


def _summary(found: Sequence[Action], shown: int = 3) -> str:
    """The findings counted by action, with the first `shown` of each named."""
    groups: dict[str, list[Action]] = {}
    for action in found:
        groups.setdefault(action['action'], []).append(action)
    parts = []
    for name, group in groups.items():
        listed = [_finding(a) for a in group[:shown]]
        if len(group) > shown:
            listed.append(f'+{len(group) - shown} more')
        parts.append(f"{len(group)} {name}: {', '.join(listed)}")
    return '; '.join(parts)


def _sync(args, root: Path, source: Path, transport: Transport, pause: float) -> int:
    cfg = load_config(source)
    if cfg.sync is None and getattr(args, 'ref', None):
        print(f'skipped: {args.ref} has no sync section in ubiq.yaml, so it mirrors nothing', file=sys.stderr)
        return 0
    if cfg.sync is None:
        print(f"error: {GUIDANCE}", file=sys.stderr)
        return 2
    repo = args.repo or cfg.sync.repo or os.environ.get('GITHUB_REPOSITORY')
    if not repo:
        print('error: name the repository in sync.repo, --repo, or GITHUB_REPOSITORY', file=sys.stderr)
        return 2
    token = os.environ.get('GITHUB_TOKEN', '')
    if args.apply and not token:
        print('error: --apply needs GITHUB_TOKEN', file=sys.stderr)
        return 2
    if getattr(args, 'record_prs', False) and getattr(args, 'ref', None):
        print('error: --record-prs edits the plan files in the checkout, so it reads no --ref', file=sys.stderr)
        return 2
    if args.check and not token:
        print(f'skipped: --check needs GITHUB_TOKEN to read {repo}; the mirror was not compared',
              file=sys.stderr)
        return 0
    baseline = None
    if getattr(args, 'baseline', None):
        try:
            text = Path(args.baseline).read_text()
            baseline = json.loads(text) if text.strip() else []  # a skipped base check prints nothing
        except (OSError, ValueError) as exc:
            print(f'error: --baseline: {exc}', file=sys.stderr)
            return 2
    github = GitHub(repo, token, transport, pause)
    try:
        index = Index(cfg)
        tracked = tracked_records(cfg, index=index)
        records = _Records(cfg, index)
        results = None
        if getattr(args, 'results', None):
            from .scenarios import load_results
            try:
                results = load_results(Path(args.results), root, declaration_root=source,
                                       plan_tags=records.named_tags())
            except (OSError, ValueError, KeyError, TypeError) as exc:
                print(f'error: --results: {exc}', file=sys.stderr)
                return 2
        sha = _head(root, getattr(args, 'ref', None))
        desired = records.desired(sha, tracked, results)
        snapshot = github.snapshot(d.parent_issue for d in desired if d.parent_issue)
        comment_issues = [n for d in desired if d.comment for n in d.listed]
        snapshot = github.with_comments(snapshot, [*comment_issues, *confirmable(desired, snapshot)])
        # Reading each pull request's files costs calls per pull request; only the apply run,
        # which posts the contested-step note, needs the frontmatter-edit signal.
        pulls = github.pulls({p['path']: p['name'] for p in records.of(_Plans())} if args.apply else None)
        open_numbers = {pull['number'] for pull in pulls}
        merged = github.merged_pulls(n for item in desired if item.trunk and item.state == 'open'
                                     for n in item.prs if n not in open_numbers)
        closed_pulls = github.closed_pulls()
        if getattr(args, 'record_prs', False):
            return _record_prs(root, github, records.of(_Plans()), sha, results, snapshot, closed_pulls)
        actions = plan(desired, snapshot, pulls, record_stacks(tracked), tracked.values(),
                       backed_issue_numbers(cfg, index=index), github.branches(), records.markers(), merged_pulls=merged,
                       unbacked_drift=cfg.sync.unbacked == 'drift',
                       unbacked_ignore_labels=cfg.sync.unbacked_ignore_labels,
                       stale_after_days=cfg.sync.stale_after_days,
                       closed_pulls=closed_pulls)
        actions += _attention(records.of(_Plans()), records.of(_Goals()), sha, results)
        actions += _proposed_plans_proved(records.of(_Plans()), sha, results)
    except SyncError as exc:
        print(f'error: {exc}', file=sys.stderr)
        return 2
    except OSError as exc:  # URLError and HTTPError are OSErrors.
        print(f'error: cannot read the records or the issues of {repo}: {exc}', file=sys.stderr)
        return 2
    except (KeyError, TypeError, AttributeError) as exc:  # a field of the wrong type that the plan reads
        print(f'error: a record field has the wrong type ({type(exc).__name__}: {exc}); '
              'run ubiq check for the schema error', file=sys.stderr)
        return 2
    if args.check:
        # A pull request's own check fails for its own base only; the scheduled run reports every one.
        mine = os.environ.get('GITHUB_BASE_REF')
        actions = [a for a in actions if not (a['action'] == 'base-landed' and mine and a['base'] != mine)]
        found = drift(actions, getattr(args, 'ignore_derived', False))
        if baseline is not None:
            # What `--apply` fixes is pending: on merge for the head's own differences, and on
            # the apply run that the base waits for (or a later one) for the base's.
            gone = [a for a in baseline if a not in found]
            shared = [a for a in found if a in baseline]
            for label, listed in (('fixed by this change', [a for a in gone if _report_only(a)]),
                                  ('no longer pending', [a for a in gone if not _report_only(a)]),
                                  ('already on the base', [a for a in shared if _report_only(a)]),
                                  ('pending on the base', [a for a in shared if not _report_only(a)]),
                                  ('pending on merge', [a for a in found
                                                        if a not in baseline and not _report_only(a)])):
                if listed:
                    print(f'{label}: {json.dumps(listed)}', file=sys.stderr)
            found = _compare_drift(baseline, found)
        _dump(found)
        if found:
            print(f'drift: {len(found)} difference(s) between the records and {repo}: {_summary(found)}',
                  file=sys.stderr)
        _report_unbacked(actions)
        _report_stale(actions)
        _report_attention(actions)
        return 1 if found else 0
    if not args.apply:
        _dump(actions)
        _report_attention(actions)
        return 0
    _report_unbacked(actions)
    _report_stale(actions)
    _report_attention(actions)
    warnings = [a for a in actions if _report_only(a)]
    done: list[Action] = []
    try:
        github.apply(actions, done)
    except OSError as exc:  # URLError and HTTPError are OSErrors, as for a rate-limit 403.
        print(f'error: apply stopped after {len(done)} action(s): {exc}', file=sys.stderr)
        return 2
    finally:
        _dump({'completed': done, 'warnings': warnings})
    if warnings:
        count = f"{len(warnings)} finding{'s' if len(warnings) > 1 else ''}"
        print(f'apply failed: {count} a sync cannot fix: {_summary(warnings)}', file=sys.stderr)
    return 1 if warnings else 0
