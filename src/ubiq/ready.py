"""`ubiq next`: the plan steps that can start now, and what already covers them.

A step is ready when it is open and every step it `requires` is proved, with the
proof that `proof.step_proof` judges as the sync does. With `GITHUB_TOKEN` and a
repository, the open and recently closed pull requests are read through
`github.GitHub` to show what covers a ready step and what already landed. Without that read,
no step is free: each ready step has `status` `unverified`, and only a read leaves it `ready`.
"""
from __future__ import annotations

import json
import os
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from . import landed, proof, xref
from .config import InvalidConfig, load_config
from .github import GitHub, Pull, Transport, urllib_transport
from .index import Index
from .records import ConflictingGlossary
from .sync import (
    SyncError,
    load_plans,
    proposed_plans_proved,
    report_attention,
    resolve_priority,
)
from .trial_results import attention, with_trials


def ready_work(plans: Sequence[Mapping[str, Any]], open_pulls: Sequence[Pull] | None = None,
               results: Mapping[tuple[str, str], str] | None = None,
               closed_pulls: Sequence[Pull] | None = None) -> list[dict[str, Any]]:
    """The work that can start in each `active` or `proposed` plan, for `ubiq next`.

    A step is done when `proof.step_proof` proves it, as the sync closes its issue. `ready` lists
    the open steps whose `requires` are all done, each with the open pull requests that cover
    it: its `pr`, or one whose head is its `branch`. With `open_pulls` None (GitHub not read),
    every `pr` counts. `undecided` lists the steps that would be ready but declare executable
    proof that no `results` decide. `no_issue` lists a proposed plan's steps without an issue.
    With `closed_pulls`, a step that would be ready but whose work already merged goes in `landed`
    instead, with those pull requests: one it lists in `pr`, or one that `landed.covers` it. A missing
    `pr` is not evidence that a step is free: unless both pull request lists were read, each ready step
    has `status` `unverified`, and with both read it has `ready`.
    """
    status = 'ready' if open_pulls is not None and closed_pulls is not None else 'unverified'
    proved = {(p['name'], step): bool(proof.step_proof(p, step, results)) for p in plans for step in p['steps']}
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
                          'status': status, 'covered_by': covered})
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
            if s['status'] == 'unverified':
                listed = f'; pr {covered} listed' if covered else ''
                lines.append(f"  {s['step']}{issue}{priority}: unverified, not known free{listed}; "
                             'pull requests not read')
                continue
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


def cmd_next(args, transport: Transport = urllib_transport) -> int:
    """`ubiq next`: print `ready_work`. A report: it always exits 0 and names what it could not read.

Exit 0 holds when the pull requests were not read, because the output carries it: each ready step is
`unverified` in text and in JSON, and stderr says why. Exit 2 stays for a run that could not report.
"""
    root = Path(args.root).resolve()
    try:
        cfg = load_config(root)
        index = Index(cfg)
        plans = load_plans(index)
    except (SyncError, InvalidConfig, ConflictingGlossary) as exc:
        print(f'note: cannot read the plans: {exc}', file=sys.stderr)
        return 0
    if not plans:
        print('note: no plan records; add a `kind: plan` entry under sync.records', file=sys.stderr)
        return 0
    results = None
    if args.results:
        # scenarios loads gherkin (about 80 ms), which most commands do not need
        from .scenarios import load_results
        try:
            results = load_results(Path(args.results), root, plan_tags=True)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            print(f'note: --results ignored: {exc}', file=sys.stderr)
        results = with_trials(results, index)
    for line in attention(index):
        print(f'note: {line}', file=sys.stderr)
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
        print("note: pull requests not read (that needs GITHUB_TOKEN and a repository); every ready step "
              "is marked unverified, not free: a step's `pr` counts as covering it, open or not, and "
              "merged work that no `pr` names is not seen, so search the open and merged pull requests "
              "before calling a step free", file=sys.stderr)
    try:
        report = ready_work(plans, pulls, results, closed)
    except (KeyError, TypeError, AttributeError) as exc:
        print(f'note: cannot read the plans: a field has the wrong type ({type(exc).__name__}: {exc}); '
              'run ubiq check for the schema error', file=sys.stderr)
        return 0
    print(json.dumps(report, indent=2) if args.json else _ready_text(report))
    if results is not None:
        # The note counts proved steps, so the revision its proof text would name is not needed.
        report_attention(proposed_plans_proved(plans, '', results))
    return 0
