"""Contested steps: two or more open pull requests that work on one plan step get a note."""
import base64

from ubiq.tracking.github import GitHub, edited_steps
from ubiq.tracking.sync import Desired, Snapshot, drift, plan

MARKER = 'ubiq-plan: p s'
ISSUE = {'number': 21, 'state': 'open', 'body': f'text\n<!-- {MARKER} -->',
         'user': {'login': 'github-actions[bot]'}, 'labels': []}


def step(prs=()):
    return Desired(kind='plan-step', ident={'plan': 'p', 'step': 's'}, marker=MARKER, title='t', body='b',
                   state='open', listed=(21,), prs=tuple(prs))


def pull(number, **fields):
    return {'number': number, 'head': f'h{number}', 'base': 'main', 'closes': (), **fields}


def contested(pulls, prs=()):
    return [a for a in plan([step(prs)], Snapshot([ISSUE], pulls)) if a['action'] == 'contested-step']


def test_two_open_pull_requests_on_one_step_warn_naming_both():
    pulls = [pull(458, refs=(21,)), pull(461, markers=(MARKER,)), pull(470)]
    [note] = contested(pulls)
    assert (note['plan'], note['step'], note['prs']) == ('p', 's', [458, 461])
    assert '#458' in note['reason'] and '#461' in note['reason']
    assert drift([note]) == []


def test_each_way_of_working_on_a_step_counts_and_one_pull_request_alone_is_quiet():
    ways = [{'closes': (21,)}, {'keyword_closes': (21,)}, {'closing_intent': (21,)}, {'refs': (21,)},
            {'mentions': (21,)}, {'markers': (MARKER,)}, {'steps': (('p', 's'),)}]
    for way in ways:
        assert contested([pull(1, **way)]) == []
        assert contested([pull(1, **way), pull(2, steps=(('p', 's'),))])[0]['prs'] == [1, 2]
    assert contested([pull(1, steps=(('p', 'other'),)), pull(2, steps=(('p', 's'),))]) == []


def test_pull_requests_the_step_lists_in_its_pr_are_not_contested():
    pulls = [pull(1, refs=(21,)), pull(2, refs=(21,))]
    assert contested(pulls, prs=[1, 2]) == []
    assert contested(pulls, prs=[1])[0]['prs'] == [1, 2]


PLAN = """---
name: p
steps:
  first:
    priority: P2
  second:
    requires: [first]
    checks:
      - a
status: active
---
# body
"""


def test_edited_steps_maps_changed_frontmatter_lines_to_their_step():
    added = '@@ -7,2 +7,3 @@ steps:\n     requires: [first]\n+    checks:\n       - a\n'
    assert edited_steps(PLAN, added) == {'second'}
    removed = '@@ -3,3 +3,2 @@\n steps:\n   first:\n-    owner: x\n     priority: P2\n'
    assert edited_steps(PLAN, removed) == {'first'}
    outside = '@@ -12,1 +12,1 @@\n-# old\n+# body\n'
    assert edited_steps(PLAN, outside) == set()


def test_github_pulls_read_body_refs_markers_and_plan_step_edits():
    repo = {'full_name': 'o/r', 'default_branch': 'main'}
    page = [{'number': 5, 'head': {'ref': 'x', 'sha': 'abc', 'repo': repo}, 'base': {'ref': 'main', 'repo': repo},
             'body': f'Refs #21\n\n<!-- {MARKER} -->'}]
    patch = '@@ -4,0 +5,1 @@\n+    priority: P2\n'
    content = base64.b64encode(PLAN.encode()).decode()

    def transport(method, url, token, payload=None):
        if '/pulls/5/commits?' in url:
            return []
        if '/pulls/5/files' in url:
            return [{'filename': 'docs/plans/p.md', 'patch': patch}, {'filename': 'README.md', 'patch': patch}]
        if '/contents/docs/plans/p.md?ref=abc' in url:
            return {'content': content, 'encoding': 'base64'}
        return page

    [found] = GitHub('o/r', 't', transport, 0).pulls({'docs/plans/p.md': 'p'})
    assert (found['mentions'], found['markers'], found['steps']) == ((21,), (MARKER,), (('p', 'first'),))
    [plain] = GitHub('o/r', 't', transport, 0).pulls()
    assert plain['steps'] == ()


def test_only_an_apply_run_reads_each_pull_requests_files(tmp_path, monkeypatch):
    """The frontmatter-edit signal costs calls per open pull request, so check and preview runs skip it."""
    from types import SimpleNamespace

    from ubiq.tracking.sync import cmd_sync
    (tmp_path / 'docs/plans').mkdir(parents=True)
    (tmp_path / 'docs/plans/p.md').write_text(PLAN.replace('name: p\n', 'name: p\nissue: 20\n'))
    (tmp_path / 'ubiq.yaml').write_text('sync:\n  repo: o/r\n  records:\n    - {glob: "docs/plans/*.md", kind: plan}\n')
    monkeypatch.setenv('GITHUB_TOKEN', 't')
    repo = {'full_name': 'o/r', 'default_branch': 'main'}
    open_pulls = [{'number': 5, 'head': {'ref': 'x', 'sha': 'abc', 'repo': repo},
                   'base': {'ref': 'main', 'repo': repo}, 'body': ''}]
    urls = []

    def transport(method, url, token, payload=None):
        urls.append(url)
        if method == 'POST':
            return {'number': 99, 'id': 1}
        return open_pulls if '/pulls?state=open' in url else []

    for mode, reads in (('check', False), ('dry_run', False), ('apply', True)):
        urls.clear()
        args = SimpleNamespace(root=str(tmp_path), repo=None, apply=False, check=False, dry_run=False)
        setattr(args, mode, True)
        cmd_sync(args, transport, 0)
        assert any('/pulls?state=open' in url for url in urls), mode
        assert any('/pulls/5/files' in url for url in urls) is reads, mode


def test_a_failed_write_ends_an_apply_run_with_exit_2_not_a_traceback(tmp_path, monkeypatch, capsys):
    from types import SimpleNamespace
    from urllib.error import HTTPError

    from ubiq.tracking.sync import cmd_sync
    (tmp_path / 'docs/plans').mkdir(parents=True)
    (tmp_path / 'docs/plans/p.md').write_text(PLAN.replace('name: p\n', 'name: p\nissue: 20\n'))
    (tmp_path / 'ubiq.yaml').write_text('sync:\n  repo: o/r\n  records:\n    - {glob: "docs/plans/*.md", kind: plan}\n')
    monkeypatch.setenv('GITHUB_TOKEN', 't')

    def transport(method, url, token, payload=None):
        if method != 'GET':
            raise HTTPError(url, 403, 'rate limit exceeded', {}, None)
        return []

    args = SimpleNamespace(root=str(tmp_path), repo=None, apply=True, check=False, dry_run=False)
    assert cmd_sync(args, transport, 0) == 2
    assert 'error: apply stopped' in capsys.readouterr().err


def test_github_pulls_read_every_page_of_a_pull_requests_commits():
    repo = {'full_name': 'o/r', 'default_branch': 'main'}
    pull = {'number': 5, 'head': {'ref': 'x', 'sha': 'abc', 'repo': repo}, 'base': {'ref': 'main', 'repo': repo},
            'body': ''}
    first = [{'commit': {'message': f'work {n}'}} for n in range(100)]
    last = [{'commit': {'message': 'Refs #21\n\nFixes #22'}}]

    def transport(method, url, token, payload=None):
        if '/pulls/5/commits?' in url:
            return last if url.endswith('page=2') else first
        return [pull]

    [found] = GitHub('o/r', 't', transport, 0).pulls()
    assert 21 in found['refs'] and found['keyword_closes'] == (22,)
