"""The shape of the sync planner and command: one `Snapshot`, facts in `FACTS`, one `SyncOptions`."""
from datetime import datetime, timezone
from types import SimpleNamespace

from ubiq.tracking import sync
from ubiq.tracking.sync import Desired, PlanOptions, Snapshot, SyncOptions, plan

BOT = {'login': 'github-actions[bot]'}


def step(**extra):
    fields = {'kind': 'plan-step', 'ident': {'plan': 'p', 'step': 's'}, 'marker': 'ubiq-plan: p s',
              'title': 't', 'body': 'b', 'state': 'open', 'creates': False, **extra}
    return Desired(**fields)


def marked(number):
    return {'number': number, 'state': 'open', 'body': 'x\n<!-- ubiq-plan: p s -->', 'user': BOT}


def findings_of(item, snapshot):
    """Every action about `item` that `plan` returns, by kind."""
    return sorted(a['action'] for a in plan([item], snapshot) if a.get('step') == 's')


def test_every_finding_about_an_item_comes_from_a_fact(monkeypatch):
    # Duplicate markers, a listed number that is no issue, a merged pull request without proof,
    # and a pull request from the step's branch that its pr does not list.
    item = step(listed=(99,), prs=(40,), trunk='main', branch='feat/s')
    snapshot = Snapshot([marked(7), marked(8)], pulls=[{'number': 41, 'head': 'feat/s', 'base': 'main'}],
                        merged_pulls={40: 'main'})
    assert findings_of(item, snapshot) == ['step-landed', 'step-pr', 'warn', 'warn']
    monkeypatch.setattr(sync, 'FACTS', ())
    assert findings_of(item, snapshot) == ['noop']


def test_a_new_fact_is_one_function_in_facts(monkeypatch):
    def fact(item, tracked, view):
        return [{'action': 'warn', **item.ident, 'issues': list(tracked), 'open': sorted(view.pulls)}]

    monkeypatch.setattr(sync, 'FACTS', (fact,))
    [action] = plan([step()], Snapshot([marked(7)], pulls=[{'number': 3, 'head': 'h', 'base': 'main'}]))
    assert action == {'action': 'warn', 'plan': 'p', 'step': 's', 'issues': [7], 'open': [3]}


def test_plan_reads_github_from_one_snapshot_and_settings_from_one_options():
    now = datetime(2026, 12, 1, tzinfo=timezone.utc)
    idle = {**marked(7), 'updated_at': '2026-10-01T00:00:00Z'}
    [stale] = [a for a in plan([step()], Snapshot([idle]), PlanOptions(stale_after_days=30, now=now))
               if a['action'] == 'stale']
    assert stale['issue'] == 7 and stale['idle_days'] == 61
    # A branch for the issue makes it in progress, so it is not stale.
    started = Snapshot([idle], branches=['issue-7'])
    assert not [a for a in plan([step()], started, PlanOptions(stale_after_days=30, now=now))
                if a['action'] == 'stale']


def test_sync_options_read_the_flags_and_the_environment_in_one_place():
    environ = {'GITHUB_TOKEN': 't', 'GITHUB_REPOSITORY': 'o/r', 'GITHUB_SHA': 'abc', 'GITHUB_BASE_REF': 'main'}
    options = SyncOptions.from_args(SimpleNamespace(root='x', repo=None, check=True, fn=print), environ)
    assert options == SyncOptions(root='x', check=True, token='t', default_repo='o/r', head_sha='abc',
                                  base_ref='main')
    assert SyncOptions.from_args(SimpleNamespace(), {}) == SyncOptions()
