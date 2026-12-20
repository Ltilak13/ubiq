"""`ubiq claim PLAN STEP`: claim a ready plan step with the branch `claim/PLAN/STEP`.

[Decision 0034](../../../docs/decisions/0034-atomic-step-claim.md) says why a branch: GitHub
creates a reference only when it does not exist, so of two sessions that claim one step, one
succeeds and the other gets a 422. The branch starts with one empty commit on the plan's trunk
that names the step and the session, so a draft pull request can open from it at once.
"""
from __future__ import annotations

import os
import re
import sys
import urllib.error
from pathlib import Path
from typing import Any

from ..config import InvalidConfig, load_config
from ..index import Index
from ..records import ConflictingGlossary
from . import landed
from .github import GitHub, Transport, urllib_transport
from .ready import ready_work
from .sync import SyncError, load_plans

HOLDER = re.compile(r'^Claim-Session: (.+)$', re.MULTILINE)


def _branch_name(plan: str, step: str) -> str:
    return f'claim/{plan}/{step}'


def _refuse(reason: str, code: int = 1) -> int:
    print(f'error: {reason}', file=sys.stderr)
    return code


def _holder(github: GitHub, trunk: str, branch: str) -> str:
    try:
        reply = github.transport('GET', f'{github.api}/compare/{trunk}...{branch}', github.token, None)
        messages = [c['commit']['message'] for c in reply.get('commits', [])]
    except (OSError, KeyError, TypeError, AttributeError):
        return 'an unknown session'
    found = HOLDER.search(messages[0]) if messages else None
    return found.group(1).strip() if found else 'an unknown session'


def _create_branch(github: GitHub, trunk: str, branch: str, message: str) -> bool:
    """Create `branch` at a new empty commit on `trunk`: False when the create refuses it with a 422,
    because the branch exists. A 422 from any other call is an error, as is any other refusal."""
    def request(method: str, path: str, payload: dict | None = None) -> Any:
        return github.transport(method, f'{github.api}/{path}', github.token, payload)

    parent = request('GET', f'git/ref/heads/{trunk}')['object']['sha']
    tree = request('GET', f'git/commits/{parent}')['tree']['sha']
    commit = request('POST', 'git/commits', {'message': message, 'tree': tree, 'parents': [parent]})['sha']
    try:
        request('POST', 'git/refs', {'ref': f'refs/heads/{branch}', 'sha': commit})
    except urllib.error.HTTPError as exc:
        if exc.code == 422:
            return False
        raise
    return True


def cmd_claim(args, transport: Transport = urllib_transport) -> int:
    """Claim `args.step` of `args.plan`. Exit 0 when claimed, 1 when the step is not free or is held,
    2 when the claim could not be tried (no token, no such step, GitHub unreachable)."""
    root = Path(args.root).resolve()
    try:
        cfg = load_config(root)
        plans = load_plans(Index(cfg))
    except (SyncError, InvalidConfig, ConflictingGlossary) as exc:
        return _refuse(f'cannot read the plans: {exc}', 2)
    plan = next((p for p in plans if p['name'] == args.plan), None)
    if plan is None:
        return _refuse(f'no plan named {args.plan}', 2)
    if args.step not in plan['steps']:
        return _refuse(f'no step {args.step} in plan {args.plan}', 2)
    repo = args.repo or (cfg.sync.repo if cfg.sync else '') or os.environ.get('GITHUB_REPOSITORY')
    token = os.environ.get('GITHUB_TOKEN', '')
    if not (repo and token):
        return _refuse('a claim needs GITHUB_TOKEN and a repository (--repo, sync.repo, or GITHUB_REPOSITORY)', 2)
    github = GitHub(repo, token, transport, 0)
    try:
        pulls, closed = github.pulls(), github.closed_pulls()
    except (OSError, SyncError) as exc:
        return _refuse(f'cannot read the pull requests of {repo}: {exc}', 2)
    report = next(r for r in ready_work(plans, pulls, None, closed) if r['plan'] == args.plan)
    ready = {s['step']: s for s in report['ready']}
    merged_by = {s['step']: s['merged'] for s in report['landed']}
    earlier = landed.landed_pulls(closed, args.plan, args.step, _branch_name(args.plan, args.step))
    if earlier:
        merged_by.setdefault(args.step, earlier)
    if args.step in merged_by:
        merged = ', '.join(f'#{n}' for n in merged_by[args.step])
        return _refuse(f'step {args.step} landed in {merged}; prove it or record it, do not claim it')
    if args.step not in ready:
        return _refuse(f'step {args.step} is not ready: it is proved, or a step it requires is not')
    if ready[args.step]['covered_by']:
        covered = ', '.join(f'#{n}' for n in ready[args.step]['covered_by'])
        return _refuse(f'step {args.step} is covered by pull request {covered}; someone holds it')
    branch, trunk = _branch_name(args.plan, args.step), plan['trunk']
    session = args.session or os.environ.get('UBIQ_SESSION') or 'unknown'
    message = f'claim {args.plan}/{args.step}\n\nClaim-Session: {session}\n'
    try:
        created = _create_branch(github, trunk, branch, message)
    except (OSError, KeyError, TypeError) as exc:  # HTTPError is an OSError
        return _refuse(f'cannot create {branch}: {exc}', 2)
    if not created:
        return _refuse(f'step {args.step} is held: {branch} exists, claimed by {_holder(github, trunk, branch)}')
    print(f'claimed {args.plan}/{args.step}: branch {branch} created on {trunk}')
    return 0
