"""GitHub reads through a small pool of threads: same result, same requests, serial writes, one error."""
import gzip
import json
import threading
import urllib.error
from types import SimpleNamespace

import pytest
from test_landed_steps import CLOSED, OPEN, REPO, STEPS, merged
from test_plan_records import plan_text, sync_repo

from ubiq.tracking.github import (
    MAX_READ_WORKERS,
    READ_WORKERS,
    ETagReads,
    GitHub,
    SharedReads,
    read_workers,
)
from ubiq.tracking.sync import cmd_sync

API = 'https://api.github.com/repos/o/r'
WAIT = 5  # seconds a test waits for another thread before it fails instead of hanging
HELD = 0.3  # seconds a read holds its worker, so that another thread gets its turn first


class Recorded:
    """A thread-safe transport that answers from `replies` (a URL without the API prefix -> reply; a
    missing page is an empty list), and records each call and how many were under way at once."""

    def __init__(self, replies=None, before=None):
        self.replies, self.before = replies or {}, before
        self.calls, self.lock, self.flying, self.most, self.most_writing = [], threading.Lock(), 0, 0, 0

    def __call__(self, method, url, token, payload=None):
        path = url.removeprefix(API)
        with self.lock:
            self.calls.append((method, path))
            self.flying += 1
            self.most = max(self.most, self.flying)
            if method != 'GET':
                self.most_writing = max(self.most_writing, self.flying)
        try:
            if self.before:
                self.before(method, path)
            reply = self.replies.get(path, [] if 'per_page=' in path else {'number': 99, 'id': 990})
            return json.loads(json.dumps(reply))
        finally:
            with self.lock:
                self.flying -= 1


def overlap(first='/issues/1/dependencies/blocked_by?per_page=100&page=1',
            second='/issues/2/dependencies/blocked_by?per_page=100&page=1'):
    """A `before` hook that holds the read of `first` until the read of `second` is under way."""
    started = threading.Event()

    def before(method, path):
        if path == second:
            started.set()
        elif path == first:
            assert started.wait(WAIT), f'{second} did not start while {first} was under way'

    return before


def raw_pull(number, body='', base='main', merged_at=None):
    return {'number': number, 'head': {'ref': f'h{number}', 'sha': f's{number}', 'repo': REPO},
            'base': {'ref': base, 'repo': REPO}, 'body': body, 'merged_at': merged_at, 'created_at': '2026-01-01'}


def repository(issues=12):
    """Replies for a repository where every kind of read that costs a request per item has several."""
    linked = {'issue_dependencies_summary': {'total_blocked_by': 1}}
    replies = {
        '/issues?state=all&per_page=100&page=1': [{'number': n, 'state': 'open', 'body': '', **linked}
                                                   for n in range(1, issues + 1)],
        '/pulls?state=open&per_page=100&page=1': [raw_pull(n) for n in range(50, 58)],
        '/pulls?state=closed&sort=updated&direction=desc&per_page=100&page=1':
            [raw_pull(n, f'Closes #{n - 59}', base='stack', merged_at='2026-01-02') for n in range(60, 68)]}
    for n in range(1, issues + 1):
        replies[f'/issues/{n}/dependencies/blocked_by?per_page=100&page=1'] = [{'number': n % issues + 1, 'id': n}]
        replies[f'/issues/{n}/comments?per_page=100&page=1'] = [{'body': f'comment on {n}'}]
        replies[f'/issues/{n}/sub_issues?per_page=100&page=1'] = [{'number': n % issues + 1}, {'number': 100 + n}]
        replies[f'/issues/{100 + n}'] = {'number': 100 + n, 'state': 'open', 'body': f'omitted {n}'}
    for n in range(50, 58):
        replies[f'/pulls/{n}/commits?per_page=100&page=1'] = [{'commit': {'message': f'Refs #{n - 49}'}}]
    for n in range(60, 68):
        replies[f'/compare/main...s{n}'] = {'status': 'behind' if n % 2 else 'diverged'}
    return replies


def read_everything(github, issues=12):
    snapshot = github.snapshot(range(1, issues + 1))
    return [github.with_comments(snapshot, range(1, issues + 1)), github.pulls(), github.closed_pulls(pages=1)]


def test_reads_through_the_pool_give_the_same_result_and_requests_for_every_allowed_size():
    """Up to `workers` reads run at once, and the result is the serial one, in the serial order, from
    the same requests, whatever order the replies arrive in."""
    serial = Recorded(repository())
    expected = read_everything(GitHub('o/r', 't', serial, 0))  # one worker unless told otherwise
    assert serial.most == 1 and len(serial.calls) == len(set(serial.calls)) > 60
    assert expected[1][0]['refs'] == (1,) and expected[2][1]['reachable'] is True  # the reads were used
    for workers in range(1, MAX_READ_WORKERS + 1):
        started, release = threading.Event(), threading.Event()

        def before(method, path, workers=workers, started=started, release=release):
            # With a pool, the first item's reply arrives after a later item's: results still keep their order.
            if workers > 1 and path == '/issues/1/comments?per_page=100&page=1':
                started.set()
                assert release.wait(WAIT)
            elif workers > 1 and path == '/issues/2/comments?per_page=100&page=1':
                assert started.wait(WAIT)
                release.set()

        pooled = Recorded(repository(), before)
        assert read_everything(GitHub('o/r', 't', pooled, 0, workers)) == expected
        assert sorted(pooled.calls) == sorted(serial.calls)  # the same requests, each once
        assert pooled.most <= workers and (pooled.most > 1) == (workers > 1)


def checked(tmp_path, capsys, monkeypatch, workers, transport, **given):
    monkeypatch.setenv('GITHUB_TOKEN', 't')
    monkeypatch.delenv('GITHUB_SHA', raising=False)
    monkeypatch.setenv('UBIQ_GITHUB_WORKERS', workers)
    root = tmp_path / f'w{workers or "default"}-{len(list(tmp_path.iterdir()))}'
    root.mkdir()
    sync_repo(root, ('p', plan_text('p', 1, STEPS)))
    args = SimpleNamespace(root=str(root), repo=None, apply=False, check=False, record_prs=False, results=None)
    status = cmd_sync(SimpleNamespace(**{**vars(args), **given}), transport, 0)
    return status, capsys.readouterr()


def plan_repository():
    replies = repository()
    replies[OPEN.removeprefix(API)].append(
        {**raw_pull(58), 'head': {'ref': 'issue-12-again', 'sha': 's58', 'repo': REPO}})
    replies[CLOSED.removeprefix(API)] += [
        merged(30, head='landed'), {**merged(31, 'Closes #12', head='h31', base='landed'), 'merged_at': '2026-01-03'}]
    return replies


def test_a_sync_prints_the_same_with_the_pool_as_without_it(tmp_path, capsys, monkeypatch):
    """`UBIQ_GITHUB_WORKERS` sets how many reads run at once; 1 reads one after another. The check and the
    dry run print the same, byte for byte, from the same requests."""
    for given in ({'check': True}, {}):
        serial = Recorded(plan_repository())
        status, expected = checked(tmp_path, capsys, monkeypatch, '1', serial, **given)
        assert serial.most == 1 and status == (1 if given else 0) and '"stranded"' in expected.out and '"pr-landed"' in expected.out
        for workers in ('', '2', str(MAX_READ_WORKERS)):
            pooled = Recorded(plan_repository(), overlap())
            assert checked(tmp_path, capsys, monkeypatch, workers, pooled, **given) == (status, expected)
            assert sorted(pooled.calls) == sorted(serial.calls)
            assert 1 < pooled.most <= (int(workers) if workers else READ_WORKERS)


def test_the_number_of_workers_is_one_validated_setting(tmp_path, capsys, monkeypatch):
    assert read_workers('') == READ_WORKERS <= 4 and read_workers(' 1 ') == 1
    assert [read_workers(str(n)) for n in range(1, MAX_READ_WORKERS + 1)] == list(range(1, MAX_READ_WORKERS + 1))
    for bad in ('0', '-1', str(MAX_READ_WORKERS + 1), '2.5', 'many'):
        with pytest.raises(ValueError):
            read_workers(bad)
        untouched = Recorded()
        status, printed = checked(tmp_path, capsys, monkeypatch, bad, untouched, check=True)
        assert status == 2 and printed.out == '' and untouched.calls == []
        assert printed.err == f'error: UBIQ_GITHUB_WORKERS: expected a whole number from 1 to 8, got {bad!r}\n'


def test_writes_stay_one_at_a_time_and_in_order_with_the_pool(tmp_path, capsys, monkeypatch):
    """Only GET goes through the pool: `--apply` makes each write alone, in the order of the plan."""
    def run(workers):
        transport = Recorded(plan_repository(), overlap() if workers != '1' else None)
        status, printed = checked(tmp_path, capsys, monkeypatch, workers, transport, apply=True)
        writes = [call for call in transport.calls if call[0] != 'GET']
        return status, printed, writes, sorted(transport.calls), transport

    status, printed, writes, calls, serial = run('1')
    assert len(writes) > 3 and serial.most == 1
    pooled_status, pooled_printed, pooled_writes, pooled_calls, pooled = run('4')
    assert (pooled_status, pooled_printed, pooled_writes, pooled_calls) == (status, printed, writes, calls)
    assert pooled.most > 1 and pooled.most_writing == 1  # reads overlapped; nothing ran beside a write


def refusal(url):
    return urllib.error.HTTPError(url, 403, 'GitHub API rate limit: 0 of 5000 requests left (core); the quota '
                                            'resets at 2026-01-01T00:00:00Z', {}, None)


def test_a_rate_limit_refusal_in_the_pool_is_final_and_reported_once(tmp_path, capsys, monkeypatch):
    """When GitHub refuses a read, the run stops: no read that has not started is made, nothing is
    printed as a result, and stderr holds the one line a serial run prints."""
    def run(workers, allowed):
        left = [allowed]

        def before(method, path):
            with gate:
                left[0] -= 1
                if left[0] < 0:
                    raise refusal(path)

        gate = threading.Lock()
        transport = Recorded(plan_repository(), before)
        return (*checked(tmp_path, capsys, monkeypatch, workers, transport, check=True), len(transport.calls))

    for allowed in (0, 5, 14, 19, 29, 35):  # the quota runs out in a different kind of read each time
        status, printed, calls = run('1', allowed)
        assert status == 2 and printed.out == '' and calls == allowed + 1
        assert printed.err.count('rate limit') == 1 and printed.err.count('\n') == 1
        pooled_status, pooled_printed, pooled_calls = run('4', allowed)
        assert (pooled_status, pooled_printed) == (status, printed)
        assert allowed + 1 <= pooled_calls <= allowed + 4  # at most the reads that were under way


def test_the_pool_raises_the_error_of_the_first_item_that_failed_and_stops_the_items_after_it():
    """Items 2 and 5 fail, and 5 fails first by the clock: the error is item 2's, as in a serial read.

    Each item after 5 holds its worker for `HELD` seconds, so at most the three other workers start
    one such item before the failure of 5 is written down, however the threads are scheduled. An item
    that returned at once would let two workers run through the whole list while the worker of
    item 5 waits for its turn to write the failure down.
    """
    later_failed, never = threading.Event(), threading.Event()
    started = []

    def read(item):
        started.append(item)
        if item == 2:
            assert later_failed.wait(WAIT)
            raise OSError('item 2')
        if item == 5:
            later_failed.set()
            raise OSError('item 5')
        if item > 5:
            never.wait(HELD)
        return item

    github = GitHub('o/r', 't', Recorded(), 0, workers=4)
    with pytest.raises(OSError, match='item 2'):
        github._each(read, range(100))
    assert {2, 5} <= set(started) and len(started) <= 6 + 3  # nothing new starts once a read has failed
    assert github._each(read, [3, 4]) == [3, 4] and github._each(read, []) == []


def test_two_threads_that_share_reads_ask_github_once_for_one_url(tmp_path):
    """`SharedReads` answers a URL it has read from its file. A second thread that asks while the first
    read is under way waits for that reply instead of sending the request again."""
    asked, first_asked, answer = [], threading.Event(), threading.Event()

    def transport(method, url, token, payload=None):
        asked.append(url)
        first_asked.set()
        assert answer.wait(WAIT)
        return {'url': url}

    shared = SharedReads(tmp_path / 'reads.json', transport)
    replies: list = []
    threads = [threading.Thread(target=lambda: replies.append(shared('GET', 'u', 't'))) for _ in range(2)]
    threads[0].start()
    assert first_asked.wait(WAIT)
    threads[1].start()
    threads[1].join(0.2)  # long enough for an unguarded second read to reach the transport
    answer.set()
    for thread in threads:
        thread.join(WAIT)
    assert asked == ['u'] and replies == [{'url': 'u'}, {'url': 'u'}]
    # The file is the same whatever order the replies arrived in.
    for order in (['a', 'b', 'c'], ['c', 'a', 'b']):
        path = tmp_path / f'{"".join(order)}.json'
        reads = SharedReads(path, lambda method, url, token, payload=None: {'url': url})
        for url in order:
            reads('GET', url, 't')
        reads.save()
    assert (tmp_path / 'abc.json').read_bytes() == (tmp_path / 'cab.json').read_bytes()


class Watched(dict):
    """A dict that fails when it changes while `lock` is not held."""

    def __init__(self, lock, items=()):
        super().__init__(items)
        self.lock = lock

    def __setitem__(self, key, value):
        assert self.lock.locked(), 'changed outside the lock'
        super().__setitem__(key, value)

    def pop(self, *args):
        assert self.lock.locked(), 'changed outside the lock'
        return super().pop(*args)


def test_conditional_reads_keep_their_replies_and_counts_right_under_threads(tmp_path, capsys):
    """Four reads are under way in `ETagReads` at once, so its lock is not held across a request, and
    every change to the kept replies happens under it. The counts and the file match a serial run's."""
    urls = [f'u{n}' for n in range(40)]

    def run(name, workers):
        path = tmp_path / f'{name}.json.gz'
        for kept in (False, True):  # the first pass stores each reply, the second gets a 304 for half
            together = threading.Barrier(workers)

            def fetch(url, token, etag, kept=kept, together=together):
                if workers > 1:
                    together.wait(WAIT)  # every worker is inside a request at the same moment
                if kept and int(url[1:]) % 2:
                    assert etag == f'"{url}"'
                    return False, None, etag
                return True, {'url': url, 'pass': kept}, f'"{url}"'

            etags = ETagReads(path, fetch=fetch)
            etags.kept = Watched(etags._lock, etags.kept)
            bodies = GitHub('o/r', 't', etags, 0, workers)._each(lambda url, etags=etags: etags('GET', url, 't'), urls)
            assert bodies == [{'url': url, 'pass': kept and not int(url[1:]) % 2} for url in urls]
            etags.save()
            assert (etags.requests, etags.not_modified) == (40, 20 if kept else 0)
        return gzip.decompress(path.read_bytes()), capsys.readouterr().err

    assert run('pooled', 4) == run('serial', 1)
