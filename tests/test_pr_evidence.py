"""Pull request and branch evidence: step-pr, pr-landed, stranded, base-landed."""
import itertools
import urllib.error

from ubiq.tracking.github import GitHub, relanded_numbers
from ubiq.tracking.sync import Desired, Snapshot, plan, reachable_used

ISSUE = {'number': 21, 'state': 'open', 'body': '', 'labels': [], 'user': {'login': 'x'}}


def closed(number, base, head, merged=True, trunk=False, closes=(), reachable=None):
    return {'number': number, 'head': head, 'base': base, 'sha': 'abc123', 'merged': merged, 'trunk': trunk,
            'closes': closes, 'reachable': reachable}


def step(prs=(), state='open'):
    return Desired(kind='plan-step', ident={'plan': 'p', 'step': 's'}, marker='', title='t', body='b',
                   state=state, listed=(), branch='feat-a', prs=tuple(prs), creates=False)


def kinds(actions, name):
    return [a for a in actions if a['action'] == name]


def test_unlisted_pull_request_on_a_step_branch_is_drift_and_listed_is_not():
    pulls = [closed(40, 'main', 'feat-a', trunk=True)]
    [a] = kinds(plan([step()], Snapshot([], closed_pulls=pulls)), 'step-pr')
    assert (a['step'], a['pr']) == ('s', 40)
    assert not kinds(plan([step([40])], Snapshot([], closed_pulls=pulls)), 'step-pr')


def test_open_pull_request_on_a_step_branch_counts_too():
    opened = [{'number': 41, 'head': 'feat-a', 'base': 'main', 'closes': ()}]
    assert [a['pr'] for a in kinds(plan([step()], Snapshot([], opened)), 'step-pr')] == [41]


def test_a_landed_step_branch_is_spent_so_later_pull_requests_from_it_are_not_drift():
    landed = {**closed(40, 'main', 'feat-a', trunk=True), 'merged_at': '2026-05-01T10:00:00Z'}
    reused = [{'number': 58, 'head': 'feat-a', 'base': 'main', 'closes': (), 'created_at': '2026-05-02T09:00:00Z'}]
    later_closed = {**closed(59, 'main', 'feat-a', merged=False), 'created_at': '2026-05-03T09:00:00Z'}
    assert not kinds(plan([step([40], 'closed')], Snapshot([], reused, closed_pulls=[landed, later_closed])), 'step-pr')
    # An open step has not landed: its branch is still its own.
    assert [a['pr'] for a in kinds(plan([step([40])], Snapshot([], reused, closed_pulls=[landed])), 'step-pr')] == [58]


def test_a_pull_request_opened_before_the_step_landed_is_still_drift():
    landed = {**closed(40, 'main', 'feat-a', trunk=True), 'merged_at': '2026-05-01T10:00:00Z'}
    earlier = {**closed(39, 'main', 'feat-a', merged=False), 'created_at': '2026-04-30T09:00:00Z'}
    [a] = kinds(plan([step([40], 'closed')], Snapshot([], closed_pulls=[landed, earlier])), 'step-pr')
    assert a['pr'] == 39
    # Without the listed merge among the closed pull requests, the landing time is unknown.
    reused = [{'number': 58, 'head': 'feat-a', 'base': 'main', 'closes': (), 'created_at': '2026-05-02T09:00:00Z'}]
    assert [a['pr'] for a in kinds(plan([step([40], 'closed')], Snapshot([], reused)), 'step-pr')] == [58]


def test_landed_stacked_pull_request_leaves_its_issue_open():
    pulls = [closed(50, 'stack-base', 'feat-x', closes=(21,), reachable=True)]
    [a] = kinds(plan([], Snapshot([ISSUE], closed_pulls=pulls)), 'pr-landed')
    assert (a['issue'], a['pr'], a['record']) == (21, 50, None)
    unreached = [closed(50, 'stack-base', 'f', closes=(21,), reachable=False)]
    assert not kinds(plan([], Snapshot([ISSUE], closed_pulls=unreached)), 'pr-landed')
    assert not kinds(plan([], Snapshot([{**ISSUE, 'state': 'closed'}], closed_pulls=pulls)), 'pr-landed')


def test_merge_into_a_landed_branch_is_stranded_and_open_pull_request_on_it_fails():
    pulls = [closed(60, 'main', 'feat-x', trunk=True), closed(61, 'feat-x', 'feat-y', reachable=False)]
    opened = [{'number': 62, 'head': 'z', 'base': 'feat-x', 'closes': ()}]
    found = plan([], Snapshot([], opened, closed_pulls=pulls))
    [stranded] = kinds(found, 'stranded')
    assert (stranded['pr'], stranded['base'], stranded['commit']) == (61, 'feat-x', 'abc123')
    assert [a['pr'] for a in kinds(found, 'base-landed')] == [62]
    elsewhere = [{'number': 62, 'head': 'z', 'base': 'other', 'closes': ()}]
    assert not kinds(plan([], Snapshot([], elsewhere, closed_pulls=pulls)), 'base-landed')


def test_a_stranded_pull_request_that_a_trunk_pull_request_relands_is_not_reported():
    stranded = [closed(60, 'main', 'feat-x', trunk=True), closed(61, 'feat-x', 'feat-y', reachable=False)]
    relanded = [*stranded, {**closed(63, 'main', 'feat-z', trunk=True), 'relands': (61,)}]
    assert not kinds(plan([], Snapshot([], closed_pulls=relanded)), 'stranded')
    unmerged = [*stranded, {**closed(63, 'main', 'feat-z', merged=False, trunk=True), 'relands': (61,)}]
    assert [a['pr'] for a in kinds(plan([], Snapshot([], closed_pulls=unmerged)), 'stranded')] == [61]
    elsewhere = [*stranded, {**closed(63, 'other', 'feat-z'), 'relands': (61,)}]
    assert [a['pr'] for a in kinds(plan([], Snapshot([], closed_pulls=elsewhere)), 'stranded')] == [61]


def test_relanded_numbers_reads_the_body_outside_code_and_quotes():
    body = 'Re-lands #233 and relands o/r#7.\n\n> Re-lands #8\n\n`Re-lands #9` and o/other#10 re-lands #11'
    assert relanded_numbers(body, 'o/r') == (233, 7, 11)
    assert relanded_numbers('Re-lands other/repo#5', 'o/r') == ()


def test_closed_pulls_reads_reachability_from_the_compare_status():
    def pull(n, base, merged):
        return {'number': n, 'head': {'ref': f'h{n}', 'sha': f's{n}'},
                'base': {'ref': base, 'repo': {'default_branch': 'main'}},
                'merged_at': 'x' if merged else None, 'body': 'Closes #21'}

    def transport(method, url, token, payload=None):
        if '/compare/' in url:
            if url.endswith('s2'):
                raise urllib.error.HTTPError(url, 404, 'gone', {}, None)
            return {'status': 'behind' if url.endswith('s1') else 'diverged'}
        return [pull(1, 'stack', True), pull(2, 'stack', True), pull(3, 'stack', True),
                pull(4, 'main', True), pull(5, 'stack', False)]
    found = {p['number']: p for p in GitHub('o/r', 't', transport, 0).closed_pulls(pages=1)}
    assert [found[n].get('reachable') for n in (1, 2, 3, 4, 5)] == [True, False, False, None, None]
    assert found[4]['trunk'] and found[1]['closes'] == (21,) and found[1]['relands'] == ()


def test_no_plan_changes_with_the_reachability_that_reachable_used_leaves_out():
    """`reachable_used` names the closed pull requests whose compare read `closed_pulls` makes. For every
    other one the plan is the same whether its head is on the trunk, off it, or was never read."""
    bot = {'login': 'github-actions[bot]'}
    skipped = read = 0
    for stacked_on, closes, relanded, step_issue, other_issue, listed, working in itertools.product(
            ('feat-x', 'stack'), ((), (21,), (22,)), (False, True), ('open', 'closed'), ('open', 'closed'),
            (False, True), (False, True)):
        issues = [{'number': 21, 'state': step_issue, 'body': '<!-- ubiq-plan: p s -->', 'labels': [], 'user': bot},
                  {**ISSUE, 'number': 22, 'state': other_issue}]
        desired = [Desired(kind='plan-step', ident={'plan': 'p', 'step': 's'}, marker='ubiq-plan: p s', title='t',
                           body='b', state='open', listed=(21,), prs=(61,) if listed else ())]
        pulls = [{'number': 70, 'head': 'again', 'base': 'main', 'closes': (), 'refs': (21,)}] if working else []
        landed = {**closed(60, 'main', 'feat-x', trunk=True), 'relands': (61,) if relanded else ()}
        unread = {k: v for k, v in closed(61, stacked_on, 'feat-y', closes=closes).items() if k != 'reachable'}
        if 61 in reachable_used(desired, issues, pulls, [landed, unread]):
            read += 1
            continue
        skipped += 1
        on_trunk, off_trunk, never_read = (
            plan(desired, Snapshot(issues, pulls, closed_pulls=[landed, {**unread, **answer}]))
            for answer in ({'reachable': True}, {'reachable': False}, {}))
        assert on_trunk == off_trunk == never_read, (
            stacked_on, closes, relanded, step_issue, other_issue, listed, working)
    assert skipped and read  # both happen, so the comparison above is not empty
    # The reads it keeps are the ones that decide a finding: each of these plans differs with the answer.
    used = [closed(60, 'main', 'feat-x', trunk=True), {'number': 61, 'head': 'f', 'base': 'feat-x', 'merged': True,
                                                        'trunk': False, 'closes': ()}]
    assert reachable_used([], [], [], used) == {61}  # stranded when its head is off the trunk
    closing = [{'number': 62, 'head': 'g', 'base': 'stack', 'merged': True, 'trunk': False, 'closes': (21,)}]
    assert reachable_used([], [ISSUE], [], closing) == {62}  # pr-landed when it is on the trunk
    assert reachable_used([], [{**ISSUE, 'state': 'closed'}], [], closing) == set()
