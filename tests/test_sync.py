"""Plan and apply the GitHub issue mirror without touching GitHub (`ubiq sync github`)."""
import gzip
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from ubiq.cli import main
from ubiq.config import InvalidConfig, load_config
from ubiq.index import Index
from ubiq.schemas import RecordFile, record_files
from ubiq.tracking.github import ETagReads, GitHub, SharedReads, urllib_fetch
from ubiq.tracking.sync import (
    Snapshot,
    SyncError,
    cmd_sync,
    desired_from_config,
    drift,
    goal_desired,
    load_goal,
    plan,
)

ROOT = Path(__file__).resolve().parents[1]
SUPPORT = [{'feature': 'f', 'implementation': {'path': 'src/a.py', 'anchor': 'def a('},
            'check': {'path': 'tests/test_a.py', 'anchor': 'def test_a('}}]
REVIEW = {'by': 'Lucas', 'note': 'Assertions match the criterion.', 'at': 'b' * 40, 'date': '2026-12-01'}


def goal(**criteria):
    return {'name': 'demo-goal', 'path': 'docs/goals/demo-goal.md', 'criteria': criteria,
            'text': {ac: f'{n}. {ac}: Text of {ac}.' for n, ac in enumerate(criteria, 1)}}


def unmet(**extra):
    return {'assessment': 'partial', 'support': SUPPORT, 'gap': 'Needs review.', **extra}


def met(**extra):
    return {'assessment': 'met', 'support': SUPPORT, 'gap': 'None.', 'review': REVIEW, **extra}


def issue(number, state='open', marker=None, goal_name='demo-goal', login='github-actions[bot]', reason=None):
    body = 'text' if marker is None else f'text\n<!-- ubiq-goal: {goal_name} {marker} -->'
    return {'number': number, 'state': state, 'body': body, 'user': {'login': login},
            **({'state_reason': reason} if reason else {})}


def run(goals, existing, sha=''):
    return plan([d for g in goals for d in goal_desired(g, sha)], Snapshot(existing))


def test_unmet_criterion_without_issue_is_created_with_verifiable_body():
    [action] = run([goal(AC1=unmet())], [issue(9)])
    assert action['action'] == 'create'
    assert action['title'] == 'demo-goal AC1: Text of AC1.'
    for text in ('> 1. AC1: Text of AC1.', 'Needs review.', '`tests/test_a.py`: `def test_a(`',
                 '## Verify', 'ubiq check', 'python3 -m pytest tests/test_a.py',
                 '<!-- ubiq-goal: demo-goal AC1 -->'):
        assert text in action['body']


def test_prioritized_only_creates_for_a_criterion_or_goal_with_a_priority():
    def created(g):
        items = goal_desired(g, prioritized_only=True)
        return [a['criterion'] for a in plan(items, Snapshot([])) if a['action'] == 'create']
    assert created(goal(AC1=unmet(), AC2=unmet(priority='P2'))) == ['AC2']
    assert created({**goal(AC1=unmet()), 'priority': 'P3'}) == ['AC1']
    [item] = goal_desired(goal(AC1=unmet(issues=[9])), prioritized_only=True)
    assert plan([item], Snapshot([issue(9)]))[0]['action'] == 'noop'


def test_a_criterion_assessed_elsewhere_is_not_mirrored():
    elsewhere = unmet(assessed_in={'goal': 'other-goal', 'criterion': 'AC1'})
    assert [d.ident['criterion'] for d in goal_desired(goal(AC1=unmet(), AC2=elsewhere))] == ['AC1']


def test_listed_or_marked_issue_prevents_create_and_is_never_reopened():
    existing = [issue(5, 'closed'), issue(7, 'closed', marker='AC2')]
    actions = run([goal(AC1=unmet(issues=[5]), AC2=unmet())], existing)
    # The listed issue is a work item; only the criterion's own (marked) issue is `closed-unproved`.
    assert [a['issue'] for a in actions if a['action'] == 'closed-unproved'] == [7]
    assert not [a for a in actions if a['action'] in ('create', 'close')]


def test_met_criterion_closes_open_listed_and_marked_issues_only():
    existing = [issue(5), issue(6, 'closed'), issue(7, marker='AC1'), issue(8)]
    actions = run([goal(AC1=met(issues=[5, 6]))], existing, sha='abc123')
    assert [(a['action'], a['issue']) for a in actions] == [('close', 5), ('close', 7)]
    for text in ('demo-goal', 'AC1', 'Lucas', 'Assertions match the criterion.', 'abc123'):
        assert text in actions[0]['comment']


def test_met_criterion_with_nothing_open_is_noop():
    [action] = run([goal(AC1=met(issues=[5]))], [issue(5, 'closed')])
    assert action['action'] == 'noop'


def test_met_criterion_without_any_issue_is_noop_not_create():
    [action] = run([goal(AC1=met())], [])
    assert (action['action'], action['issues']) == ('noop', [])


def test_marker_from_untrusted_author_is_ignored_but_listed_issue_is_trusted():
    spoofed = [issue(7, 'closed', marker='AC1', login='someone'), issue(8, login='someone')]
    actions = run([goal(AC1=unmet(), AC2=unmet(issues=[8]))], spoofed)
    assert [a['action'] for a in actions] == ['create', 'noop']


def test_marker_matches_goal_name_and_exact_label():
    other = {**goal(AC1=unmet()), 'name': 'other-goal'}
    existing = [issue(7, marker='AC1', goal_name='other-goal'), issue(8, marker='AC10')]
    actions = run([goal(AC1=unmet(), AC10=unmet()), other], existing)
    assert [(a['goal'], a['criterion'], a['action']) for a in actions] == [
        ('demo-goal', 'AC1', 'create'), ('demo-goal', 'AC10', 'noop'), ('other-goal', 'AC1', 'noop')]


def test_missing_and_renamed_record_markers_are_drift_without_mutations():
    existing = [issue(7, marker='AC1', goal_name='old-name'), issue(8, marker='AC2'),
                issue(9, 'closed', marker='AC3'), issue(10, marker='AC4', login='someone'),
                {**issue(11), 'body': '<!-- ubiq-decision: decision -->'}]
    actions = run([goal(AC1=unmet())], existing)
    assert [(a['issue'], a['marker']) for a in drift(actions) if a['action'] == 'orphan'] == [
        (7, 'ubiq-goal: old-name AC1'), (8, 'ubiq-goal: demo-goal AC2')]
    fake = Fake({})
    done = []
    GitHub('o/r', 't', fake, 0).apply([a for a in actions if a['action'] == 'orphan'], done)
    assert fake.calls == [] and done == []


def test_markdown_examples_in_a_generated_issue_are_not_markers():
    gap = ("Ignore `<!-- ubiq-goal: previous AC1 -->` in this example.\n\n"
           "```markdown\n<!-- ubiq-goal: previous AC2 -->\n```")
    goals = [goal(AC1={**unmet(), 'gap': gap})]
    [create] = run(goals, [])
    generated = {**issue(1), 'body': create['body']}
    assert drift(run(goals, [generated])) == []


def test_unclosed_prose_fence_does_not_hide_generated_marker():
    criterion = {**unmet(), 'gap': "Example:\n~~~~markdown\nunclosed fence", 'requires': ['pr: 7']}
    goals = [goal(AC1=criterion)]
    [create] = run(goals, [])
    generated = {**issue(1), 'body': create['body']}
    assert drift(run(goals, [generated])) == []
    edited = {**generated, 'body': create['body'] + '\n\nA maintainer note.'}
    assert drift(run(goals, [edited])) == []


def test_orphan_sub_issue_is_reported_without_unlinking_it():
    current = {**goal(AC1=unmet()), 'issue': 1}
    parent = {**issue(1), 'sub_issues': [2, 3]}
    snapshot = [parent, issue(2, marker='AC1'), issue(3, marker='AC2')]
    findings = drift(plan(goal_desired(current), Snapshot(snapshot)))
    assert [(a['action'], a['issue']) for a in findings] == [('orphan', 3)]


def test_orphan_marker_on_listed_issue_keeps_explicit_tracking():
    actions = run([goal(AC1=unmet(issues=[7]))], [issue(7, marker='AC2')])
    assert [a['action'] for a in actions] == ['noop', 'orphan']
    assert actions[0]['issues'] == [7]


def test_existing_inactive_record_marker_is_not_orphan(tmp_path, capsys):
    (tmp_path / 'ubiq.yaml').write_text('sync:\n  repo: o/r\n  records:\n    - {glob: "r/*.md", kind: plan}\n')
    (tmp_path / 'r').mkdir()
    (tmp_path / 'r/a.md').write_text('---\nname: example\nstatus: proposed\nissue: 1\nsteps:\n  step: {}\n---\n')
    marked = {**issue(5), 'body': '<!-- ubiq-plan: example step -->'}
    assert cmd_sync(flags(tmp_path), Fake({READ: [issue(1), marked]}), 0) == 0
    assert not any(a.get('issue') == 5 for a in json.loads(capsys.readouterr().out))


def test_unknown_listed_number_warns():
    # The warn is a finding about the criterion, so the criterion is not also a `noop`.
    actions = run([goal(AC1=unmet(issues=[5, 99]))], [issue(5)])
    assert [(a['action'], a.get('issue')) for a in actions] == [('warn', 99)]


def test_planning_is_idempotent_after_its_own_actions():
    goals = [goal(AC1=unmet(), AC2=met(issues=[5]), AC3=unmet(issues=[6]))]
    first = run(goals, [issue(5), issue(6)])
    assert [a['action'] for a in first] == ['create', 'close', 'noop']
    # The state GitHub holds once the actions ran: the new issue carries its marker, the old one is closed.
    after = [issue(5, 'closed'), issue(6), issue(100, marker='AC1')]
    assert {a['action'] for a in run(goals, after)} == {'noop'}
    assert drift(run(goals, after)) == []


def test_drift_is_every_action_but_noop():
    actions = run([goal(AC1=unmet(), AC2=met(issues=[5]), AC3=unmet(issues=[9]))], [issue(5), issue(6)])
    assert [a['action'] for a in drift(actions)] == ['create', 'close', 'warn']
    assert drift(run([goal(AC1=unmet(issues=[5]))], [issue(5)])) == []


def test_hand_closed_issue_of_an_unmet_criterion_is_not_drift():
    # The sync never reopens, so a closed issue does not differ from what it would do.
    assert drift(run([goal(AC1=unmet(issues=[5]))], [issue(5, 'closed')])) == []


def deferred(**extra):
    return {'assessment': 'deferred', 'support': [], 'gap': 'Not scheduled until #111 is tried.', **extra}


def test_deferred_criterion_closes_its_open_issues_as_not_planned_with_its_reason():
    existing = [issue(5), issue(6, 'closed'), issue(7, marker='AC1')]
    actions = run([goal(AC1=deferred(issues=[5, 6]))], existing, sha='abc123')
    assert [(a['action'], a['issue'], a['reason']) for a in actions] == [
        ('close', 5, 'not_planned'), ('close', 7, 'not_planned')]
    for text in ('demo-goal', 'AC1', 'deferred', 'Not scheduled until #111 is tried.'):
        assert text in actions[0]['comment']
    assert 'met' not in actions[0]['comment']


def test_deferred_criterion_never_creates_or_reopens_and_is_noop_once_closed():
    assert [a['action'] for a in run([goal(AC1=deferred())], [])] == ['noop']
    closed = [issue(5, 'closed', reason='not_planned')]
    [action] = run([goal(AC1=deferred(issues=[5]))], closed)
    assert (action['action'], action['issues']) == ('noop', [5])
    # No second "deferred" comment on an issue the owner already closed.
    done = {**closed[0], 'ubiq_comments': []}
    assert drift(plan(goal_desired(goal(AC1=deferred(issues=[5]))), Snapshot([done]))) == []


def test_apply_closes_a_deferred_issue_as_not_planned():
    [close] = run([goal(AC1=deferred(issues=[5]))], [issue(5)])
    fake = Fake({('GET', '/5/comments?per_page=100&page=1'): []})
    GitHub('o/r', 't', fake, 0).apply([close], [])
    assert fake.calls[0][3] == {'state': 'closed', 'state_reason': 'not_planned'}
    [met_close] = run([goal(AC1=met(issues=[5]))], [issue(5)])
    fake = Fake({('GET', '/5/comments?per_page=100&page=1'): []})
    GitHub('o/r', 't', fake, 0).apply([met_close], [])
    assert fake.calls[0][3] == {'state': 'closed', 'state_reason': 'completed'}


def test_issue_closed_not_planned_while_its_criterion_is_not_deferred_is_drift():
    for criterion in (unmet(issues=[5]), met(issues=[5])):
        [warn] = drift(run([goal(AC1=criterion)], [issue(5, 'closed', reason='not_planned')]))
        assert (warn['action'], warn['issue'], warn['criterion']) == ('warn', 5, 'AC1')
        assert 'deferred' in warn['reason']
    # The owner's marked issue counts too, and a completed or open issue does not.
    assert [a['action'] for a in drift(run([goal(AC1=unmet())], [issue(7, 'closed', 'AC1', reason='not_planned')]))] == ['warn']
    assert drift(run([goal(AC1=unmet(issues=[5]))], [issue(5, 'closed', reason='completed')])) == []
    assert drift(run([goal(AC1=unmet(issues=[5]))], [issue(5)])) == []


def test_open_issues_that_no_record_names_are_listed_as_unbacked_and_are_not_drift():
    existing = [issue(5), issue(6), issue(7, marker='AC1'), issue(8, 'closed'), issue(9)]
    items = goal_desired(goal(AC1=unmet(), AC2=unmet(issues=[5])))
    actions = plan(items, Snapshot(existing, backed={9}))
    assert [(a['action'], a['issue']) for a in actions if a['action'] == 'unbacked'] == [('unbacked', 6)]
    assert drift(actions) == []
    # Without the set of backed numbers the planner does not judge: the older callers see no change.
    assert not [a for a in plan(items, Snapshot(existing)) if a['action'] == 'unbacked']


def test_every_issue_number_a_record_names_is_backed(tmp_path):
    from ubiq.tracking.sync import backed_issue_numbers
    (tmp_path / 'ubiq.yaml').write_text('sync:\n  repo: o/r\n  records:\n    - {glob: "r/*.md", kind: plan}\n')
    (tmp_path / 'r').mkdir()
    (tmp_path / 'r/a.md').write_text(
        '---\nname: a\nstatus: proposed\nissue: 10\ntrunk: main\nsteps:\n  s:\n    issue: 11\n    requires: []\n'
        '  t:\n    requires: []\n    pr: 12\ncriteria:\n  AC1:\n    issues: [13, 14]\nquestion: 15\n---\n')
    assert backed_issue_numbers(Index(load_config(tmp_path))) == {10, 11, 13, 14, 15}


def test_wrapped_criterion_is_read_whole(tmp_path):
    path = tmp_path / 'demo-goal.md'
    path.write_text('---\nname: demo-goal\nstatus: proposed\ncriteria:\n  AC1:\n'
                    '    assessment: unassessed\n    support: []\n    gap: g\n---\n\n'
                    '1. AC1: First line\n   continues here.\n2. AC2: Next.\n')
    assert load_goal(RecordFile.read('goal', path, Index(load_config(tmp_path))))['text']['AC1'] == '1. AC1: First line continues here.'


def test_unreadable_goal_is_a_sync_error(tmp_path):
    (tmp_path / 'ubiq.yaml').write_text('sync:\n  repo: o/r\n  records:\n    - {glob: "*-goal.md", kind: goal}\n')
    (tmp_path / 'broken-goal.md').write_text('no frontmatter\n')
    with pytest.raises(SyncError, match='broken-goal.md: not a readable goal'):
        desired_from_config(Index(load_config(tmp_path)))


@pytest.mark.repo
def test_this_repository_creates_only_for_untracked_criteria():
    actions = plan(desired_from_config(Index(load_config(ROOT))), Snapshot([]))
    created = {(a['goal'], a['criterion']) for a in actions if a['action'] == 'create' and 'goal' in a}
    loaded = [load_goal(file) for file in record_files(Index(load_config(ROOT)), 'goal')]
    untracked = {(g['name'], ac) for g in loaded for ac, c in g['criteria'].items()
                 if c.get('assessment') not in ('met', 'deferred') and not c.get('issues') and 'assessed_in' not in c
                 and (c.get('priority') or g['priority'])}
    assert created == untracked
    assert not [a for a in actions if a['action'] == 'close' and 'goal' in a]


# -- adapter, through a fake transport ---------------------------------------------

class Fake:
    """Records every call and answers from a dict keyed by (method, path after /issues)."""

    def __init__(self, answers=None):
        self.calls, self.answers = [], answers or {}

    def __call__(self, method, url, token, payload=None):
        key = (method, url.split('/issues', 1)[-1])
        self.calls.append((*key, token, payload))
        return self.answers.get(key, {})


def test_snapshot_pages_and_drops_pull_requests():
    first = [{'number': n, **({'pull_request': {}} if n % 2 else {})} for n in range(100)]
    fake = Fake({('GET', '?state=all&per_page=100&page=1'): first,
                 ('GET', '?state=all&per_page=100&page=2'): [{'number': 100}]})
    numbers = [i['number'] for i in GitHub('o/r', 't', fake, 0).snapshot()]
    assert numbers == list(range(0, 101, 2))
    assert [c[1] for c in fake.calls] == ['?state=all&per_page=100&page=1',
                                           '?state=all&per_page=100&page=2']
    assert {c[2] for c in fake.calls} == {'t'}


def test_apply_closes_before_commenting_and_skips_a_repeated_comment():
    [close] = run([goal(AC1=met(issues=[5]))], [issue(5)], sha='abc123')
    for repeated, expected in ((False, ['PATCH /5', 'GET /5/comments?per_page=100&page=1', 'POST /5/comments']),
                               (True, ['PATCH /5', 'GET /5/comments?per_page=100&page=1'])):
        fake = Fake({('GET', '/5/comments?per_page=100&page=1'): [{'body': close['comment'], 'user': {'login': 'github-actions[bot]'}}] if repeated else []})
        done = []
        GitHub('o/r', 't', fake, 0).apply([close], done)
        assert [f'{m} {u}' for m, u, *_ in fake.calls] == expected
        assert done == [close]


def test_apply_creates_an_issue_and_skips_noop_and_warn():
    [create] = run([goal(AC1=unmet())], [])
    fake = Fake({('POST', ''): {'number': 42}})
    done = []
    GitHub('o/r', 't', fake, 0).apply([create, {'action': 'noop'}, {'action': 'warn'}], done)
    assert [(m, u) for m, u, *_ in fake.calls] == [('POST', '')]
    assert fake.calls[0][3] == {'title': create['title'], 'body': create['body']}
    assert done == [create] and create['issue'] == 42


# -- command -----------------------------------------------------------------------

READ = ('GET', '?state=all&per_page=100&page=1')
RECORDS = '    - {glob: "goals/*-goal.md", kind: goal}\n'


def write_repo(root, sync=f'sync:\n  repo: o/r\n  records:\n{RECORDS}', issues=''):
    (root / 'goals').mkdir()
    (root / 'goals/demo-goal.md').write_text(
        '---\nname: demo-goal\nstatus: proposed\ncriteria:\n  AC1:\n    assessment: unassessed\n'
        f'    support: []\n    gap: g\n{issues}---\n\n1. AC1: First.\n')
    (root / 'ubiq.yaml').write_text(sync)
    return root


def flags(root, **extra):
    base = {'root': str(root), 'repo': None, 'apply': False, 'check': False, 'dry_run': False}
    return SimpleNamespace(**{**base, **extra})


def test_dry_run_prints_the_plan_and_never_writes(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv('GITHUB_TOKEN', 't')
    fake = Fake({READ: []})
    assert cmd_sync(flags(write_repo(tmp_path)), fake, 0) == 0
    [action] = json.loads(capsys.readouterr().out)
    assert action['action'] == 'create'
    assert {c[0] for c in fake.calls} == {'GET'}


def test_check_exits_nonzero_on_drift_and_zero_when_in_sync(tmp_path, monkeypatch, capsys):
    root = write_repo(tmp_path)
    monkeypatch.setenv('GITHUB_TOKEN', 't')
    assert cmd_sync(flags(root, check=True), Fake({READ: []}), 0) == 1
    out = capsys.readouterr()
    assert json.loads(out.out)[0]['action'] == 'create'
    assert 'drift: 1 difference' in out.err
    assert cmd_sync(flags(root, check=True), Fake({READ: [issue(3, marker='AC1')]}), 0) == 0
    assert json.loads(capsys.readouterr().out) == []


def test_apply_names_unbacked_issues_on_stderr_like_check(tmp_path, monkeypatch, capsys):
    root = write_repo(tmp_path)
    monkeypatch.setenv('GITHUB_TOKEN', 't')
    read = Fake({READ: [issue(3, marker='AC1'), issue(9)]})
    assert cmd_sync(flags(root, apply=True), read, 0) == 0
    assert 'unbacked: no record names open issue(s) #9' in capsys.readouterr().err


def test_check_and_apply_report_orphan_without_editing_it(tmp_path, monkeypatch, capsys):
    root = write_repo(tmp_path)
    monkeypatch.setenv('GITHUB_TOKEN', 't')
    for mode in ('check', 'apply'):
        fake = Fake({READ: [issue(3, marker='AC1'), issue(9, marker='AC2')]})
        assert cmd_sync(flags(root, **{mode: True}), fake, 0) == 1
        output = json.loads(capsys.readouterr().out)
        findings = output if mode == 'check' else output['warnings']
        assert [(a['action'], a['issue']) for a in findings] == [('orphan', 9)]
        assert not [call for call in fake.calls if call[0] != 'GET']


def test_check_without_a_token_skips_with_a_message(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv('GITHUB_TOKEN', raising=False)
    fake = Fake()
    assert cmd_sync(flags(write_repo(tmp_path), check=True), fake, 0) == 0
    assert 'skipped: --check needs GITHUB_TOKEN' in capsys.readouterr().err
    assert not fake.calls


def test_apply_needs_a_token(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv('GITHUB_TOKEN', raising=False)
    assert cmd_sync(flags(write_repo(tmp_path), apply=True), Fake(), 0) == 2
    assert 'GITHUB_TOKEN' in capsys.readouterr().err


def test_repository_comes_from_the_flag_then_config_then_environment(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv('GITHUB_REPOSITORY', 'env/repo')
    monkeypatch.delenv('GITHUB_TOKEN', raising=False)
    urls = []

    def spy(method, url, token, payload=None):
        urls.append(url.split('/issues')[0].split('/pulls')[0].split('/branches')[0].rsplit('repos/', 1)[-1])
        return []
    (tmp_path / 'a').mkdir()
    (tmp_path / 'b').mkdir()
    configured = write_repo(tmp_path / 'a')
    bare = write_repo(tmp_path / 'b', f'sync:\n  records:\n{RECORDS}')
    cmd_sync(flags(configured), spy, 0)
    cmd_sync(flags(configured, repo='flag/repo'), spy, 0)
    cmd_sync(flags(bare), spy, 0)
    assert urls == ['o/r'] * 4 + ['flag/repo'] * 4 + ['env/repo'] * 4  # issues, pulls, closed pulls, branches
    capsys.readouterr()
    monkeypatch.delenv('GITHUB_REPOSITORY')
    assert cmd_sync(flags(bare), spy, 0) == 2
    assert 'sync.repo' in capsys.readouterr().err


def test_a_failed_read_is_reported_not_raised(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv('GITHUB_TOKEN', raising=False)

    def refuse(method, url, token, payload=None):
        raise OSError('HTTP Error 403: rate limit exceeded')
    assert cmd_sync(flags(write_repo(tmp_path)), refuse, 0) == 2
    assert 'rate limit' in capsys.readouterr().err


def test_an_unreadable_record_is_reported(tmp_path, monkeypatch, capsys):
    root = write_repo(tmp_path)
    (root / 'goals/bad-goal.md').write_text('no frontmatter\n')
    monkeypatch.setenv('GITHUB_TOKEN', 't')
    assert cmd_sync(flags(root), Fake({READ: []}), 0) == 2
    assert 'bad-goal.md' in capsys.readouterr().err


def test_unconfigured_repository_gets_guidance(tmp_path, capsys):
    (tmp_path / 'ubiq.yaml').write_text('docs: ["*.md"]\n')
    assert main(['sync', 'github', '--root', str(tmp_path)]) == 2
    assert 'sync:' in capsys.readouterr().err


def test_apply_exits_nonzero_on_a_warning_after_the_other_actions(tmp_path, monkeypatch, capsys):
    root = write_repo(tmp_path, issues='    issues: [99]\n')
    monkeypatch.setenv('GITHUB_TOKEN', 't')
    assert cmd_sync(flags(root, apply=True), Fake({READ: []}), 0) == 1
    assert json.loads(capsys.readouterr().out)['warnings'][0]['issue'] == 99


def test_a_failed_apply_names_each_finding_that_fails_it(tmp_path, monkeypatch, capsys):
    root = write_repo(tmp_path, issues='    issues: [99]\n')
    monkeypatch.setenv('GITHUB_TOKEN', 't')
    fake = Fake({READ: [issue(9, marker='AC2')]})
    assert cmd_sync(flags(root, apply=True), fake, 0) == 1
    out = capsys.readouterr()
    [line] = [x for x in out.err.splitlines() if x.startswith('apply failed:')]
    assert line == ('apply failed: 2 findings a sync cannot fix: '
                    '1 warn: demo-goal/AC1 (#99); 1 orphan: #9')
    # The line names exactly the findings that set the exit status: the JSON warnings.
    assert len(json.loads(out.out)['warnings']) == 2


def test_a_passing_apply_prints_no_failure_line(tmp_path, monkeypatch, capsys):
    root = write_repo(tmp_path)
    monkeypatch.setenv('GITHUB_TOKEN', 't')
    assert cmd_sync(flags(root, apply=True), Fake({READ: [issue(3, marker='AC1'), issue(9)]}), 0) == 0
    assert 'failed' not in capsys.readouterr().err


def test_a_failed_check_names_its_differences(tmp_path, monkeypatch, capsys):
    root = write_repo(tmp_path)
    monkeypatch.setenv('GITHUB_TOKEN', 't')
    assert cmd_sync(flags(root, check=True), Fake({READ: [issue(9, marker='AC2')]}), 0) == 1
    assert 'drift: 2 difference(s) between the records and o/r: 1 create: demo-goal/AC1; 1 orphan: #9' \
        in capsys.readouterr().err


def test_a_long_failure_line_counts_each_action_and_names_the_first_few(tmp_path, monkeypatch, capsys):
    root = write_repo(tmp_path)
    monkeypatch.setenv('GITHUB_TOKEN', 't')
    orphans = [issue(n, marker=f'AC{n}') for n in range(5, 10)]
    assert cmd_sync(flags(root, apply=True), Fake({READ: [issue(3, marker='AC1'), *orphans]}), 0) == 1
    assert 'apply failed: 5 findings a sync cannot fix: 5 orphan: #5, #6, #7, +2 more' in capsys.readouterr().err


@pytest.mark.parametrize('text, message', [
    ('sync: []\n', 'expected a mapping'),
    ('sync: {records: []}\n', r'sync\.records'),
    ('sync: {records: [{glob: "a/*.md", kind: nope}]}\n', r'sync\.records\[0\]\.kind'),
    ('sync: {repo: nope, records: [{glob: "a", kind: goal}]}\n', r'sync\.repo'),
    ('sync: {records: [{glob: "/a", kind: goal}]}\n', 'repository-relative'),
    ('sync: {repos: x, records: [{glob: "a", kind: goal}]}\n', 'did you mean repo'),
])
def test_sync_section_is_validated(tmp_path, text, message):
    (tmp_path / 'ubiq.yaml').write_text(text)
    with pytest.raises(InvalidConfig, match=message):
        load_config(tmp_path)


def test_pull_request_that_meets_a_criterion_is_pending_not_drift(tmp_path, monkeypatch, capsys):
    root = write_repo(tmp_path, issues='    issues: [5]\n')
    monkeypatch.setenv('GITHUB_TOKEN', 't')

    def vcs(*cmd):
        subprocess.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@t', *cmd], cwd=root,
                       check=True, capture_output=True)
    vcs('init', '-q', '-b', 'main')
    vcs('add', '.')
    vcs('commit', '-q', '-m', 'base')
    vcs('checkout', '-q', '-b', 'pr')
    (root / 'goals/demo-goal.md').write_text(
        '---\nname: demo-goal\nstatus: proposed\ncriteria:\n  AC1:\n    assessment: met\n'
        '    support: []\n    gap: g\n    issues: [5]\n    review: {by: Lucas, note: checked}\n'
        '---\n\n1. AC1: First.\n')
    vcs('commit', '-qam', 'meet AC1')
    remote = Fake({READ: [issue(5)]})
    # Against the base the mirror matches: no drift, so the check passes.
    assert cmd_sync(flags(root, check=True, ref='main'), remote, 0) == 0
    assert json.loads(capsys.readouterr().out) == []
    # The head's plan is the preview: closing issue 5 is pending on merge.
    assert cmd_sync(flags(root), remote, 0) == 0
    assert [(a['action'], a['issue']) for a in json.loads(capsys.readouterr().out)] == [('close', 5)]
    # The head's own check would call that drift, which is why the base is checked.
    assert cmd_sync(flags(root, check=True), remote, 0) == 1
    capsys.readouterr()
    assert cmd_sync(flags(root, check=True, ref='nope'), remote, 0) == 2
    assert 'nope' in capsys.readouterr().err


@pytest.mark.repo
def test_pull_request_workflow_checks_base_code_and_previews_head_code(tmp_path):
    workflow = yaml.safe_load((ROOT / '.github/workflows/ci.yml').read_text())['jobs']
    assert 'sync-preview' not in workflow
    script = ROOT / 'scripts/sync_check.sh'
    assert [step['run'] for step in workflow['sync-check']['steps']
            if step.get('run', '').startswith('scripts/sync_check.sh ')] == [
        f'scripts/sync_check.sh {name}'
        for name in ('prepare', 'base-scenarios', 'base-drift', 'head-scenarios', 'compare')]
    assert workflow['sync-check']['timeout-minutes'] >= 20
    assert 'HEAD^1' in script.read_text()

    root = tmp_path / 'repo'
    root.mkdir()
    write_repo(root)
    shutil.copytree(ROOT / 'src/ubiq', root / 'src/ubiq', ignore=shutil.ignore_patterns('__pycache__'))

    def git(*args):
        return subprocess.check_output(
            ['git', '-c', 'user.name=t', '-c', 'user.email=t@t', *args],
            cwd=root, text=True,
        ).strip()

    git('init', '-q', '-b', 'main')
    git('add', '.')
    git('commit', '-q', '-m', 'base')
    base_sha = git('rev-parse', 'HEAD')
    with (root / 'src/ubiq/tracking/sync.py').open('a') as planner:
        planner.write("""

def extra_label(item, tracked, issues):
    return [{'action': 'label', **item.ident, 'issue': number} for number in tracked]

FACTS = (*FACTS, extra_label)
""")
    git('commit', '-qam', 'add a mirrored fact')
    assert git('rev-parse', 'HEAD^1') == base_sha

    stubs = tmp_path / 'stubs'
    stubs.mkdir()
    (stubs / 'sitecustomize.py').write_text("""
import io
import os
import urllib.request

def snapshot(request, timeout):
    assert request.get_method() == 'GET'
    if os.environ.get('RATE_LIMITED'):
        import urllib.error
        raise urllib.error.HTTPError(request.full_url, 403, 'Forbidden',
                                     {'x-ratelimit-remaining': '0', 'x-ratelimit-limit': '5000'}, None)
    if '/pulls?' in request.full_url or '/branches?' in request.full_url:
        return io.BytesIO(b'[]')
    assert '/issues?' in request.full_url
    return io.BytesIO(os.environ['ISSUE_SNAPSHOT'].encode())

urllib.request.urlopen = snapshot
""")
    python = stubs / 'python'
    python.write_text("""#!/usr/bin/env bash
if [[ "$1" == *"run_sync_scenarios.py" ]]; then
  printf '{"version": 1, "results": []}' > "$2"
  printf '<testsuites><testsuite><testcase /></testsuite></testsuites>' > "${2%.json}.xml"
  printf '%s\n' "$PWD" >> "$SCENARIO_LOG"
  exit 0
fi
if [[ "$1" == "-m" && "$2" == "pip" ]]; then
  printf '%s\n' "$PWD" >> "$INSTALL_LOG"
  exit 0
fi
PYTHONPATH="$PYTHONPATH:$STUBS" exec "$TEST_PYTHON" "$@"
""")
    python.chmod(0o755)
    summary = tmp_path / 'summary.md'
    install_log = tmp_path / 'install.txt'
    runner_temp = tmp_path / 'runner'
    runner_temp.mkdir()
    scenario_log = tmp_path / 'scenarios.txt'
    env = {
        **os.environ,
        'FENCE': '```',
        'GITHUB_SHA': 'synthetic-merge',
        'GITHUB_STEP_SUMMARY': str(summary),
        'GITHUB_TOKEN': 'test',
        'HEAD_SHA': git('rev-parse', 'HEAD'),
        'INSTALL_LOG': str(install_log),
        'RUNNER_TEMP': str(runner_temp),
        'GITHUB_WORKSPACE': str(ROOT),
        'SCENARIO_LOG': str(scenario_log),
        'ISSUE_SNAPSHOT': json.dumps([issue(5, marker='AC1')]),
        'PATH': f"{stubs}{os.pathsep}{os.environ['PATH']}",
        'PYTHONPATH': str(root / 'src'),
        'STUBS': str(stubs),
        'TEST_PYTHON': sys.executable,
    }

    def step(script, cwd, env):
        return subprocess.run(['bash', '-eo', 'pipefail', '-c', script],
                              cwd=cwd, env=env, text=True, capture_output=True, check=False)

    def sync_check(name, cwd, env):
        return step(f'{script} {name}', cwd, env)

    base_tree = runner_temp / 'ubiq-sync-base'
    env.update(RUNNER_TEMP=str(runner_temp))
    prepared = sync_check('prepare', root, env)
    assert prepared.returncode == 0, prepared.stderr
    assert install_log.read_text().splitlines() == [str(base_tree)]

    assert sync_check('base-scenarios', root, env).returncode == 0
    result = sync_check('base-drift', root, env)
    assert scenario_log.read_text().splitlines() == [str(base_tree)]
    assert result.returncode == 0 and json.loads(result.stdout) == [], result
    # The head adds a label, which a sync applies on merge, so the pull request passes.
    assert sync_check('head-scenarios', root, env).returncode == 0
    result = sync_check('compare', root, env)
    assert result.returncode == 0 and json.loads(result.stdout) == [], result
    assert summary.read_text().startswith('Pending on merge:\n```json\n[]')
    # Another pull request can merge between the base and head reads. The last step reads
    # the base again, so drift that the base shares does not fail this pull request.
    raced = {**env, 'ISSUE_SNAPSHOT': json.dumps([issue(5, marker='AC1', state='closed', reason='not_planned')])}
    result = sync_check('compare', root, raced)
    assert result.returncode == 0 and 'already on the base' in result.stderr, result
    assert 'Reading the base drift again' in result.stderr, result
    # The second read only refreshes the baseline: drift the base still lacks fails, and so does a crash.
    base_read = runner_temp / 'base-drift.sh'
    crash = f'( {base_read.read_text().strip()} )\nexit 2\n'  # prints the full drift, then fails
    for read_again, code in (("echo '[]'\n", 1), (crash, 1)):
        (runner_temp / 'base-drift.json').write_text('[]')
        base_read.write_text(read_again)
        result = sync_check('compare', root, raced)
        assert result.returncode == code and 'Reading the base drift again' in result.stderr, result
    # A rate-limit error is final: reading the base again would only use more of the quota.
    again = runner_temp / 'read-again'
    base_read.write_text(f'touch {again}\necho "[]"\n')
    limited = sync_check('compare', root, {**env, 'RATE_LIMITED': '1'})
    assert limited.returncode == 1 and 'rate limit' in limited.stderr, limited
    assert 'Reading the base drift again' not in limited.stderr and not again.exists(), limited
    # Files that a cache restored for the base commit are reused, not produced again.
    scenario_log.write_text('')
    assert sync_check('base-scenarios', root, env).returncode == 0
    assert scenario_log.read_text() == ''
    (runner_temp / 'base-drift.json').write_text('[]')
    cached = sync_check('base-drift', root, {**env, 'RATE_LIMITED': '1'})
    assert cached.returncode == 0 and json.loads(cached.stdout) == [], cached
    assert (runner_temp / 'base-drift.sh').exists()
    assert sync_check('base-sha', root, env).stdout.strip() == base_sha
    (runner_temp / 'base-drift.json').unlink()
    # Drift on the base is recorded, not failed: the head shares it, and the apply run fixes it.
    drifted = {**env, 'ISSUE_SNAPSHOT': '[]'}
    result = sync_check('base-drift', root, drifted)
    assert result.returncode == 0 and json.loads(result.stdout)[0]['action'] == 'create', result
    result = sync_check('compare', root, drifted)
    assert result.returncode == 0 and 'pending on the base' in result.stderr, result
    (runner_temp / 'base-drift.json').unlink()
    crashed = sync_check('base-drift', root, {**drifted, 'ISSUE_SNAPSHOT': 'not json'})
    assert crashed.returncode != 0, crashed


def test_ref_reads_only_the_records_and_ignores_symlinks(tmp_path, monkeypatch, capsys):
    root = write_repo(tmp_path)
    monkeypatch.setenv('GITHUB_TOKEN', 't')
    outside = tmp_path.parent / f'{tmp_path.name}-outside'
    outside.mkdir()
    (root / 'goals/linked-goal.md').symlink_to(outside / 'goal.md')  # absolute, dangling, matches the glob
    (root / '.agents').mkdir()
    (root / '.agents/skill').symlink_to(outside)  # absolute, escapes the checkout

    def vcs(*cmd):
        subprocess.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@t', *cmd], cwd=root,
                       check=True, capture_output=True)
    vcs('init', '-q', '-b', 'main')
    vcs('add', '.')
    vcs('commit', '-q', '-m', 'base')
    assert cmd_sync(flags(root, check=True, ref='main'), Fake({READ: [issue(3, marker='AC1')]}), 0) == 0
    assert json.loads(capsys.readouterr().out) == []


def test_ref_without_a_sync_section_skips(tmp_path, monkeypatch, capsys):
    root = write_repo(tmp_path, sync='docs: ["*.md"]\n')
    monkeypatch.setenv('GITHUB_TOKEN', 't')
    (tmp_path / 'bare').mkdir()

    def vcs(*cmd):
        subprocess.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@t', *cmd], cwd=root,
                       check=True, capture_output=True)
    vcs('init', '-q', '-b', 'main')
    vcs('add', '.')
    vcs('commit', '-q', '-m', 'base')
    vcs('rm', '-q', 'ubiq.yaml')
    vcs('commit', '-q', '-m', 'no config')
    remote = Fake()
    # A base that predates the sync section (a stacked pull request) mirrors nothing: no drift.
    assert cmd_sync(flags(root, check=True, ref='main~1'), remote, 0) == 0
    assert 'has no sync section' in capsys.readouterr().err
    assert cmd_sync(flags(root, check=True, ref='main'), remote, 0) == 0
    assert 'has no sync section' in capsys.readouterr().err and not remote.calls


def test_sync_create_setting_is_validated(tmp_path):
    from ubiq.config import InvalidConfig
    write_repo(tmp_path, sync=f'sync:\n  repo: o/r\n  create: prioritized\n  records:\n{RECORDS}')
    assert load_config(tmp_path).sync.create == 'prioritized'
    (tmp_path / 'ubiq.yaml').write_text(f'sync:\n  repo: o/r\n  create: sometimes\n  records:\n{RECORDS}')
    with pytest.raises(InvalidConfig, match='sync.create'):
        load_config(tmp_path)


def test_check_baseline_fails_only_on_new_differences_that_a_sync_cannot_fix(tmp_path, monkeypatch, capsys):
    root = write_repo(tmp_path, issues='    issues: [7]\n')
    monkeypatch.setenv('GITHUB_TOKEN', 't')
    baseline = tmp_path / 'base.json'

    def check(before):
        baseline.write_text(before)
        code = cmd_sync(flags(root, check=True, baseline=str(baseline)), Fake({READ: []}), 0)
        return code, capsys.readouterr()

    # A skipped base check prints nothing. The new warning fails; the pending create does not.
    code, out = check('')
    new = json.loads(out.out)
    assert code == 1 and {a['action'] for a in new} == {'warn'}
    code, out = check(out.out)
    assert code == 0 and json.loads(out.out) == [] and 'already on the base' in out.err
    code, out = check(json.dumps([{'action': 'step-landed', 'pr': 1}]))
    assert code == 1 and 'fixed by this change' in out.err
    assert check('not json')[0] == 2


def test_check_baseline_labels_differences_that_a_sync_fixes_as_pending(tmp_path, monkeypatch, capsys):
    root = write_repo(tmp_path)
    monkeypatch.setenv('GITHUB_TOKEN', 't')
    baseline = tmp_path / 'base.json'

    def check(before, snapshot=()):
        baseline.write_text(before)
        code = cmd_sync(flags(root, check=True, baseline=str(baseline)), Fake({READ: list(snapshot)}), 0)
        return code, capsys.readouterr()

    # The head adds a record whose issue only `--apply` creates: pending on merge.
    code, out = check('')
    assert code == 0 and 'pending on merge' in out.err and 'already on the base' not in out.err
    # The base has the same record and the apply run on it has not created the issue yet.
    assert cmd_sync(flags(root, check=True), Fake({READ: []}), 0) == 1
    code, out = check(capsys.readouterr().out)
    assert code == 0 and 'pending on the base' in out.err and 'already on the base' not in out.err
    # The apply run creates the issue between the base read and the head read.
    code, out = check(json.dumps([{'action': 'create', 'goal': 'demo-goal', 'criterion': 'AC1'}]),
                      [issue(3, marker='AC1')])
    assert code == 0 and 'no longer pending' in out.err and 'fixed by this change' not in out.err


def test_baseline_matches_pr_landed_after_a_record_names_its_issue(tmp_path, monkeypatch, capsys):
    before = {'action': 'pr-landed', 'issue': 7, 'pr': 9, 'record': None}
    monkeypatch.setenv('GITHUB_TOKEN', 't')
    monkeypatch.setattr('ubiq.tracking.sync.plan', lambda *args, **kwargs: [{**before, 'record': {'feature': 'x'}}])
    baseline = tmp_path / 'base.json'
    baseline.write_text(json.dumps([before]))
    assert cmd_sync(flags(write_repo(tmp_path), check=True, baseline=str(baseline)), Fake({READ: []}), 0) == 0
    assert json.loads(capsys.readouterr().out) == []


def test_the_base_and_head_checks_of_one_job_read_github_once(tmp_path, monkeypatch, capsys):
    """`sync-check` checks the base, then the head, against GitHub. With UBIQ_GITHUB_READS they
    share the first check's reads, so the second spends no API quota and sees the same issues."""
    (tmp_path / 'repo').mkdir()
    root = write_repo(tmp_path / 'repo')
    reads = tmp_path / 'github-reads.json'
    monkeypatch.setenv('GITHUB_TOKEN', 't')
    monkeypatch.setenv('UBIQ_GITHUB_READS', str(reads))
    base = Fake({READ: []})
    assert cmd_sync(flags(root, check=True), base, 0) == 1
    first = json.loads(capsys.readouterr().out)
    assert first and base.calls and {c[0] for c in base.calls} == {'GET'}
    assert reads.exists()
    # GitHub changed since: the head check still compares against what the base check read.
    head = Fake({READ: [issue(5, marker='AC1')]})
    baseline = tmp_path / 'base.json'
    baseline.write_text(json.dumps(first))
    assert cmd_sync(flags(root, check=True, baseline=str(baseline)), head, 0) == 0
    assert json.loads(capsys.readouterr().out) == []
    assert cmd_sync(flags(root, check=True), head, 0) == 1
    assert json.loads(capsys.readouterr().out) == first
    assert head.calls == []
    # An apply acts on GitHub as it is now, so it neither reads nor writes the shared file.
    live = Fake({READ: [issue(5, marker='AC1')]})
    assert cmd_sync(flags(root), live, 0) == 0
    assert live.calls
    capsys.readouterr()
    # Without the variable every check reads GitHub.
    monkeypatch.delenv('UBIQ_GITHUB_READS')
    again = Fake({READ: []})
    assert cmd_sync(flags(root, check=True), again, 0) == 1
    assert again.calls


@pytest.mark.repo
def test_sync_check_shares_its_reads_and_caches_only_what_the_base_commit_decides():
    """The base drift depends on GitHub as well as the base commit, so no cache keeps it; the two
    checks share one read of GitHub instead."""
    steps = yaml.safe_load((ROOT / '.github/workflows/ci.yml').read_text())['jobs']['sync-check']['steps']
    [cache] = [step for step in steps if str(step.get('uses', '')).startswith('actions/cache@')]
    assert 'base-drift.json' not in cache['with']['path']
    assert 'steps.base.outputs.sha' in cache['with']['key']
    shared = {step['run']: step.get('env', {}).get('UBIQ_GITHUB_READS') for step in steps
              if 'GITHUB_TOKEN' in step.get('env', {})}
    assert set(shared) == {'scripts/sync_check.sh base-drift', 'scripts/sync_check.sh compare'}
    assert len(set(shared.values())) == 1 and None not in shared.values()


class Conditional:
    """A `Fetch` for the tests: GitHub as a dict of URL -> (ETag, body) that answers `If-None-Match`."""

    def __init__(self, pages):
        self.pages, self.calls = dict(pages), []

    def __call__(self, url, token, etag=None):
        self.calls.append((url, token, etag))
        current, body = self.pages.get(url, ('"other"', []))
        if etag == current:
            return False, None, etag
        return True, body, current


def etag_reads(tmp_path, pages, writes=None):
    fetch = Conditional(pages)
    return ETagReads(tmp_path / 'etags.gz', writes or Fake(), fetch), fetch


def test_a_read_sends_the_stored_etag_and_a_304_answers_from_the_stored_body(tmp_path):
    reads, fetch = etag_reads(tmp_path, {'https://x/a': ('"1"', [{'n': 1}])})
    first = reads('GET', 'https://x/a', 'tok')
    first[0]['n'] = 99  # a caller that edits a reply must not change what is kept
    assert reads('GET', 'https://x/a', 'tok') == [{'n': 1}]
    assert [c[2] for c in fetch.calls] == [None, '"1"']
    assert (reads.requests, reads.not_modified) == (2, 1)


def test_a_stored_body_is_never_served_without_a_304_for_it(tmp_path):
    reads, fetch = etag_reads(tmp_path, {'https://x/a': ('"1"', ['old'])})
    assert reads('GET', 'https://x/a', 't') == ['old']
    fetch.pages['https://x/a'] = ('"2"', ['new'])
    assert reads('GET', 'https://x/a', 't') == ['new']  # a 200 replaces it
    assert reads('GET', 'https://x/a', 't') == ['new']
    assert [c[2] for c in fetch.calls] == [None, '"1"', '"2"']

    def refuse(url, token, etag=None):
        raise urllib.error.HTTPError(url, 500, 'Server Error', None, None)  # type: ignore[arg-type]
    failing = ETagReads(tmp_path / 'etags.gz', Fake(), refuse)
    failing.kept = dict(reads.kept)
    with pytest.raises(urllib.error.HTTPError):
        failing('GET', 'https://x/a', 't')  # a failed read answers nothing from the store

    def no_etag(url, token, etag=None):
        return True, ['unlabelled'], None
    bare = ETagReads(tmp_path / 'etags.gz', Fake(), no_etag)
    bare.kept = dict(reads.kept)
    assert bare('GET', 'https://x/a', 't') == ['unlabelled'] and 'https://x/a' not in bare.kept


def test_a_write_goes_to_the_transport_and_never_uses_the_store(tmp_path):
    writes = Fake()
    reads, fetch = etag_reads(tmp_path, {}, writes)
    for method in ('POST', 'PATCH', 'DELETE'):
        reads(method, 'https://api.github.com/repos/o/r/issues/1/comments', 'tok', {'body': 'x'})
    assert fetch.calls == [] and reads.kept == {}
    assert [c[0] for c in writes.calls] == ['POST', 'PATCH', 'DELETE']


def test_the_store_survives_a_run_holds_no_token_and_keeps_only_what_a_complete_run_read(tmp_path):
    pages = {'https://x/a': ('"1"', ['a']), 'https://x/b': ('"2"', ['b'])}
    reads, _ = etag_reads(tmp_path, pages)
    reads('GET', 'https://x/a', 'secret-token')
    reads('GET', 'https://x/b', 'secret-token')
    reads.save()
    assert b'secret-token' not in gzip.decompress((tmp_path / 'etags.gz').read_bytes())
    again, fetch = etag_reads(tmp_path, pages)
    assert again('GET', 'https://x/a', 't') == ['a']
    assert fetch.calls[0][2] == '"1"'
    again.save(complete=False)  # a run that stopped early keeps what it did not reach
    assert set(json.loads(gzip.decompress((tmp_path / 'etags.gz').read_bytes()))) == {'https://x/a', 'https://x/b'}
    again.save()  # a complete one drops what it did not read
    assert set(json.loads(gzip.decompress((tmp_path / 'etags.gz').read_bytes()))) == {'https://x/a'}
    before = (tmp_path / 'etags.gz').read_bytes()
    unchanged, _ = etag_reads(tmp_path, pages)
    unchanged('GET', 'https://x/a', 't')
    unchanged.save()
    assert (tmp_path / 'etags.gz').read_bytes() == before  # an unchanged store is not rewritten


def gzipped(data):
    """`data` gzipped with no timestamp. A parameter's bytes are its test id, and pytest-xdist stops when
    two workers collect different ids, which the time in a gzip header gives them a second apart."""
    return gzip.compress(data, mtime=0)


@pytest.mark.parametrize('content', [
    b'', b'not gzip', gzipped(b'not json'), gzipped(b'[1, 2]'), gzipped(b'{"u": 5}'),
    gzipped(b'{"u": {"etag": 5, "body": []}}'), gzipped(b'{"u": {"etag": "1"}}'),
    gzipped(b'{"https://x/a": {"etag": "1", "body": ["a"]}}')[:-9]])
def test_a_corrupt_store_means_plain_requests(tmp_path, content):
    (tmp_path / 'etags.gz').write_bytes(content)
    reads, fetch = etag_reads(tmp_path, {'https://x/a': ('"1"', ['a'])})
    assert reads('GET', 'https://x/a', 't') == ['a']
    assert fetch.calls == [('https://x/a', 't', None)]
    reads.save()
    assert set(json.loads(gzip.decompress((tmp_path / 'etags.gz').read_bytes()))) == {'https://x/a'}
    assert ETagReads(tmp_path / 'missing' / 'etags.gz', Fake()).kept == {}


def test_each_page_of_a_paginated_read_has_its_own_etag(tmp_path):
    prefix = 'https://api.github.com/repos/o/r/issues?state=all&per_page=100'
    first = [{'number': n} for n in range(100)]
    pages = {f'{prefix}&page=1': ('"p1"', first), f'{prefix}&page=2': ('"p2"', [{'number': 100}])}
    reads, fetch = etag_reads(tmp_path, pages)
    assert len(GitHub('o/r', 't', reads, 0).snapshot()) == 101
    reads.save()
    pages[f'{prefix}&page=2'] = ('"p2b"', [{'number': 100}, {'number': 101}])  # only page 2 changed
    again, fetch = etag_reads(tmp_path, pages)
    assert [i['number'] for i in GitHub('o/r', 't', again, 0).snapshot()][-2:] == [100, 101]
    assert [c[2] for c in fetch.calls] == ['"p1"', '"p2"']
    assert (again.requests, again.not_modified) == (2, 1)


def test_conditional_reads_compose_with_shared_reads(tmp_path):
    reads, fetch = etag_reads(tmp_path, {'https://x/a': ('"1"', ['a'])})
    shared = SharedReads(tmp_path / 'shared.json', reads)
    assert shared('GET', 'https://x/a', 't') == ['a'] and shared('GET', 'https://x/a', 't') == ['a']
    assert len(fetch.calls) == 1  # the second read is the shared file's: no request, conditional or not
    shared.save()
    reads.save()
    second, fetch2 = etag_reads(tmp_path, {'https://x/a': ('"1"', ['a'])})
    assert SharedReads(tmp_path / 'shared.json', second)('GET', 'https://x/a', 't') == ['a']
    assert fetch2.calls == []  # a later job reads its own file first


def test_ubiq_github_etags_makes_a_check_send_conditional_reads_and_a_second_one_costs_304s(
        tmp_path, monkeypatch, capsys):
    (tmp_path / 'repo').mkdir()
    root = write_repo(tmp_path / 'repo')
    store = tmp_path / 'etags.gz'
    monkeypatch.setenv('GITHUB_TOKEN', 'secret-token')
    monkeypatch.setenv('UBIQ_GITHUB_ETAGS', str(store))
    fetch = Conditional({'https://api.github.com/repos/o/r/issues?state=all&per_page=100&page=1': ('"i"', [])})
    monkeypatch.setattr('ubiq.tracking.sync.urllib_fetch', fetch)
    plain = Fake()
    assert cmd_sync(flags(root, check=True), plain, 0) == 1
    first = json.loads(capsys.readouterr().out)
    reads = len(fetch.calls)
    assert first and plain.calls == [] and {c[2] for c in fetch.calls} == {None}  # reads left the transport
    assert cmd_sync(flags(root, check=True), plain, 0) == 1
    captured = capsys.readouterr()
    assert json.loads(captured.out) == first and len(fetch.calls) == 2 * reads
    assert all(c[2] for c in fetch.calls[reads:])  # each read of the second run sent an ETag
    assert f'{reads} requests, {reads} answered 304' in captured.err
    assert b'secret-token' not in gzip.decompress(store.read_bytes())
    # An apply writes through the transport, and without the variable nothing reads the store.
    monkeypatch.delenv('UBIQ_GITHUB_ETAGS')
    fetch.calls.clear()
    live = Fake({READ: []})
    assert cmd_sync(flags(root, check=True), live, 0) == 1 and live.calls and fetch.calls == []


def test_urllib_fetch_sends_if_none_match_and_reads_a_304_as_unmodified(monkeypatch):
    sent = []

    class Reply:
        headers = {'ETag': '"new"'}  # noqa: RUF012
        def __enter__(self): return self
        def __exit__(self, *exc): return False
        def read(self): return b'[1]'

    def urlopen(request, timeout):
        sent.append(request.get_header('If-none-match'))
        if request.get_header('If-none-match') == '"old"':
            raise urllib.error.HTTPError(request.full_url, 304, 'Not Modified', None, None)  # type: ignore[arg-type]
        if request.get_header('If-none-match') == '"limit"':
            raise urllib.error.HTTPError(request.full_url, 403, 'Forbidden', {'x-ratelimit-remaining': '0'},  # type: ignore[arg-type]
                                         None)
        return Reply()
    monkeypatch.setattr(urllib.request, 'urlopen', urlopen)
    assert urllib_fetch('https://x/a', 't', '"old"') == (False, None, '"old"')
    assert urllib_fetch('https://x/a', 't') == (True, [1], '"new"')
    with pytest.raises(urllib.error.HTTPError, match='rate limit'):
        urllib_fetch('https://x/a', 't', '"limit"')
    assert sent == ['"old"', None, '"limit"']


@pytest.mark.repo
def test_the_sync_workflows_keep_the_github_etags_in_a_cache_that_main_saves_and_pull_requests_restore():
    """A cache is restored only from the run's own ref or the default branch, so only a run on `main`
    saves the store, and every job that reads GitHub restores it and names the file."""
    flows = {name: yaml.safe_load((ROOT / f'.github/workflows/{name}.yml').read_text())['jobs']
             for name in ('ci', 'github-sync')}
    for jobs, job in ((flows['ci'], 'sync-check'), (flows['github-sync'], 'apply'), (flows['github-sync'], 'drift')):
        steps = [s for s in jobs[job]['steps'] if 'github-etags' in json.dumps(s)]
        [restore] = [s for s in steps if str(s.get('uses', '')).startswith('actions/cache/restore@')]
        assert restore['with']['restore-keys'] == 'github-etags-'
        assert restore['with']['key'].startswith('github-etags-') and 'run_id' in restore['with']['key']
        reading = [s for s in jobs[job]['steps'] if s.get('env', {}).get('UBIQ_GITHUB_ETAGS')]
        assert reading and {s['env']['UBIQ_GITHUB_ETAGS'] for s in reading} == {restore['with']['path']}
        saves = [s for s in steps if str(s.get('uses', '')).startswith('actions/cache/save@')]
        assert len(saves) == (0 if job == 'sync-check' else 1)  # a pull request's own cache helps no other ref
        for save in saves:
            assert save['with']['path'] == restore['with']['path']
            assert 'always()' in save['if'] and (job == 'drift' or "github.event_name != 'pull_request'" in save['if'])
    assert 'UBIQ_GITHUB_ETAGS' not in json.dumps(flows['github-sync']['record-prs'])


def test_a_listed_pull_request_in_the_closed_list_costs_no_read_of_its_own():
    """The closed list says whether a pull request merged and into which base, the same as a read of it."""
    state = {5: ('trunk', True), 6: ('trunk', False), 7: ('lower', True), 8: ('main', True), 9: ('old', True)}
    api = 'https://api.github.com/repos/o/r/pulls'
    answers = {f'{api}/{n}': {'number': n, 'base': {'ref': base}, 'merged': merged}
               for n, (base, merged) in state.items()}

    def reader(calls):
        def read(method, url, token, payload=None):
            calls.append(url.removeprefix(api))
            if url not in answers:
                raise urllib.error.HTTPError(url, 404, 'Not Found', None, None)  # type: ignore[arg-type]
            return answers[url]
        return read

    closed = [{'number': n, 'base': state[n][0], 'merged': state[n][1]} for n in (5, 6, 7)]
    numbers = [5, 6, 7, 8, 9, 10, 5]
    calls: list[str] = []
    assert GitHub('o/r', 't', reader(calls), 0).merged_pulls(numbers, closed) == {
        5: 'trunk', 7: 'lower', 8: 'main', 9: 'old'}
    assert calls == ['/8', '/9', '/10']  # only the numbers outside the list are read
    plain: list[str] = []
    assert GitHub('o/r', 't', reader(plain), 0).merged_pulls(numbers) == {
        5: 'trunk', 7: 'lower', 8: 'main', 9: 'old'}  # the same answer from a read of each number
    assert plain == ['/5', '/6', '/7', '/8', '/9', '/10']


OPEN_PULLS = ('GET', 'https://api.github.com/repos/o/r/pulls?state=open&per_page=100&page=1')


@pytest.mark.parametrize('ref, fails', [
    ('refs/pull/9/merge', True),  # the pull request the finding names
    ('refs/pull/10/merge', True),  # the top of the stack that holds it
    ('refs/pull/11/merge', False),  # another pull request on main
    ('refs/heads/main', False),  # no pull request
])
def test_sync_check_charges_a_finding_on_the_base_to_the_pull_request_it_names(tmp_path, monkeypatch, capsys,
                                                                                ref, fails):
    """A finding that names an open pull request fails that pull request's check (at the top of its
    stack) even when the base already shows it: the base shows it because the pull request is open."""
    restarted = {'action': 'restarted-step', 'plan': 'p', 'step': 's', 'prs': [9], 'landed': [3], 'listed': []}
    stacked = {'action': 'stack', 'plan': 'p', 'step': 't', 'pr': 9, 'base': 'main', 'expected': ['x']}
    monkeypatch.setenv('GITHUB_TOKEN', 't')
    monkeypatch.setenv('GITHUB_REF', ref)
    monkeypatch.setattr('ubiq.tracking.sync.plan', lambda *args, **kwargs: [restarted, stacked])
    baseline = tmp_path / 'base.json'
    baseline.write_text(json.dumps([restarted, stacked]))
    pulls = [{'number': n, 'head': {'ref': head, 'repo': {'full_name': 'o/r'}},
              'base': {'ref': base, 'repo': {'default_branch': 'main'}}, 'body': ''}
             for n, head, base in ((9, 'lower', 'main'), (10, 'top', 'lower'), (11, 'other', 'main'))]
    root = write_repo(tmp_path)
    assert cmd_sync(flags(root, check=True, baseline=str(baseline)), Fake({READ: [], OPEN_PULLS: pulls}), 0) == fails
    found = json.loads(capsys.readouterr().out)
    assert found == ([restarted, stacked] if fails else [])


def test_ignore_derived_drops_only_the_derived_status_labels():
    from ubiq.tracking.sync import drift
    review = {'action': 'label', 'issue': 1, 'add': ['status: in review'], 'remove': ['status: in progress']}
    unreview = {'action': 'label', 'issue': 2, 'add': [], 'remove': ['Status: In Review']}
    priority = {'action': 'label', 'issue': 3, 'add': ['priority: P1'], 'remove': []}
    mixed = {'action': 'label', 'issue': 4, 'add': ['status: in review', 'priority: P2'], 'remove': []}
    create = {'action': 'create', 'title': 't'}
    noop = {'action': 'noop'}
    actions = [review, unreview, priority, mixed, create, noop]
    assert drift(actions) == [review, unreview, priority, mixed, create]
    assert drift(actions, ignore_derived=True) == [priority, mixed, create]


def test_check_ignore_derived_passes_when_only_in_review_labels_lag(tmp_path, monkeypatch, capsys):
    root = write_repo(tmp_path, issues='    issues: [7]\n')
    snapshot = [{'number': 7, 'state': 'open', 'body': '', 'labels': [], 'user': {'login': 'x'}}]
    # The branch name ties the pull request to #7 without a closing keyword.
    pulls = [{'number': 9, 'head': {'ref': 'feature/issue-7-x', 'repo': {'full_name': 'o/r'}},
              'base': {'ref': 'main', 'repo': {'default_branch': 'main'}}, 'body': ''}]

    def transport(method, url, token, payload=None):
        if url.endswith('/commits?per_page=100'):
            return []
        if '/pulls' in url:
            return pulls if 'page=1' in url else []
        if '/issues?' in url:
            return snapshot if 'page=1' in url else []
        return {}
    monkeypatch.setenv('GITHUB_TOKEN', 't')
    from ubiq.tracking.sync import cmd_sync
    assert cmd_sync(flags(root, check=True), transport, pause=0) == 1
    capsys.readouterr()
    assert cmd_sync(flags(root, check=True, ignore_derived=True), transport, pause=0) == 0


def test_a_check_that_ignores_derived_facts_does_not_read_the_comments_of_closed_issues(tmp_path, monkeypatch,
                                                                                       capsys):
    """`drift` drops a proof comment that a closed issue lacks from `--check --ignore-derived`, so that
    check does not read the comments it would compare: one read for each closed issue of a proved record."""
    root = write_repo(tmp_path)
    (root / 'goals/demo-goal.md').write_text(
        '---\nname: demo-goal\nstatus: proposed\ncriteria:\n  AC1:\n    assessment: met\n'
        '    support: []\n    gap: g\n    issues: [5]\n    review: {by: Lucas, note: checked}\n'
        '---\n\n1. AC1: First.\n')
    monkeypatch.setenv('GITHUB_TOKEN', 't')
    comments = ('GET', '/5/comments?per_page=100&page=1')

    def reads(**given):
        fake = Fake({READ: [issue(5, state='closed')], comments: []})
        status = cmd_sync(flags(root, **given), fake, 0)
        return status, json.loads(capsys.readouterr().out), [call[:2] for call in fake.calls]

    # A check that counts the comment reads the issue's comments and reports the one it lacks.
    status, found, calls = reads(check=True)
    assert status == 1 and [(a['action'], a['issue']) for a in found] == [('comment', 5)]
    assert comments in calls
    # The check that ignores it reports the same without that read, and makes every other read.
    status, found, ignoring = reads(check=True, ignore_derived=True)
    assert status == 0 and found == []
    assert ignoring == [call for call in calls if call != comments]
    # A dry run prints the comment whatever the flag, so it still reads.
    status, found, calls = reads(ignore_derived=True)
    assert [(a['action'], a['issue']) for a in found] == [('comment', 5)] and comments in calls



# -- issue references and "met at" ---------------------------------------------------

def test_commit_messages_and_branch_names_name_issues():
    from ubiq.tracking.github import branch_numbers, referenced_numbers
    assert referenced_numbers("feat: x\n\nRefs #12\nPart of o/r#13, closes #14\nrefs other/r#15", "o/r") == (12, 13, 14)
    assert referenced_numbers("`Refs #9` in code is not a reference") == ()
    assert branch_numbers("claude/x-issue-70") == (70,)
    assert branch_numbers("fix/issue-7-and-issue-8") == (7, 8)
    assert branch_numbers("tissue-3") == ()


def test_refs_mark_an_issue_in_review_without_a_closing_keyword():
    [item] = goal_desired(goal(AC1=unmet(issues=[7])))
    pulls = [{'number': 9, 'head': 'b', 'base': 'main', 'closes': (), 'keyword_closes': (), 'refs': (7,)}]
    [label] = [a for a in plan([item], Snapshot([{**issue(7), 'labels': []}], pulls)) if a['action'] == 'label']
    assert label['add'] == ['status: in review']


def test_a_closing_keyword_on_an_unmet_criterions_own_issue_warns():
    [item] = goal_desired(goal(AC1=unmet()))
    pulls = [{'number': 9, 'head': 'b', 'base': 'main', 'closes': (7,), 'keyword_closes': (7,), 'refs': ()}]
    [warn] = [a for a in plan([item], Snapshot([issue(7, marker='AC1')], pulls)) if a['action'] == 'warn']
    assert warn['issue'] == 7 and warn['pr'] == 9 and 'Refs #7' in warn['reason']
    # A listed work item may be closed by its pull request, and a met criterion's issue too.
    [listed] = goal_desired(goal(AC1=unmet(issues=[7])))
    assert not [a for a in plan([listed], Snapshot([issue(7)], pulls)) if a['action'] == 'warn']
    [met_item] = goal_desired(goal(AC1=met()))
    assert not [a for a in plan([met_item], Snapshot([issue(7, marker='AC1')], pulls)) if a['action'] == 'warn']


def test_an_issue_closed_before_the_sync_gets_its_met_at_comment_once():
    [item] = goal_desired(goal(AC1=met(issues=[7])), 'abc')
    closed = {**issue(7, state='closed'), 'ubiq_comments': []}
    [comment] = [a for a in plan([item], Snapshot([closed])) if a['action'] == 'comment']
    assert comment['issue'] == 7 and 'met` at abc' in comment['comment']
    proof = {'user': {'login': 'github-actions[bot]'}, 'body': '<!-- ubiq-goal-closed: demo-goal AC1 -->'}
    done = {**closed, 'ubiq_comments': [proof]}
    assert not [a for a in plan([item], Snapshot([done])) if a['action'] == 'comment']
    # Without the comments read, nothing is known and nothing is posted.
    assert not [a for a in plan([item], Snapshot([issue(7, state='closed')])) if a['action'] == 'comment']
    from ubiq.tracking.sync import confirmable, drift
    assert confirmable([item], [issue(7, state='closed')]) == [7]
    assert drift([comment], ignore_derived=True) == [] and drift([comment]) == [comment]


def test_github_has_no_unused_bot_markers_reader():
    # The sync reads proof markers from each issue's comments; nothing called this reader.
    assert not hasattr(GitHub, 'bot_markers')


def test_a_closed_issue_is_confirmed_only_from_its_fetched_comments():
    # `with_comments` is the one source of proof; a snapshot key that no reader sets is not.
    [item] = goal_desired(goal(AC1=met(issues=[7])), 'abc')
    stale = {**issue(7, state='closed'), 'bot_markers': set()}
    assert not [a for a in plan([item], Snapshot([stale])) if a['action'] == 'comment']
    proof = '<!-- ubiq-goal-closed: demo-goal AC1 -->'
    by_person = {'user': {'login': 'someone'}, 'body': proof}
    fake = Fake({('GET', '/7/comments?per_page=100&page=1'): [by_person]})
    snapshot = GitHub('o/r', 't', fake, 0).with_comments([issue(7, state='closed')], [7])
    assert [a['issue'] for a in plan([item], Snapshot(snapshot)) if a['action'] == 'comment'] == [7]
    fake.answers[('GET', '/7/comments?per_page=100&page=1')] = [by_person, {'user': {'login': 'github-actions[bot]'}, 'body': proof}]
    snapshot = GitHub('o/r', 't', fake, 0).with_comments([issue(7, state='closed')], [7])
    assert not [a for a in plan([item], Snapshot(snapshot)) if a['action'] == 'comment']


def test_proof_comments_are_paginated_and_only_bot_comments_count():
    marker = 'ubiq-step-closed: demo first'
    comment = f'Proof.\n\n<!-- {marker} -->'
    someone = {'user': {'login': 'someone'}, 'body': f'<!-- {marker} -->'}
    bot = {'user': {'login': 'github-actions[bot]'}, 'body': comment}
    fake = Fake({('GET', '/7/comments?per_page=100&page=1'): [someone] * 100,
                 ('GET', '/7/comments?per_page=100&page=2'): [bot]})
    github = GitHub('o/r', 't', fake, 0)
    assert github.comments(7) == [someone] * 100 + [bot]
    action = {'action': 'comment', 'issue': 7, 'comment': comment}
    github.apply([action], [])
    assert all(m == 'GET' for m, *_ in fake.calls)
    fake.answers[('GET', '/7/comments?per_page=100&page=2')] = []
    github.apply([action], [])
    assert [(m, u) for m, u, *_ in fake.calls if m == 'POST'] == [('POST', '/7/comments')]


@pytest.mark.repo
def test_scenario_runner_rejects_execution_errors_but_accepts_scenario_failures(tmp_path, monkeypatch):
    import importlib.util
    spec = importlib.util.spec_from_file_location('runner', ROOT / 'scripts/run_sync_scenarios.py')
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    results = tmp_path / 'results.json'
    monkeypatch.setattr(sys, 'argv', ['runner', str(results)])

    def run(status, report, testcase):
        def fake(*args, **kwargs):
            results.write_text(json.dumps(report))
            results.with_suffix('.xml').write_text(
                f'<testsuites><testsuite><testcase>{testcase}</testcase></testsuite></testsuites>')
            return SimpleNamespace(returncode=status)
        monkeypatch.setattr(runner.subprocess, 'run', fake)
        return runner.main()

    assert run(0, {'results': [{'outcome': 'passed'}]}, '') == 0
    assert run(1, {'results': [{'outcome': 'failed'}]}, '<failure/>') == 0
    assert run(1, {'results': [{'outcome': 'failed'}]}, '<failure/><error/>') != 0
    assert run(1, {'results': []}, '<failure/>') != 0
    assert run(2, {'results': []}, '') != 0
    assert run(1, {'results': [{'outcome': 'failed'}], 'execution_error': True}, '<failure/>') != 0


@pytest.mark.repo
def test_main_is_checked_for_drift_every_night_and_drift_fails_the_run(tmp_path):
    """The `on main` half of work-tracking AC3: a scheduled job checks main and fails on drift."""
    workflow = yaml.safe_load((ROOT / '.github/workflows/github-sync.yml').read_text())
    triggers = workflow[True] if True in workflow else workflow['on']  # YAML 1.1 reads `on` as true
    assert triggers['schedule'] and triggers['schedule'][0]['cron']
    drift_job = workflow['jobs']['drift']
    assert drift_job['if'] == "github.event_name == 'schedule'"
    assert drift_job['steps'][0]['with']['ref'] == 'main'
    script = next(s['run'] for s in drift_job['steps'] if s.get('name') == 'Report drift between main and GitHub')
    assert 'ubiq sync github --check' in script
    ubiq = tmp_path / 'ubiq'
    ubiq.write_text('#!/usr/bin/env bash\nprintf \'[{"action": "close"}]\\n\'\nexit "$DRIFT_STATUS"\n')
    ubiq.chmod(0o755)
    env = {**os.environ, 'PATH': f"{tmp_path}{os.pathsep}{os.environ['PATH']}",
           'RUNNER_TEMP': str(tmp_path), 'GITHUB_STEP_SUMMARY': str(tmp_path / 'summary'), 'FENCE': '```'}
    for status in ('1', '0'):
        done = subprocess.run(['bash', '-eo', 'pipefail', '-c', script], cwd=ROOT,
                              env={**env, 'DRIFT_STATUS': status}, text=True, capture_output=True, check=False)
        assert done.returncode == int(status), done.stderr
    assert '"action": "close"' in (tmp_path / 'summary').read_text()


@pytest.mark.repo
@pytest.mark.parametrize('event, status, expected', [
    ('push', '1', 1), ('workflow_dispatch', '1', 1), ('pull_request', '1', 0),
    ('push', '0', 0), ('pull_request', '0', 0),
    ('push', '2', 2), ('pull_request', '2', 0), ('pull_request', '137', 0),
])
def test_pull_request_apply_reports_main_findings_without_failing(tmp_path, event, status, expected):
    """A pull request run syncs `main`'s records, so drift on `main` must not fail the pull request.
    Exit 1 is a finding and gets a notice. Any other nonzero status is an error that left the sync
    incomplete: it does not fail the pull request either, but it gets an `::error` annotation that
    names the real status and says the sync did not complete."""
    jobs = yaml.safe_load((ROOT / '.github/workflows/github-sync.yml').read_text())['jobs']
    script = next(s['run'] for s in jobs['apply']['steps'] if s.get('name') == 'Create and close issues')
    ubiq = tmp_path / 'ubiq'
    ubiq.write_text('#!/usr/bin/env bash\nprintf \'[{"action": "orphan"}]\\n\'\nexit "$SYNC_STATUS"\n')
    ubiq.chmod(0o755)
    summary = tmp_path / 'summary'
    env = {**os.environ, 'PATH': f"{tmp_path}{os.pathsep}{os.environ['PATH']}", 'RUNNER_TEMP': str(tmp_path),
           'GITHUB_STEP_SUMMARY': str(summary), 'FENCE': '```', 'GITHUB_EVENT_NAME': event,
           'SYNC_STATUS': status}
    done = subprocess.run(['bash', '-eo', 'pipefail', '-c', script], cwd=ROOT, env=env,
                          text=True, capture_output=True, check=False)
    assert done.returncode == expected, done.stderr
    assert '"action": "orphan"' in summary.read_text()
    reported = event == 'pull_request' and status != '0'
    finding = reported and status == '1'
    error = reported and status != '1'
    assert ('::notice' in done.stdout) is finding
    assert ('sync-check judges' in summary.read_text()) is finding
    assert ('::error' in done.stdout) is error
    if error:
        assert f'exited {status}' in done.stdout and 'did not complete' in done.stdout
        assert 'sync-check judges' not in done.stdout


@pytest.mark.repo
def test_apply_runs_queue_in_one_group():
    """Concurrent applies read the same issues and post the same comments twice."""
    jobs = yaml.safe_load((ROOT / '.github/workflows/github-sync.yml').read_text())['jobs']
    assert jobs['apply']['concurrency'] == {'group': 'goal-issues', 'queue': 'max'}


def _pr_event(action, merged=False, base='main', stack_base=None, changes=None):
    stack = {'base': {'ref': stack_base}} if stack_base else None
    return {'event_name': 'pull_request', 'repository': 'o/r',
            'ref': f'refs/heads/{base}' if merged else 'refs/pull/1/merge',
            'event': {'action': action, 'repository': {'default_branch': 'main'}, 'changes': changes,
                      'pull_request': {'merged': merged, 'base': {'ref': base}, 'stack': stack,
                                       'head': {'repo': {'full_name': 'o/r'}}}}}


def _runs(condition, github):
    """Whether a job `if:` holds for the `github` context, translated to Python."""
    def read(match):
        value = github
        for key in match[1].split('.'):
            value = value.get(key) if isinstance(value, dict) else None
        return repr(value)

    # The expression uses only operators that map onto Python's.
    expression = condition.replace('&&', ' and ').replace('||', ' or ').replace('!(', ' not (')
    expression = expression.replace('needs.stack.outputs.top', repr(github.get('top', 'true')))
    expression = re.sub(r'github\.([a-z_.]+)', read, ' '.join(expression.split()))
    return bool(eval(expression))


@pytest.mark.repo
@pytest.mark.parametrize('github, runs', [
    ({'event_name': 'push', 'ref': 'refs/heads/main'}, True),
    ({'event_name': 'schedule', 'ref': 'refs/heads/main'}, False),
    (_pr_event('opened'), True),
    (_pr_event('closed'), True),
    (_pr_event('closed', merged=True), False),
    (_pr_event('closed', merged=True, base='lower', stack_base='main'), False),
    (_pr_event('closed', merged=True, base='trunk'), True),
    (_pr_event('closed', merged=True, base='lower', stack_base='trunk'), True),
    ({**_pr_event('opened'), 'top': 'false'}, False),
    ({**_pr_event('edited', changes={'base': {'ref': {'from': 'lower'}}}), 'top': 'false'}, False),
    ({**_pr_event('closed'), 'top': 'false'}, True),
])
def test_merge_into_main_applies_only_from_the_push(github, runs):
    """Merging a stack closes every pull request in it; the one push to main covers them all.
    A pull request below the top of a stack skips the apply, because the top's run syncs the same
    `main`, unless it closes: closing it changes its label and no push to main follows."""
    jobs = yaml.safe_load((ROOT / '.github/workflows/github-sync.yml').read_text())['jobs']
    assert jobs['apply']['needs'] == ['stack', 'scenarios']
    assert jobs['stack']['uses'] == './.github/workflows/stack-top.yml'
    assert _runs(jobs['apply']['if'], github) is runs
    # `apply` needs `scenarios`, so `scenarios` must run wherever `apply` does.
    assert _runs(jobs['scenarios']['if'], github) is (runs or github['event_name'] == 'schedule')


@pytest.mark.repo
@pytest.mark.parametrize('changes, runs', [
    ({'title': {'from': 'old title'}}, False),
    ({'body': {'from': 'old body'}}, False),
    ({'base': {'ref': {'from': 'lower'}, 'sha': {'from': 'abc'}}}, True),
])
def test_an_edited_pull_request_syncs_only_when_its_base_changes(changes, runs):
    """A title or body edit changes no record, so it spends no API quota on a sync of `main`.
    A new base changes what the pull request closes and its stack, so it still syncs."""
    jobs = yaml.safe_load((ROOT / '.github/workflows/github-sync.yml').read_text())['jobs']
    edited = _pr_event('edited', changes=changes)
    # The stack gate skips too, and `apply` and `record-prs` wait on it.
    assert _runs(jobs['stack']['if'], edited) is runs
    assert _runs(jobs['apply']['if'], edited) is runs
    for event in (_pr_event('opened'), _pr_event('synchronize'), _pr_event('closed'),
                  {'event_name': 'push', 'ref': 'refs/heads/main', 'event': {}}):
        assert _runs(jobs['stack']['if'], event)


@pytest.mark.repo
@pytest.mark.parametrize('job, step_name', [('apply', 'Create and close issues'),
                                            ('drift', 'Report drift between main and GitHub')])
def test_sync_uses_checkout_sha(tmp_path, job, step_name):
    jobs = yaml.safe_load((ROOT / '.github/workflows/github-sync.yml').read_text())['jobs']
    apply = jobs['apply']
    assert apply['steps'][0]['with']['ref'] == '${{ github.event.repository.default_branch }}'
    script = next(s['run'] for s in jobs[job]['steps'] if s.get('name') == step_name)
    ubiq = tmp_path / 'ubiq'
    ubiq.write_text('#!/usr/bin/env bash\nprintf "%s\\n" "$GITHUB_SHA" > "$SHA_LOG"\nprintf "{}\\n"\n')
    ubiq.chmod(0o755)
    env = {**os.environ, 'PATH': f"{tmp_path}{os.pathsep}{os.environ['PATH']}",
           'RUNNER_TEMP': str(tmp_path), 'GITHUB_STEP_SUMMARY': str(tmp_path / 'summary'),
           'FENCE': '```', 'GITHUB_SHA': 'event-sha', 'SHA_LOG': str(tmp_path / 'sha')}
    done = subprocess.run(['bash', '-eo', 'pipefail', '-c', script], cwd=ROOT, env=env,
                          text=True, capture_output=True, check=False)
    assert done.returncode == 0, done.stderr
    assert (tmp_path / 'sha').read_text().strip() == subprocess.check_output(
        ['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    for job_name in ('apply', 'drift'):
        run = next(s['run'] for s in jobs[job_name]['steps'] if '--results' in s.get('run', '')
                   and 'ubiq sync github' in s.get('run', ''))
        assert '--results "$RUNNER_TEMP/results.json"' in run


def test_sync_root_before_github_is_kept():
    from ubiq.cli import parser
    args = parser().parse_args(['sync', '--root', '/some/repo', 'github', '--check'])
    assert args.root == '/some/repo'
    assert parser().parse_args(['sync', 'github', '--root', '/other']).root == '/other'
    assert parser().parse_args(['sync', 'github']).root == '.'


def test_sync_write_with_github_is_rejected(capsys):
    with pytest.raises(SystemExit) as exc:
        main(['sync', '--write', 'github', '--check'])
    assert exc.value.code == 2
    assert '--write' in capsys.readouterr().err


@pytest.mark.parametrize('criterion', [
    '    assessment: met\n    support: []\n    gap: g\n',
    '    assessment: unassessed\n    gap: g\n',
    '    assessment: deferred\n    support: []\n',
    '  - not a mapping\n'], ids=['met-without-review', 'no-support', 'deferred-without-gap', 'criterion-not-a-mapping'])
def test_malformed_nested_field_is_a_sync_error_naming_the_record(tmp_path, criterion):
    root = write_repo(tmp_path)
    head = (root / 'goals/demo-goal.md').read_text().split('  AC1:')[0]
    body = '  AC1:\n' + criterion if not criterion.startswith('  -') else '  AC1: ' + criterion.strip()[2:] + '\n'
    (root / 'goals/demo-goal.md').write_text(head + body + '---\n\n1. AC1: First.\n')
    with pytest.raises(SyncError, match='demo-goal.md: malformed goal record'):
        desired_from_config(Index(load_config(root)))
