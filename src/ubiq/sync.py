"""Mirror records to GitHub issues (`ubiq sync github`).

The sync is a diff. `desired_from_config` reads the records and returns what
GitHub should hold (`Desired`). `plan` compares that with a `Snapshot` of the
repository's issues and pull requests and returns actions; only `noop` actions
mean the mirror is in sync, and any other action is drift. `plan` is pure.
`GitHub`, in module `github`, is the thin adapter: it reads the snapshot
and performs actions through an injectable transport. `ubiq next` is in
module `ready`.

Each mirrored fact is one function in `FACTS`: given a desired item, the issues
that track it, and the snapshot indexed once (`_View`), return the actions that
make GitHub match. A later fact (blocked-by link, sub-issue) adds one function
there and one handler in `GitHub.handlers`; the matching, drift, and CLI code do
not change. `_fact_priority` is the model: it mirrors `priority` as one
`<sync.label_prefix>Pn` label. `_fact_status` derives the `status: in review`
and `status: in progress` labels from the open pull requests and branches, and
`_fact_stack` reports a pull request whose base is not its required record's
branch (a `stack` action; the sync reports and never retargets).

Current behavior, from the goal-issue script this generalizes: the sync creates
issues and closes issues that a criterion lists in `issues:` or that carry its
marker and were opened by the workflow bot. It never reopens an issue or edits a
title.
"""
from __future__ import annotations

import contextlib
import json
import os
import re
import sys
import textwrap
import urllib.error
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, fields, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import landed, proof, revision, xref
from .advances import describe, needs_attention
from .config import Config, InvalidConfig, load_config
from .decisions import REJECTER_STATUSES, decision_record
from .files import fail
from .github import (
    BOT,
    MARKER_RE,
    Action,
    ETagReads,
    GitHub,
    Issue,
    Pull,
    SharedReads,
    Transport,
    branch_numbers,
    has_proof_comment,
    read_workers,
    urllib_fetch,
    urllib_transport,
)
from .globs import GlobError
from .index import Index
from .markdown import blank_code
from .plan import PlanError, feature_status
from .records import DEFAULT_NS, ConflictingGlossary, normalize
from .schemas import RecordError, RecordFile, record_files, schema_files

# A plan's heading, the first level-one heading after its frontmatter.
HEADING_RE = re.compile(r'^# (.+)$', re.MULTILINE)
# A criterion line and its indented continuation lines.
CRITERION_RE = re.compile(r'^\d+\. (AC\d+): .+(?:\n[ \t]+\S.*)*', re.MULTILINE)
CLOSED_MARKER = '<!-- ubiq-goal-closed: {name} {ac} -->'

DEFAULT_LABEL_PREFIX = 'priority: '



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
    # The marker of the parent's issue, when the parent names no number: the steps of an active
    # plan with no `issue` find the issue the sync opened for it (`_resolve_parent`).
    parent_marker: str = ''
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
    cited = proof.cited(criterion)
    tests = [node for node in cited if proof.is_test(node)]  # pytest cannot run a formal citation
    state = "## Regression\n\nA cited test failed on `main`.\n\n" if failed else ''
    listed = '\n'.join(f"- `{node}`" for node in cited)
    return (f"Criterion from `{goal['path']}`:\n\n"
            f"> {goal['text'].get(ac, ac)}\n\n{state}"
            f"## Acceptance\n\nThese tests accept this criterion:\n\n{listed}\n\n"
            "It is met when all of them pass on `main`; nobody marks it by hand.\n\n"
            "## Verify\n\n```sh\nubiq check\n"
            + (f"python3 -m pytest {' '.join(tests)}\n" if tests else '') + "```\n\n"
            "When the tests pass on `main`, the sync closes this issue.\n\n"
            f"<!-- {marker} -->\n")


def _feature_path(record: Mapping[str, Any]) -> str:
    return proof.feature_file(record['path'])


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
            return proof.criterion_met(other, target['criterion'], results)
        return proof.criterion_met(goal, ac, results)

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
    # the criterion lines follow the frontmatter
    text = {m.group(1): ' '.join(m.group(0).split()) for m in CRITERION_RE.finditer(file.text)}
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
    `<goal>.feature` passed in `results` (`proof.criterion_met`). Without results it stays open.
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
        if not bound and criterion.get('assessment') == 'met' and not isinstance(criterion.get('review'), Mapping):
            raise KeyError('review')  # the schema requires one; _kind_desired names the record
        judgment = proof.judge(criterion, ac, _feature_path(goal), results, sha,
                               claimed=criterion.get('assessment') == 'met')
        met = proof.criterion_met(goal, ac, results) is True
        failed = judgment.outcome == 'failed'
        comment = ''
        deferred = criterion.get('assessment') == 'deferred'
        if deferred:
            comment = (f"Goal `{goal['name']}` {ac} is `deferred` at {sha or 'the merged commit'}: "
                       f"{criterion['gap']}\n\n" + CLOSED_MARKER.format(name=goal['name'], ac=ac))
        elif met:
            comment = (f"Goal `{goal['name']}` {ac} is `met` at {sha or 'the merged commit'}."
                       + (f" {judgment.text}" if judgment.text else '') + "\n\n"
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
    """A plan record's name, repository path, status, issue (0 when it names none), heading, and steps."""
    heading = HEADING_RE.search(file.text.split('\n---\n', 1)[-1])
    return {'name': file.require('name', str), 'path': file.relative, 'status': file.require('status'),
            'issue': file.data.get('issue', 0), 'title': heading.group(1).strip() if heading else '',
            'steps': file.require('steps', dict),
            'trunk': file.data.get('trunk', 'main'), 'priority': file.data.get('priority', '')}


def _step_body(plan_record: Mapping[str, Any], step: str, spec: Mapping[str, Any], marker: str) -> str:
    issue = f" (#{plan_record['issue']})" if plan_record.get('issue') else ''
    rows = [('Plan', f"`{plan_record['path']}`{issue}"),
            ('Requires', ', '.join(f'`{r}`' for r in spec.get('requires', [])) or 'nothing'),
            ('Branch', f"`{spec['branch']}`" if spec.get('branch') else 'not started'),
            ('Base', f"`{spec['base']}`" if spec.get('base') else 'not set')]
    lines = '\n'.join(f'- {k}: {v}' for k, v in rows)
    return (f"Step `{step}` of plan `{plan_record['name']}`.\n\n{lines}\n\n"
            "The plan record is the source for these facts; update it in the pull request "
            f"that changes them.\n\n<!-- {marker} -->\n")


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
        judgment = proof.judge(spec, name, feature, results, sha, claimed=spec.get('status') == 'done')
        comment = judgment.text
        state = 'closed' if comment else 'open'
        failed = judgment.outcome == 'failed'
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
            parent=plan_record['name'], parent_issue=plan_record.get('issue') or 0,
            parent_marker=_plan_marker(plan_record),
            branch=spec.get('branch', ''), prs=prs, trunk=trunk, adopts=_adopted_marker(spec)))
    return items


def _adopted_marker(spec: Mapping[str, Any]) -> str:
    """The marker of the step that `spec` was, from its `moved_from`, when it names its own issue."""
    moved = spec.get('moved_from')
    if not spec.get('issue') or not isinstance(moved, Mapping):
        return ''
    return _record_marker('plan', moved['plan'], moved['step'])


def _plan_marker(plan_record: Mapping[str, Any]) -> str:
    """The marker its steps find their parent issue by: an active plan that names no `issue` gets one."""
    if plan_record['status'] != 'active' or plan_record.get('issue'):
        return ''
    return _record_marker('plan', plan_record['name'])


def _plan_body(plan_record: Mapping[str, Any], marker: str) -> str:
    return (f"Plan `{plan_record['name']}`: `{plan_record['path']}`.\n\n"
            "Each step of the plan is a sub-issue of this issue. The plan record is the source for its "
            "steps, their order, and their proof; update it in a pull request.\n\n"
            f"<!-- {marker} -->\n")


def plan_issue_desired(plan_record: Mapping[str, Any], label_prefix: str = DEFAULT_LABEL_PREFIX,
                       sha: str = '', results: Mapping[tuple[str, str], str] | None = None) -> list[Desired]:
    """The plan's own `issue`: its priority label is mirrored, and a `done` plan closes it.

    The close comment lists each step and its proof. A plan that is not `done` while every
    step is proved gets a `plan-complete` note, never drift, until `--record-prs` writes its `done`. An active plan that names no `issue`
    gets one, with the marker `ubiq-plan: <plan>`; a plan of any other status never does, and a
    plan that names its `issue` keeps it. `ubiq sync github --record-prs` writes the opened
    issue's number into the plan.
    """
    if plan_record['status'] == 'abandoned':
        return []
    name = plan_record['name']
    marker = _record_marker('plan', name)
    proofs = {step: proof.step_proof(plan_record, step, results, sha) for step in plan_record['steps']}
    done = plan_record['status'] == 'done'
    own = plan_record.get('issue')
    lines = '\n'.join(f"- `{step}`: {text or 'no proof'}" for step, text in proofs.items())
    heading = plan_record.get('title')
    return [Desired(kind='plan', ident={'plan': name}, marker=marker,
                    title=textwrap.shorten(f"{name}: {heading}" if heading else name, 200),
                    body=_plan_body(plan_record, marker), state='closed' if done else 'open',
                    listed=(own,) if own else (),
                    close_comment=(f"Plan `{name}` is done. Its steps:\n\n{lines}\n\n"
                                   f"<!-- ubiq-plan-closed: {name} -->") if done else '',
                    label_prefix=label_prefix, priority=plan_record.get('priority', ''),
                    creates=bool(_plan_marker(plan_record)),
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
    judgment = proof.judge(feature, name, where, results, sha, claimed=status_shipped)
    shipped = judgment.proved if bound else status_shipped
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
    comment = (f"Feature `{name}` is `shipped` at {sha or 'the merged commit'}."
               + (f" {judgment.text}" if judgment.text else '') + f"\n\n<!-- ubiq-feature-closed: {name} -->")
    return [Desired(
        kind='feature', ident={'feature': name}, marker=marker,
        title=textwrap.shorten(f"{name}: {feature['summary']}", 200), body=body,
        state='closed' if shipped else 'open',
        listed=(feature['issue'],) if 'issue' in feature else (),
        close_comment=comment if shipped else '', priority=feature.get('priority', ''),
        label_prefix=label_prefix, regression=judgment.outcome == 'failed',
        confirm_closed=bool(judgment.text) and shipped)]


def desired_from_config(cfg: Config, results: Mapping[tuple[str, str], str] | None = None, *,
                        index: Index | None = None) -> list[Desired]:
    """Desired state for every record file that `sync.records` selects, read through `index`
    (a new one when omitted).

    `results` holds scenario outcomes (`scenarios.load_results`); without them, scenario-bound
    criteria and the goals that contain them have no scenario proof.
    """
    index = index or Index(cfg)
    return _Records(cfg, index).desired('', tracked_records(cfg, index=index), results)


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
        return {marker for p in records
                for marker in (_record_marker('plan', p['name']),
                               *(_record_marker('plan', p['name'], step) for step in p['steps']))}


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


def load_plans(index: Index) -> list[dict[str, Any]]:
    """Every plan record that `sync.records` selects, in path order; a plan that cannot be read is a SyncError."""
    return _Plans().load(index)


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

@dataclass(frozen=True)
class Snapshot:
    """What `plan` compares the desired items with: GitHub's state and what the records add.

    `issues` holds dicts with `number`, `state`, `body`, and `user.login`. `pulls` holds
    the open pull requests (`number`, `head`, `base`, `closes`, optional `closing_intent`
    for stacked pull requests), and `closed_pulls` the closed ones (`_landing_findings`).
    `merged_pulls` maps merged pull request numbers to their base branch. `branches` are
    the repository's branch names: an open issue is in progress while a plan step's
    `branch`, or a branch named `issue-<n>`, is among them.

    From the records: `stacks` are further records whose pull requests are checked,
    `records` supplies explicit issue/PR pairings, `backed` the numbers that records name
    (`backed_issue_numbers`, None to skip the `unbacked` check), and `known_markers` the
    markers of current records that are not desired items.
    """
    issues: Sequence[Issue]
    pulls: Sequence[Pull] = ()
    stacks: Iterable[Stack] = ()
    records: Iterable[Tracked] = ()
    backed: Iterable[int] | None = None
    branches: Iterable[str] = ()
    known_markers: Iterable[str] = ()
    merged_pulls: Mapping[int, str] = field(default_factory=dict)
    closed_pulls: Sequence[Pull] = ()


@dataclass(frozen=True)
class PlanOptions:
    """The `sync:` settings `plan` reads: whether an `unbacked` issue is drift, the labels
    that exempt one, and the days after which a tracked open issue is `stale` (`now` is
    the clock that measures them)."""
    unbacked_drift: bool = False
    unbacked_ignore_labels: Iterable[str] = ()
    stale_after_days: int | None = None
    now: datetime | None = None


@dataclass(frozen=True)
class _View:
    """What every fact reads besides its item: the snapshot, indexed once per plan.

    `in_review` and `started` are the issues that get the derived status labels."""
    issues: Mapping[int, Issue]
    by_marker: Mapping[str, list[Issue]]
    pulls: Mapping[int, Pull]
    closed_pulls: Sequence[Pull]
    merged_pulls: Mapping[int, str]
    in_review: set[int]
    started: set[int]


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


def _fact_exists(item: Desired, tracked: Sequence[int], view: _View) -> list[Action]:
    """An open record needs an issue; create one when none tracks it."""
    if item.state != 'open' or not item.creates:
        return []
    if tracked and not (item.regression and all(view.issues.get(n, {}).get('state') == 'closed' for n in tracked)):
        return []
    labels = [item.label_prefix + item.priority] if _mirrors_priority(item) else []
    body = set_blocked_by(item.body, item.requires_prs)
    title = textwrap.shorten(f"Regression: {item.title}", 200) if tracked else item.title
    return [{'action': 'create', **item.ident, 'title': title, 'body': body,
             **({'labels': labels} if labels else {}),
             **({'parent_issue': item.parent_issue} if item.parent_issue else {})}]


def _fact_state(item: Desired, tracked: Sequence[int], view: _View) -> list[Action]:
    """A done record closes its open issues. Never reopen: an open record leaves state alone.

    A deferred criterion closes them with `reason: not_planned`.
    """
    if item.state != 'closed':
        return []
    extra = {} if item.close_reason == 'completed' else {'reason': item.close_reason}
    return [{'action': 'close', **item.ident, 'issue': n, 'comment': item.close_comment, **extra}
            for n in tracked if view.issues.get(n, {}).get('state') == 'open']


def _fact_not_planned(item: Desired, tracked: Sequence[int], view: _View) -> list[Action]:
    """A goal criterion's issue closed as not planned on GitHub while the record is not `deferred` is drift.

    The sync never reopens, so it only warns: defer the criterion in frontmatter, or reopen the issue.
    """
    if item.kind != 'goal' or 'criterion' not in item.ident or item.deferred:
        return []
    return [{'action': 'warn', **item.ident, 'issue': n,
             'reason': 'issue is closed as not planned but the criterion is not deferred; '
                       'set `assessment: deferred` with the reason in `gap`, or reopen the issue'}
            for n in tracked if view.issues.get(n, {}).get('state') == 'closed'
            and view.issues[n].get('state_reason') == 'not_planned']


def _fact_plan_complete(item: Desired, tracked: Sequence[int], view: _View) -> list[Action]:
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
    A decision closes its question or leaves it alone: a `proposed` one mirrors nothing, and `closes: false` keeps its hands off.
    """
    if item.state != 'open' or item.regression or item.kind in ('plan', 'decision'):
        return False
    return not ('criterion' in item.ident and number in item.listed)


def _fact_closed_unproved(item: Desired, tracked: Sequence[int], view: _View) -> list[Action]:
    """A tracked issue closed while its record is not done is drift: prove the record or reopen the issue.

    Work items a criterion lists in `issues:` may close before the criterion is met, so only
    its own issue counts. A failed scenario opens a new issue, and a criterion issue closed as
    not planned has its own `warn` (`_fact_not_planned`).
    """
    return [{'action': 'closed-unproved', **item.ident, 'issue': n,
             'reason': 'issue is closed but the record is not done; prove the record, or reopen the issue'}
            for n in tracked if _holds_open(item, n) and view.issues.get(n, {}).get('state') == 'closed'
            and not (item.kind == 'goal' and 'criterion' in item.ident
                     and view.issues[n].get('state_reason') == 'not_planned')]



def _fact_confirm(item: Desired, tracked: Sequence[int], view: _View) -> list[Action]:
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
            if view.issues.get(n, {}).get('state') == 'closed'
            and 'ubiq_comments' in view.issues[n]
            and not has_proof_comment(item.close_comment, view.issues[n]['ubiq_comments'])]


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


def _fact_priority(item: Desired, tracked: Sequence[int], view: _View) -> list[Action]:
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
        issue = view.issues.get(n)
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


def _fact_requires(item: Desired, tracked: Sequence[int], view: _View) -> list[Action]:
    """An open issue is blocked by exactly the issues its record `requires`.

    Missing links are `link` actions and extra links are `unlink` actions (drift). A
    record that sets no `requires` leaves links alone. A required record whose issue is
    not in the snapshot is a `warn`.
    """
    if item.requires is None or item.state != 'open':
        return []
    actions: list[Action] = []
    for n in tracked:
        issue = view.issues.get(n)
        if issue is None or issue.get('state') != 'open':
            continue
        have = {b['number']: b for b in issue.get('blocked_by') or []}
        want = [b for b in item.requires if b != n]
        for b in want:
            blocker = view.issues.get(b)
            if blocker is None or 'id' not in blocker:
                actions.append({'action': 'warn', **item.ident, 'issue': b,
                                'reason': 'required record has no issue'})
            elif b not in have:
                actions.append({'action': 'link', **item.ident, 'issue': n, 'blocked_by': b,
                                'issue_id': blocker['id']})
        actions += [{'action': 'unlink', **item.ident, 'issue': n, 'blocked_by': b, 'issue_id': link.get('id')}
                    for b, link in have.items() if b not in want]
    return actions


def _fact_body(item: Desired, tracked: Sequence[int], view: _View) -> list[Action]:
    """An open issue's body holds the generated "Blocked by" section for the `pr:` entries,
    and the item's own marker in place of the one it `adopts`."""
    if item.state != 'open':
        return []
    actions: list[Action] = []
    for n in tracked:
        issue = view.issues.get(n)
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
IN_REVIEW = STATUS_PREFIX + 'in review'
IN_PROGRESS = STATUS_PREFIX + 'in progress'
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


def _restart_claims(items: Iterable[tuple[Desired, Sequence[int]]], pulls: Mapping[int, Pull],
                    closed: Sequence[Pull], issues: Mapping[int, Issue],
                    ) -> Iterator[tuple[Desired, list[Pull], list[int]]]:
    """Each landed plan step (proved, or one of its issues closed) that open pull requests work on,
    with the closed pull requests that cover it and its `pr` does not list, and those open ones.

    Whether a covering pull request landed is left to the caller: this much needs no `reachable`.
    """
    for item, tracked in items:
        if item.kind != 'plan-step' or not (
                item.state == 'closed' or any(issues.get(n, {}).get('state') == 'closed' for n in tracked)):
            continue
        plan_name, step = item.ident['plan'], item.ident['step']
        covering = [p for p in closed if p['number'] not in item.prs
                    and landed.covers(p, plan_name, step, item.branch, tracked)]
        working = sorted(n for n, pull in pulls.items()
                         if n in item.prs or landed.covers(pull, plan_name, step, item.branch, tracked))
        if covering and working:
            yield item, covering, working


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
    for item, covering, working in _restart_claims(items, pulls, closed, issues):
        plan_name, step = item.ident['plan'], item.ident['step']
        merged = sorted(p['number'] for p in covering if landed.landed(p))
        if merged:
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


def _landed_heads(closed: Iterable[Pull]) -> set[str]:
    """The head branches of the closed pull requests that merged into the trunk."""
    return {p['head'] for p in closed if p.get('merged') and p.get('trunk')}


def _landing_claims(closed: Sequence[Pull], by_number: Mapping[int, Issue]) -> Iterator[tuple[Pull, list[int], bool]]:
    """Each merged stacked pull request, with what its `reachable` decides in `_landing_findings`: the
    open issues it said it closes (`pr-landed` when it is reachable), and whether it is `stranded`
    when it is not (its base landed and no pull request re-lands it)."""
    landed = _landed_heads(closed)
    relanded = {n for p in closed if p.get('merged') and p.get('trunk') for n in p.get('relands', ())}
    for pull in closed:
        if pull.get('merged') and not pull.get('trunk'):
            yield (pull, [n for n in pull.get('closes', ()) if by_number.get(n, {}).get('state') == 'open'],
                   pull['base'] in landed and pull['number'] not in relanded)


def reachable_used(desired: Iterable[Desired], issues: Sequence[Issue], pulls: Iterable[Pull],
                   closed: Sequence[Pull]) -> set[int]:
    """The closed pull requests whose `reachable` can change what `plan` returns, for `GitHub.closed_pulls`.

    `plan` reads it in two places, and both get their candidates from the function that this one
    calls. `_landing_findings` reads it for a pull request that names an issue still open, or
    that is stranded when its head is off the trunk. `_restarted_steps` reads it, through
    `landed.landed`, for one that covers a landed step which an open pull request works on and
    whose `pr` does not list it. For any other pull request no value of `reachable` changes an action.
    """
    by_number = {i['number']: i for i in issues}
    used = {pull['number'] for pull, still_open, strandable in _landing_claims(closed, by_number)
            if still_open or strandable}
    items = _tracked_by(desired, _marked(issues))
    for _, covering, _ in _restart_claims(items, {p['number']: p for p in pulls}, closed, by_number):
        used.update(p['number'] for p in covering)
    return used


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
    landed = _landed_heads(closed)
    found: list[Action] = []
    for pull, still_open, strandable in _landing_claims(closed, by_number):
        if pull.get('reachable'):
            found += [{'action': 'pr-landed', 'issue': n, 'pr': pull['number'], 'record': dict(tracker[n]) if n in tracker else None,
                       'reason': 'pull request closed this issue on a stacked base and its commits reached the trunk; '
                                 'prove the record or add one'}
                      for n in still_open]
        elif pull.get('reachable') is False and strandable:
            found.append({'action': 'stranded', 'pr': pull['number'], 'base': pull['base'], 'commit': pull.get('sha', ''),
                          'reason': 'pull request merged into a branch that had already landed; its commits are not on the trunk'})
    found += [{'action': 'base-landed', 'pr': n, 'base': pull['base'],
               'reason': 'the base branch already landed; change the base of the pull request to the trunk'}
              for n, pull in open_pulls.items() if pull['base'] in landed]
    return found


def _status_labels(ident: Mapping[str, str], tracked: Sequence[int], view: _View,
                   keep_manual: bool = False) -> list[Action]:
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
        issue = view.issues.get(n)
        if issue is None:
            continue
        names, add, remove = _label_names(issue), [], []
        is_open = issue.get('state') == 'open'
        for label, wanted in ((IN_REVIEW, is_open and n in view.in_review),
                              (IN_PROGRESS, is_open and n not in view.in_review and n in view.started)):
            have = [x for x in names if x.casefold() == label]
            if wanted and not have:
                add.append(label)
            elif have and not wanted and not (keep_manual and is_open
                                              and not (label == IN_PROGRESS and n in view.in_review)):
                remove += have
        if add or remove:
            actions.append({'action': 'label', **ident, 'issue': n, 'add': add, 'remove': remove})
    return actions


def _fact_status(item: Desired, tracked: Sequence[int], view: _View) -> list[Action]:
    """The derived status labels (`_status_labels`) of the issues that track the record."""
    return _status_labels(item.ident, tracked, view)


def _fact_stack(item: Desired, tracked: Sequence[int], view: _View) -> list[Action]:
    """The record's open pull requests are stacked on those of the records it requires (`_stack_findings`)."""
    return _stack_findings(_stack_of(item), view.pulls)


def _fact_listed(item: Desired, tracked: Sequence[int], view: _View) -> list[Action]:
    """A number the record lists that is not an existing issue (a pull request, a typo) is a `warn`."""
    return [{'action': 'warn', **item.ident, 'issue': n, 'reason': 'listed number is not an issue'}
            for n in item.listed if n not in view.issues]


def _fact_duplicates(item: Desired, tracked: Sequence[int], view: _View) -> list[Action]:
    """Two or more open issues that carry the record's marker are a `warn`: close the duplicates."""
    open_marked = [i['number'] for i in view.by_marker.get(item.marker, [])
                   if i.get('state') == 'open'] if item.marker else []
    if len(open_marked) < 2:
        return []
    return [{'action': 'warn', **item.ident, 'issues': open_marked,
             'reason': f"open issues {', '.join(f'#{n}' for n in open_marked)} all carry the marker "
                       f"{item.marker}; the record tracks all of them, so close the duplicates"}]


def _fact_step_landed(item: Desired, tracked: Sequence[int], view: _View) -> list[Action]:
    """An open plan step whose pull request merged into the plan's trunk lacks its proof."""
    if not item.trunk or item.state != 'open':
        return []
    return [{'action': 'step-landed', **item.ident, 'pr': n,
             'reason': 'pull request merged into the plan trunk without step proof'}
            for n in item.prs if view.merged_pulls.get(n) == item.trunk]


def _fact_unmarked_step(item: Desired, tracked: Sequence[int], view: _View) -> list[Action]:
    """A step tracked by its pull request alone never closes the open issue that carries its marker."""
    if item.kind != 'plan-step' or item.marker:
        return []
    return [{'action': 'warn', **item.ident, 'issue': i['number'],
             'reason': f"the step names a pr and no issue, so open issue #{i['number']} that carries its "
                       f"marker would never close; add issue: {i['number']} to the step"}
            for i in view.by_marker.get(_record_marker('plan', item.ident['plan'], item.ident['step']), [])
            if i.get('state') == 'open']


def _fact_step_pr(item: Desired, tracked: Sequence[int], view: _View) -> list[Action]:
    """A pull request from a plan step's branch that the step's `pr` does not list.

    Pull requests created after the step landed (`_step_landed_at`) are not the step's.
    """
    if item.kind != 'plan-step' or not item.branch:
        return []
    landed_at = _step_landed_at(item, view.closed_pulls)
    return [{'action': 'step-pr', **item.ident, 'pr': n, 'branch': item.branch,
             'reason': 'pull request from the step branch is not listed in its pr'}
            for n in sorted({p['number'] for p in (*view.pulls.values(), *view.closed_pulls)
                             if p['head'] == item.branch
                             and not (landed_at and p.get('created_at', '') > landed_at)} - set(item.prs))]


def _fact_part_of(item: Desired, tracked: Sequence[int], view: _View) -> list[Action]:
    """Each issue that tracks the record is a sub-issue of the parent record's issue.

    An issue missing from the parent's `sub_issues` (the snapshot's list of its children)
    is a `link`; GitHub allows one parent per issue, so the link replaces any other parent.
    A record whose parent has no `issue` plans nothing, and a parent that is not an issue
    gets a `warn`. A sub-issue that GitHub holds but no record asks for is `unlink`,
    planned across items by `_unexpected_sub_issues`.
    """
    if not item.parent_issue:
        return []
    parent = view.issues.get(item.parent_issue)
    if parent is None:
        return [{'action': 'warn', **item.ident, 'issue': item.parent_issue,
                 'reason': f'parent issue of {item.parent} is not an issue'}]
    children = set(parent.get('sub_issues') or ())
    return [{'action': 'link', **item.ident, 'issue': n, 'parent': item.parent_issue,
             'sub_issue_id': view.issues[n].get('id')}
            for n in tracked if n in view.issues and n != item.parent_issue and n not in children]


def _keyword_warnings(items: Iterable[Desired], by_marker: Mapping[str, list[Issue]],
                     issues: Mapping[int, Issue], pulls: Mapping[int, Pull]) -> list[Action]:
    """A `warn` for an open pull request that closes, by keyword, an issue that only proof may close.

    Those are the own issue of an unmet goal criterion (the one the sync opened for it, which
    carries the marker) and every open issue of an unproved plan step (its `issue` and the one
    carrying its marker). GitHub would close it on merge whether or not the record holds; the sync
    closes it when the criterion is met or the step is proved. Name it with `Refs #n` instead.
    Issues a criterion lists in `issues:` are work items that their pull requests may close.
    """
    owned: dict[int, tuple[Desired, str]] = {}
    for item in items:
        if item.state != 'open':
            continue
        marked = [i['number'] for i in by_marker.get(item.marker, []) if i.get('state') == 'open']
        if item.kind == 'plan-step':
            listed = [n for n in item.listed if issues.get(n, {}).get('state') == 'open']
            owned.update(dict.fromkeys([*listed, *marked], (item, 'step is proved')))
        elif item.confirm_closed:
            owned.update(dict.fromkeys(marked, (item, 'criterion is met')))
    return [{'action': 'warn', **owned[n][0].ident, 'issue': n, 'pr': p,
             'reason': f'pull request #{p} closes #{n} by keyword; the sync closes it when the '
                       f'{owned[n][1]}, so write `Refs #{n}`'}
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


def _fact_comment(item: Desired, tracked: Sequence[int], view: _View) -> list[Action]:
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
        issue = view.issues.get(n)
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


# Each mirrored fact: (item, tracked issue numbers, the indexed snapshot) -> actions, in this order.
FACTS: tuple[Callable[[Desired, Sequence[int], _View], list[Action]], ...] = (
    _fact_listed, _fact_exists, _fact_state, _fact_plan_complete, _fact_not_planned, _fact_closed_unproved,
    _fact_confirm, _fact_priority, _fact_part_of, _fact_requires, _fact_body, _fact_comment, _fact_duplicates,
    _fact_status, _fact_stack, _fact_step_landed, _fact_unmarked_step, _fact_step_pr)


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


def _resolve_parent(item: Desired, tracked: Sequence[int], by_marker: Mapping[str, list[Issue]],
                    coming: Collection[str]) -> tuple[Desired, list[Action]]:
    """Give an item whose parent has no number (`parent_marker`) the issue that carries that marker.

    While no issue carries it, the item's sub-issue links wait: a `warn` when it has an issue or this
    run opens one, `pending` when this run also opens the parent's issue, so the next run links it.
    """
    if item.parent_issue or not item.parent_marker:
        return item, []
    found = _tracking_marked(by_marker.get(item.parent_marker, []))
    if found:
        return replace(item, parent_issue=found[0]), []
    if not tracked and item.marker not in coming:
        return item, []
    pending = {'pending': True} if item.parent_marker in coming else {}
    return item, [{'action': 'warn', **item.ident, **pending,
                   'reason': f'the issue of {item.parent} does not exist yet ({item.parent_marker}); '
                             'sub-issue links wait for it'}]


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


def _tracked_by(desired: Iterable[Desired], by_marker: Mapping[str, list[Issue]]) -> list[tuple[Desired, list[int]]]:
    """Each desired item with the issues that track it: those it lists, then those that carry its marker."""
    return [(item, list(dict.fromkeys([*item.listed, *_tracking_marked(by_marker.get(item.marker, []))])))
            for item in desired]


def _view(snapshot: Snapshot, by_marker: Mapping[str, list[Issue]],
          tracked_by: Sequence[tuple[Desired, Sequence[int]]]) -> _View:
    """Index the snapshot once, and find the issues an open pull request or a branch works on."""
    open_pulls = {p['number']: p for p in snapshot.pulls}
    in_review = {n for pull in open_pulls.values()
                 for source in ('closes', 'closing_intent', 'refs') for n in pull.get(source, ())}
    in_review.update(record.issue for record in snapshot.records
                     if record.issue is not None and any(pr in open_pulls for pr in record.prs))
    branches = set(snapshot.branches)
    started = {n for b in branches for n in branch_numbers(b)}
    for item, tracked in tracked_by:
        if any(pr in open_pulls for pr in item.prs):
            in_review.update(tracked)
        if item.branch in branches:
            started.update(tracked)
    return _View({i['number']: i for i in snapshot.issues}, by_marker, open_pulls,
                 snapshot.closed_pulls, snapshot.merged_pulls, in_review, started)


# Facts that only the first record tracking an issue acts on: an issue gets one status label action.
FIRST_ONLY = (_fact_status,)


def plan(desired: Iterable[Desired], snapshot: Snapshot, options: PlanOptions = PlanOptions()) -> list[Action]:
    """Return actions for desired items and orphaned trusted markers.

    Each item's actions come from `FACTS`. With `snapshot.backed`, each open issue that no
    record tracks, lists, or marks is an `unbacked` action: information, not drift unless
    `options.unbacked_drift`. An issue with one of `options.unbacked_ignore_labels` is exempt.
    With `options.stale_after_days`, a tracked open issue with no open pull request or branch
    and no update for that long is a `stale` action: a list for the scheduled job, never drift.

    A trusted marker absent from both the desired items and `snapshot.known_markers` is an
    `orphan` finding for each open issue carrying it. Markers count only in issues opened by
    `BOT`. Issues that are neither listed by a record nor marked by `BOT` only receive derived
    status updates. Applying the result and planning again returns only `noop` actions.
    """
    by_marker = _marked(snapshot.issues)
    tracked_by = _tracked_by(desired, by_marker)
    view = _view(snapshot, by_marker, tracked_by)
    coming = {item.marker for item, tracked in tracked_by if _fact_exists(item, tracked, view)}
    items: list[tuple[Desired, list[int]]] = []
    unresolved: list[Action] = []
    for item, tracked in tracked_by:
        item, warns = _resolve_requires(item, by_marker, coming)
        unresolved += warns
        item, warns = _resolve_parent(item, tracked, by_marker, coming)
        unresolved += warns
        items.append((item, tracked))
    actions, skip = _disagreements(items)
    skip.update({fact: set() for fact in FIRST_ONLY})
    actions += unresolved
    tracked_issues: set[int] = set()
    tracker: dict[int, Mapping[str, str]] = {}
    for item, tracked in items:
        for n in tracked:
            tracker.setdefault(n, item.ident)
        tracked_issues.update(tracked)
        found = [a for fact in FACTS
                 for a in fact(item, [n for n in tracked if n not in skip[fact]] if fact in skip else tracked, view)]
        for fact, (_, claim) in CLAIMS.items():
            if claim(item) is not None:
                skip[fact].update(tracked)  # the first record's say is the only one acted on
        for fact in FIRST_ONLY:
            skip[fact].update(tracked)
        actions += found
        if not found and (item.marker or item.kind != 'plan-step'):
            reason = ('deferred' if item.deferred else 'met') + '; no open issue' if item.state == 'closed' else 'tracked'
            actions.append({'action': 'noop', **item.ident, 'reason': reason, 'issues': tracked})
    actions += _landing_findings(view.closed_pulls, view.pulls, view.issues, tracker)
    actions += _keyword_warnings((item for item, _ in items), by_marker, view.issues, view.pulls)
    actions += _contested_steps(items, view.pulls)
    actions += _restarted_steps(items, view.pulls, view.closed_pulls, view.issues)
    current_markers = set(snapshot.known_markers) | {item.marker for item, _ in items if item.marker}
    # A step tracked by its pull request alone still owns its marker; `_fact_unmarked_step` names the issue.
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
    actions += [a for a in _unexpected_sub_issues(items, view.issues) if a['issue'] not in orphan_only]
    untracked = [n for n in view.issues if n not in tracked_issues and n not in orphan_numbers]
    if untracked:
        actions += _status_labels({}, untracked, view, keep_manual=True)
    for stack in snapshot.stacks:
        actions += _stack_findings(stack, view.pulls)
    if snapshot.backed is not None:
        actions += _unbacked(view, tracked_issues, snapshot, options)
    if options.stale_after_days:
        actions += _stale(view.issues, tracked_issues - view.in_review - view.started, options.stale_after_days,
                          options.now or datetime.now(timezone.utc))
    return actions


def _unbacked(view: _View, tracked_issues: set[int], snapshot: Snapshot, options: PlanOptions) -> list[Action]:
    """An `unbacked` action for each open issue that no record tracks, lists, marks, or names."""
    marked_issues = {issue['number'] for issues in view.by_marker.values() for issue in issues}
    known = (tracked_issues | marked_issues | set(snapshot.backed or ())
             | {r.issue for r in snapshot.records if r.issue is not None})
    exempt = {x.casefold() for x in options.unbacked_ignore_labels}
    drifts = options.unbacked_drift
    return [{'action': 'unbacked', 'issue': n, 'title': issue.get('title', ''), 'drift': drifts,
             'reason': 'open issue that no record names' + (
                 '; track it as a feature, plan step, criterion, or decision, or close it' if drifts else '')}
            for n, issue in view.issues.items() if issue.get('state') == 'open' and n not in known
            and not exempt.intersection(x.casefold() for x in _label_names(issue))]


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


# How each action counts. The planner builds the actions, and this is the one place that says
# what each is: `drift` is a difference that `--apply` fixes, `report only` is drift that a person
# has to fix (a record or a pull request changes), a `note` asks a person for a judgment that no
# record states yet, and an action that is `listed` or `in sync` is not drift. `unbacked` is
# drift only when `sync.unbacked` is `drift`. The table in docs/github-sync.md is pinned to it.
DRIFT = 'drift'
REPORT = 'report only'
NOTE = 'note'
LISTED = 'listed'
IN_SYNC = 'in sync'
UNBACKED = 'depends on sync.unbacked'
ACTIONS = {
    'create': DRIFT, 'label': DRIFT, 'link': DRIFT, 'unlink': DRIFT, 'body': DRIFT,
    'decision-comment': DRIFT, 'decision-comment-update': DRIFT, 'close': DRIFT, 'comment': DRIFT,
    'stack': REPORT, 'step-landed': REPORT, 'step-pr': REPORT, 'pr-landed': REPORT, 'stranded': REPORT,
    'base-landed': REPORT, 'closed-unproved': REPORT, 'restarted-step': REPORT, 'warn': REPORT, 'orphan': REPORT,
    'plan-complete': NOTE, 'contested-step': NOTE, 'needs-attention': NOTE, 'proposed-plan-proved': NOTE,
    'unbacked': UNBACKED, 'stale': LISTED, 'noop': IN_SYNC,
}
NOT_DRIFT = tuple(name for name, kind in ACTIONS.items() if kind in (NOTE, LISTED, IN_SYNC))
REPORT_ONLY = tuple(name for name, kind in ACTIONS.items() if kind == REPORT)


def drift(actions: Iterable[Action], ignore_derived: bool = False) -> list[Action]:
    """The actions that differ from GitHub: everything but those that are `in sync`, `listed`, or a
    `note` (`ACTIONS`), and an `unbacked` issue the settings do not make drift. With `ignore_derived`,
    also not the derived status labels (`_derived_status`) nor a "met at" comment owed to an
    issue that GitHub closed by keyword: both wait only for the next sync of `main`."""
    return [a for a in actions if a['action'] not in NOT_DRIFT and not (a['action'] == 'unbacked' and not a.get('drift'))
            and not (ignore_derived and (_derived_status(a) or a['action'] == 'comment'))]


# What `--apply` cannot fix is `REPORT_ONLY`. An
# `unbacked` action is also one when the settings make it drift. A `pending` warn is
# not: it waits on an issue that the same run creates.


def _report_only(action: Action) -> bool:
    return ((action['action'] in REPORT_ONLY and not action.get('pending'))
            or bool(action['action'] == 'unbacked' and action.get('drift')))


def _named_pulls(action: Action) -> set[int]:
    """The pull requests a finding names in `pr` or `prs`."""
    named = [action.get('pr'), *(action.get('prs') or ())]
    return {n for n in named if isinstance(n, int) and not isinstance(n, bool)}


def _stack_pulls(number: int, pulls: Sequence[Pull]) -> set[int]:
    """Pull request `number` and the open pull requests below it in its stack; empty for no number.

    Only the top of a stack runs `sync-check`, and it holds every layer, so it answers for them all.
    """
    if not number:
        return set()
    by_number = {p['number']: p for p in pulls}
    if number not in by_number:
        return {number}
    below = _bases_below(by_number[number]['base'], by_number)
    return {number} | {n for n, p in by_number.items() if p['head'] in below}


def _compare_drift(base: Sequence[Action], head: Sequence[Action], charged: Collection[int] = ()) -> list[Action]:
    """The drift a pull request has to fix: what only its head has and `--apply` cannot fix, and
    what names one of the `charged` pull requests (it and the layers below it), even when the
    base has it too: the open pull request named in a finding causes it or has to fix it.
    The rest of the head's own drift is pending on merge."""
    def identity(action: Action) -> Action:
        # Adding the record that `pr-landed` asks for names it; the finding is the same.
        return {k: v for k, v in action.items() if k != 'record' or action['action'] != 'pr-landed'}

    known = [identity(a) for a in base]
    return [a for a in head if _report_only(a) and (identity(a) not in known or _named_pulls(a) & set(charged))]


# -- command -----------------------------------------------------------------------

GUIDANCE = ("sync is not configured. Add a `sync:` section to ubiq.yaml, for example:\n"
            "  sync:\n    repo: owner/name\n    records:\n"
            "      - {glob: \"docs/goals/*-goal.md\", kind: goal}")


def _dump(value: Any) -> None:
    print(json.dumps(value, indent=2))


@dataclass(frozen=True)
class SyncOptions:
    """One `ubiq sync github` run: its flags, and the environment variables it reads.

    `from_args` is the one place that reads either. A flag that the namespace lacks, or
    sets to None, keeps its default, so a caller may name only the flags it uses.
    """
    root: str = '.'
    repo: str | None = None
    apply: bool = False
    check: bool = False
    record_prs: bool = False
    ref: str | None = None
    baseline: str | None = None
    results: str | None = None
    ignore_derived: bool = False
    token: str = ''  # GITHUB_TOKEN
    default_repo: str = ''  # GITHUB_REPOSITORY
    head_sha: str = ''  # GITHUB_SHA: the revision a workflow runs on
    base_ref: str = ''  # GITHUB_BASE_REF: a pull request's base branch
    shared_reads: str = ''  # UBIQ_GITHUB_READS: the file of GitHub reads that `--check` runs share
    etags: str = ''  # UBIQ_GITHUB_ETAGS: the file of replies and ETags that later runs send back
    workers: str = ''  # UBIQ_GITHUB_WORKERS: how many GitHub reads run at once (`github.read_workers`)
    pull_number: int = 0  # GITHUB_REF `refs/pull/<n>/merge`: the pull request a workflow checks

    @classmethod
    def from_args(cls, args: Any, environ: Mapping[str, str] | None = None) -> SyncOptions:
        env = os.environ if environ is None else environ
        flags = {f.name for f in fields(cls)} - {'token', 'default_repo', 'head_sha', 'base_ref', 'shared_reads',
                                                 'etags', 'workers', 'pull_number'}
        given = {k: v for k, v in vars(args).items() if k in flags and v is not None}
        pull = re.fullmatch(r'refs/pull/(\d+)/merge', env.get('GITHUB_REF', ''))
        return cls(**given, token=env.get('GITHUB_TOKEN', ''), default_repo=env.get('GITHUB_REPOSITORY', ''),
                   head_sha=env.get('GITHUB_SHA', ''), base_ref=env.get('GITHUB_BASE_REF', ''),
                   shared_reads=env.get('UBIQ_GITHUB_READS', ''),
                   etags=env.get('UBIQ_GITHUB_ETAGS', ''), workers=env.get('UBIQ_GITHUB_WORKERS', ''),
                   pull_number=int(pull[1]) if pull else 0)


def _head(root: Path, options: SyncOptions) -> str:
    if options.head_sha and not options.ref:
        return options.head_sha
    return revision.run_git(root, 'rev-parse', options.ref or 'HEAD').stdout.decode(errors='replace').strip()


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
                # scenarios loads gherkin (about 80 ms), which most commands do not need
                from .scenarios import feature_of
                features = {feature_of(Path(path)).as_posix() for path in matched}
                for path in regular & (schemas | matched | features):
                    snapshot.fetch(path)
        except revision.RevisionError as exc:
            raise SyncError(str(exc)) from exc
        yield snapshot.root


def cmd_sync(args, transport: Transport = urllib_transport, pause: float = 1.0) -> int:
    """`ubiq sync github`: print the plan (default), `--apply` it, or `--check` for drift.

    `--ref REV` reads the records and `ubiq.yaml` at REV using the running
    version of ubiq. Pull request CI runs the base revision's version of ubiq
    from a worktree at that revision.
    """
    options = SyncOptions.from_args(args)
    root = Path(options.root).resolve()
    try:
        if not options.ref:
            return _sync(options, root, root, transport, pause)
        with revision_root(root, options.ref) as snapshot:
            return _sync(options, root, snapshot, transport, pause)
    except (SyncError, InvalidConfig, ConflictingGlossary, GlobError) as exc:
        return fail(str(exc), code=2)


def _report_unbacked(actions: Sequence[Action]) -> None:
    unbacked = [a['issue'] for a in actions if a['action'] == 'unbacked']
    if unbacked:
        print(f"unbacked: no record names open issue(s) {', '.join(f'#{n}' for n in unbacked)}", file=sys.stderr)


def _attention(plans: Sequence[Mapping[str, Any]], goals: Sequence[Mapping[str, Any]], sha: str,
               results: Mapping[tuple[str, str], str] | None) -> list[Action]:
    """`needs-attention` for each proved step whose advanced criterion is neither met nor deferred."""
    return needs_attention(plans, goals, results, sha)


def proposed_plans_proved(plans: Sequence[Mapping[str, Any]], sha: str,
                          results: Mapping[tuple[str, str], str] | None) -> list[Action]:
    """A `proposed-plan-proved` note for each `proposed` plan with more than half of its steps proved.

    A proposed plan mirrors nothing, so work that is mostly proved contradicts the status: set the
    plan to `active`. It needs the proof results, so `ubiq check` cannot see it. Like the other notes,
    it is never drift and never fails a run."""
    found: list[Action] = []
    for p in plans:
        steps = p['steps']
        done = sum(bool(proof.step_proof(p, step, results, sha)) for step in steps)
        if p.get('status') == 'proposed' and steps and done * 2 > len(steps):
            found.append({'action': 'proposed-plan-proved', 'plan': p['name'], 'proved': done, 'steps': len(steps),
                          'reason': f'{done} of {len(steps)} steps are proved but the plan is proposed; '
                                    f'set its status to active'})
    return found


def report_attention(actions: Sequence[Action]) -> None:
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
    span = landed.step_span(text.split('\n'), step)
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
        for changed in github._paged(f'/pulls/{number}/files'))


def _commit_pulls(github: GitHub, sha: str, path: str, lines: set[str]) -> list[int]:
    """The merged pull request that brought a commit's `lines` to `path`.

    A squash merge names one pull request. Once a stack merges upward, every layer below the commit's
    own holds it too, so among several only those whose own diff adds the lines count, and of those
    the first to merge.
    """
    try:
        batch = github._call('GET', f'{github.api}/commits/{sha}/pulls')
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


_Unrecorded = tuple[Mapping[str, Any], str, str, 'int | None', list[int]]


def _unrecorded_steps(plans: Sequence[Mapping[str, Any]], sha: str, results: Mapping[tuple[str, str], str] | None,
                      snapshot: Sequence[Issue]) -> list[_Unrecorded]:
    """Each step `landed.unrecorded` finds, as `(plan, step, why, opened, issues)`: `opened` is the
    issue the sync opened for a step with no `issue`, and `issues` are those that track the step."""
    proved = {(p['name'], step): bool(proof.step_proof(p, step, results, sha)) for p in plans for step in p['steps']}
    closed_issues = {i['number'] for i in snapshot if i.get('state') == 'closed'}
    marked = _marked(snapshot)
    found: list[_Unrecorded] = []
    for plan_record, step, why in landed.unrecorded(plans, proved, closed_issues):
        spec = plan_record['steps'][step]
        # The issue the sync opened for a step with no `issue`: keep tracking it once the step has a pr.
        opened = None if spec.get('issue') else next(
            iter(_tracking_marked(marked.get(_record_marker('plan', plan_record['name'], step), []))), None)
        found.append((plan_record, step, why, opened, [spec['issue']] if spec.get('issue') else [opened] if opened else []))
    return found


def _unissued_steps(plans: Sequence[Mapping[str, Any]], snapshot: Sequence[Issue]) -> list[tuple[Mapping[str, Any], str, int]]:
    """Each step of an active or done plan that names a `pr` and no `issue` while an issue the sync
    opened carries its marker, with that issue's number. `unrecorded` never finds these: they have a `pr`."""
    marked = _marked(snapshot)
    found = []
    for plan_record in plans:
        if plan_record.get('status') not in ('active', 'done') or not isinstance(plan_record.get('steps'), Mapping):
            continue
        for step, spec in plan_record['steps'].items():
            if not isinstance(spec, Mapping) or spec.get('issue') or not spec.get('pr'):
                continue
            opened = next(iter(_tracking_marked(marked.get(_record_marker('plan', plan_record['name'], step), []))), None)
            if opened is not None:
                found.append((plan_record, step, opened))
    return found


def _covering(closed: Iterable[Pull], unrecorded: _Unrecorded) -> list[Pull]:
    """The closed pull requests that `landed.covers` an unrecorded step."""
    plan_record, step, _, _, issues = unrecorded
    return [p for p in closed
            if landed.covers(p, plan_record['name'], step, plan_record['steps'][step].get('branch', ''), issues)]


def _opened_plan_issues(plans: Sequence[Mapping[str, Any]], snapshot: Sequence[Issue]) -> list[tuple[Mapping[str, Any], int]]:
    """Each active plan with no `issue`, with the number of the issue the sync opened for it
    (`plan_issue_desired`), which carries its marker."""
    marked = _marked(snapshot)
    found = [(p, next(iter(_tracking_marked(marked.get(_record_marker('plan', p['name']), []))), None))
             for p in plans if not p.get('issue') and p['status'] == 'active']
    return [(p, number) for p, number in found if number is not None]


def _finished(plans: Sequence[Mapping[str, Any]], features: Sequence[Mapping[str, Any]], sha: str,
              results: Mapping[tuple[str, str], str] | None) -> list[tuple[Mapping[str, Any], str, str]]:
    """`(record, status, why)` for each active plan whose every step is proved, and each `planned`
    feature whose executable proof passed: the status `--record-prs` writes. A proposed plan keeps
    its `proposed-plan-proved` note, and a feature with no executable proof is shipped by a person
    (`judge` proves it only by its review when it claims `shipped`)."""
    found: list[tuple[Mapping[str, Any], str, str]] = [
        (p, 'done', 'every step is proved') for p in plans
        if p['status'] == 'active' and p['steps'] and all(proof.step_proof(p, s, results, sha) for s in p['steps'])]
    return found + [(f, 'shipped', 'its proof passed') for f in features
                    if f.get('status') == 'planned' and proof.judge(f, f['name'], _feature_path(f), results, sha).proved]


def _record_prs(root: Path, github: GitHub, steps: Sequence[_Unrecorded], closed_pulls: Sequence[Pull],
                plan_issues: Sequence[tuple[Mapping[str, Any], int]] = (),
                unissued: Sequence[tuple[Mapping[str, Any], str, int]] = (),
                finished: Sequence[tuple[Mapping[str, Any], str, str]] = ()) -> int:
    """`ubiq sync github --record-prs`: write `pr:` into each step `landed.unrecorded` finds.

    A step's pull requests are the merged ones that reached the trunk and `landed.covers` it, read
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
    recorded, unmatched, written = [], [], []
    for plan_record, step, number in unissued:
        entry = {'plan': plan_record['name'], 'step': step, 'path': plan_record['path'], 'issue': number,
                 'why': "the sync opened the step's issue"}
        path = root / plan_record['path']
        try:
            path.write_text(landed.set_step_issue(path.read_text(encoding='utf-8'), step, number), encoding='utf-8')
        except (OSError, ValueError) as exc:
            unmatched.append({**entry, 'reason': str(exc)})
            continue
        recorded.append(entry)
    for plan_record, plan_issue in plan_issues:
        entry = {'plan': plan_record['name'], 'path': plan_record['path'], 'issue': plan_issue,
                 'why': "the sync opened the plan's issue"}
        path = root / plan_record['path']
        try:
            path.write_text(landed.set_plan_issue(path.read_text(encoding='utf-8'), plan_issue), encoding='utf-8')
        except (OSError, ValueError) as exc:
            unmatched.append({**entry, 'reason': str(exc)})
            continue
        recorded.append(entry)
    for unrecorded in steps:
        plan_record, step, why, opened, _ = unrecorded
        prs = sorted(p['number'] for p in _covering(closed_pulls, unrecorded) if landed.landed(p))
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
    for record, status, why in finished:
        kind = 'plan' if status == 'done' else 'feature'
        entry = {kind: record['name'], 'path': record['path'], 'status': status, 'why': why}
        path = root / record['path']
        try:
            path.write_text(landed.set_status(path.read_text(encoding='utf-8'), status), encoding='utf-8')
        except (OSError, ValueError) as exc:
            unmatched.append({**entry, 'reason': str(exc)})
            continue
        written.append(entry)
    _dump({'recorded': recorded, 'finished': written, 'unmatched': unmatched})
    for entry in unmatched:
        name = '/'.join(entry[k] for k in ('plan', 'step', 'feature') if k in entry)
        print(f"unmatched: {name} ({entry['why']}): {entry['reason']}", file=sys.stderr)
    return 0


def unrecorded_pr_diagnostics(root: Path, results_path: str | None, read_github: bool,
                              transport: Transport = urllib_transport) -> list[Any]:
    """W019 for `ubiq check --results FILE` and `--github`: each step of an active or done plan that
    landed (its proof passed in the results, or its issue is closed on GitHub) and names no `pr`."""
    cfg = load_config(root)
    if cfg.sync is None:
        return []
    records = _Records(cfg)
    plans = records.of(_Plans())
    results = None
    if results_path:
        # scenarios loads gherkin (about 80 ms), which most commands do not need
        from .scenarios import load_results
        results = load_results(Path(results_path), root, plan_tags=records.named_tags())
    proved = {(p['name'], step): bool(proof.step_proof(p, step, results)) for p in plans for step in p['steps']}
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


def _sync(options: SyncOptions, root: Path, source: Path, transport: Transport, pause: float) -> int:
    cfg = load_config(source)
    if cfg.sync is None and options.ref:
        print(f'skipped: {options.ref} has no sync section in ubiq.yaml, so it mirrors nothing', file=sys.stderr)
        return 0
    if cfg.sync is None:
        print(f"error: {GUIDANCE}", file=sys.stderr)
        return 2
    repo = options.repo or cfg.sync.repo or options.default_repo
    if not repo:
        print('error: name the repository in sync.repo, --repo, or GITHUB_REPOSITORY', file=sys.stderr)
        return 2
    if options.apply and not options.token:
        print('error: --apply needs GITHUB_TOKEN', file=sys.stderr)
        return 2
    if options.record_prs and options.ref:
        print('error: --record-prs edits the plan files in the checkout, so it reads no --ref', file=sys.stderr)
        return 2
    if options.check and not options.token:
        print(f'skipped: --check needs GITHUB_TOKEN to read {repo}; the mirror was not compared',
              file=sys.stderr)
        return 0
    try:
        workers = read_workers(options.workers)
    except ValueError as exc:
        print(f'error: {exc}', file=sys.stderr)
        return 2
    baseline = None
    if options.baseline:
        try:
            text = Path(options.baseline).read_text()
            baseline = json.loads(text) if text.strip() else []  # a skipped base check prints nothing
        except (OSError, ValueError) as exc:
            print(f'error: --baseline: {exc}', file=sys.stderr)
            return 2
    # Conditional reads sit below the shared ones, so a read that a check shares costs nothing twice.
    etags = ETagReads(Path(options.etags), transport, urllib_fetch) if options.etags else None
    reads: Transport = etags or transport
    # Only a check shares its reads: an apply or a record of pull requests acts on GitHub as it is now.
    shared = SharedReads(Path(options.shared_reads), reads) if options.check and options.shared_reads else None
    github = GitHub(repo, options.token, shared or reads, pause, workers)
    settings = PlanOptions(unbacked_drift=cfg.sync.unbacked == 'drift',
                           unbacked_ignore_labels=cfg.sync.unbacked_ignore_labels,
                           stale_after_days=cfg.sync.stale_after_days)
    status = 2
    try:
        status = _read_and_act(cfg, settings, options, root, source, repo, baseline, github, shared)
        return status
    finally:
        if etags:
            etags.save(complete=status in (0, 1))


def _read_and_act(cfg: Config, settings: PlanOptions, options: SyncOptions, root: Path, source: Path, repo: str,
                  baseline: list[Action] | None, github: GitHub, shared: SharedReads | None) -> int:
    """Plan against GitHub's state and report it, or apply it; the exit status of `ubiq sync github`."""
    try:
        planned = _plan_run(cfg, settings, options, root, source, github)
        if shared:
            shared.save()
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
    if isinstance(planned, int):
        return planned
    actions, pulls = planned
    if options.check:
        return _check(actions, baseline, options, repo, _stack_pulls(options.pull_number, pulls))
    if not options.apply:
        return _print_plan(actions)
    return _apply(actions, github)


def _plan_run(cfg: Config, settings: PlanOptions, options: SyncOptions, root: Path, source: Path,
              github: GitHub) -> tuple[list[Action], list[Pull]] | int:
    """Read the records and GitHub, and plan; `--record-prs` and a bad `--results` end with an exit code.
    Returns the actions and the open pull requests."""
    index = Index(cfg)
    tracked = tracked_records(cfg, index=index)
    records = _Records(cfg, index)
    results = None
    if options.results:
        # scenarios loads gherkin (about 80 ms), which most commands do not need
        from .scenarios import load_results
        try:
            results = load_results(Path(options.results), root, declaration_root=source,
                                   plan_tags=records.named_tags())
        except (OSError, ValueError, KeyError, TypeError) as exc:
            print(f'error: --results: {exc}', file=sys.stderr)
            return 2
    sha = _head(root, options)
    desired = records.desired(sha, tracked, results)
    parents = {d.parent_issue for d in desired if d.parent_issue}
    issues = github.snapshot(parents)
    # A plan with no `issue` is the parent of its steps through the issue that carries its marker.
    marked = _marked(issues)
    issues = github.with_sub_issues(issues, {n for d in desired if d.parent_marker and not d.parent_issue
                                             for n in _tracking_marked(marked.get(d.parent_marker, []))[:1]} - parents)
    comment_issues = [n for d in desired if d.comment for n in d.listed]
    # `drift` drops the proof comment a closed issue still lacks from a check that ignores derived
    # facts, so that check does not read the comments of those issues: one read for each.
    confirmed = () if options.check and options.ignore_derived else confirmable(desired, issues)
    issues = github.with_comments(issues, [*comment_issues, *confirmed])
    # Reading each pull request's files costs calls per pull request; only the apply run,
    # which posts the contested-step note, needs the frontmatter-edit signal.
    pulls = github.pulls({p['path']: p['name'] for p in records.of(_Plans())} if options.apply else None)
    open_numbers = {pull['number'] for pull in pulls}
    # Whether a merged stacked pull request reached the trunk costs one compare read, so read it
    # only for those whose answer this run uses: the plan's (`reachable_used`), or the unrecorded steps'.
    unrecorded = _unrecorded_steps(records.of(_Plans()), sha, results, issues) if options.record_prs else []
    closed_pulls = github.closed_pulls(used=lambda closed: (
        {p['number'] for step in unrecorded for p in _covering(closed, step)} if options.record_prs
        else reachable_used(desired, issues, pulls, closed)))
    # The closed list says which of these merged and into what, so only the older ones cost a read.
    merged = github.merged_pulls((n for item in desired if item.trunk and item.state == 'open'
                                  for n in item.prs if n not in open_numbers), closed_pulls)
    if options.record_prs:
        return _record_prs(root, github, unrecorded, closed_pulls,
                           _opened_plan_issues(records.of(_Plans()), issues),
                           _unissued_steps(records.of(_Plans()), issues),
                           _finished(records.of(_Plans()), records.of(_Features()), sha, results))
    snapshot = Snapshot(issues, pulls, record_stacks(tracked), tracked.values(),
                        backed_issue_numbers(cfg, index=index), github.branches(), records.markers(),
                        merged_pulls=merged, closed_pulls=closed_pulls)
    actions = plan(desired, snapshot, settings)
    actions += _attention(records.of(_Plans()), records.of(_Goals()), sha, results)
    return actions + proposed_plans_proved(records.of(_Plans()), sha, results), pulls


def _check(actions: list[Action], baseline: list[Action] | None, options: SyncOptions, repo: str,
           charged: Collection[int] = ()) -> int:
    """`--check`: print the drift, and exit 1 when there is any. With a baseline, only what
    `_compare_drift` charges to the pull request counts."""
    # A pull request's own check fails for its own base only; the scheduled run reports every one.
    mine = options.base_ref
    actions = [a for a in actions if not (a['action'] == 'base-landed' and mine and a['base'] != mine)]
    found = drift(actions, options.ignore_derived)
    if baseline is not None:
        # What `--apply` fixes is pending: on merge for the head's own differences, and on
        # the apply run that the base waits for (or a later one) for the base's.
        gone = [a for a in baseline if a not in found]
        shared = [a for a in found if a in baseline]
        for label, listed in (('fixed by this change', [a for a in gone if _report_only(a)]),
                              ('no longer pending', [a for a in gone if not _report_only(a)]),
                              ('already on the base', [a for a in shared if _report_only(a)
                                                       and not _named_pulls(a) & set(charged)]),
                              ('pending on the base', [a for a in shared if not _report_only(a)]),
                              ('pending on merge', [a for a in found
                                                    if a not in baseline and not _report_only(a)])):
            if listed:
                print(f'{label}: {json.dumps(listed)}', file=sys.stderr)
        found = _compare_drift(baseline, found, charged)
    _dump(found)
    if found:
        print(f'drift: {len(found)} difference(s) between the records and {repo}: {_summary(found)}',
              file=sys.stderr)
    _report_unbacked(actions)
    _report_stale(actions)
    report_attention(actions)
    return 1 if found else 0


def _print_plan(actions: list[Action]) -> int:
    """The default mode: print every action, change nothing."""
    _dump(actions)
    report_attention(actions)
    return 0


def _apply(actions: list[Action], github: GitHub) -> int:
    """`--apply`: perform the actions, and exit 1 when a finding needs a person."""
    _report_unbacked(actions)
    _report_stale(actions)
    report_attention(actions)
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
