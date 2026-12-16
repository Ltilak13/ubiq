"""The GitHub side of the sync: the REST adapter, and how GitHub text names issues.

`GitHub` reads the issue snapshot, the branches and the pull requests of one
repository, and performs the actions that `sync.plan` returns, through an
injectable `Transport`. The helpers before it read GitHub's own conventions: the
record markers in issue and pull request bodies, closing keywords and `Refs #n`,
`issue-<n>` branch names, and the steps a pull request's diff edits. Nothing here
reads a record or decides what GitHub should hold; that is `sync`.
"""
from __future__ import annotations

import base64
import copy
import gzip
import json
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, TypeVar

from .markdown import HTML_COMMENT_RE, blank_code

# Anyone can write a marker into an issue; only the workflow's own issues count.
BOT = 'github-actions[bot]'
MARKER_RE = re.compile(r'^<!-- (ubiq-(?:goal|plan|feature): [^>\n]+?) -->[ \t]*\r?$', re.MULTILINE)
# The marker that ends a closing comment, such as `ubiq-goal-closed: <goal> <AC>`.
CLOSED_MARKER_RE = re.compile(r'<!-- (ubiq-[a-z]+-closed: [^>]+?) -->')

Action = dict[str, Any]
Issue = Mapping[str, Any]
Pull = Mapping[str, Any]


# -- comments: one proof comment per closed item ----------------------------------

def _closed_marker(comment: str) -> str:
    match = CLOSED_MARKER_RE.search(comment.rsplit('\n', 1)[-1])
    return match.group(1) if match else ''


def _proof_markers(comments: Iterable[Issue]) -> set[str]:
    return {m.group(1) for c in comments if (c.get('user') or {}).get('login') == BOT
            for m in CLOSED_MARKER_RE.finditer(c.get('body') or '')}


def has_proof_comment(comment: str, comments: Sequence[Issue]) -> bool:
    # An exact copy already states the verified proof, including when --apply used a personal token.
    return any(c.get('body') == comment for c in comments) or _closed_marker(comment) in _proof_markers(comments)


# -- pull requests: the issues a pull request, commit or branch names -----------

CLOSED_PULL_PAGES = 3  # closed pull requests read per sync: the 300 most recently updated
# `Closes #12`, `fixed: #12`, `Resolves owner/repo#12`: GitHub's closing keywords.
CLOSING_RE = re.compile(r'\b(?:close[sd]?|fix(?:e[sd]?)?|resolve[sd]?)\b:?[ \t]+(?:([\w.-]+/[\w.-]+))?#(\d+)',
                        re.IGNORECASE)

# `Re-lands #12`: a pull request that brings a stranded pull request's work to the trunk.
RELANDS_RE = re.compile(r'\bre-?lands?\b:?[ \t]+(?:([\w.-]+/[\w.-]+))?#(\d+)', re.IGNORECASE)
REFS_RE = re.compile(r'\b(?:refs?|references|part[ \t]+of)\b:?[ \t]+(?:([\w.-]+/[\w.-]+))?#(\d+)', re.IGNORECASE)
BRANCH_ISSUE_RE = re.compile(r'(?:^|[/_-])issue-(\d+)(?=$|[/_-])', re.IGNORECASE)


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


# -- REST adapter ----------------------------------------------------------------

Transport = Callable[[str, str, str, 'dict | None'], Any]


def _headers(token: str) -> dict[str, str]:
    headers = {'Accept': 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28'}
    if token:
        headers['Authorization'] = f'Bearer {token}'
    return headers


def _named_refusal(exc: urllib.error.HTTPError) -> urllib.error.HTTPError:
    """`exc`, or for a rate-limit refusal an error whose reason names the quota left and its reset."""
    reason = _rate_limit_reason(exc)
    if reason is None:
        return exc
    return urllib.error.HTTPError(exc.url, exc.code, reason, exc.headers, None)


def urllib_transport(method: str, url: str, token: str, payload: dict | None = None) -> Any:
    data = None if payload is None else json.dumps(payload).encode()
    request = urllib.request.Request(url, data=data, method=method, headers=_headers(token))
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.loads(response.read() or b'null')
    except urllib.error.HTTPError as exc:
        refusal = _named_refusal(exc)
        if refusal is exc:
            raise
        raise refusal from exc


# A conditional read: (url, token, the ETag of a stored reply or None) -> (modified, body, ETag).
# When `modified` is false, GitHub answered 304 and `body` is None: the stored reply still holds.
Fetch = Callable[[str, str, 'str | None'], 'tuple[bool, Any, str | None]']


def urllib_fetch(url: str, token: str, etag: str | None = None) -> tuple[bool, Any, str | None]:
    """GET `url`, with `If-None-Match` when `etag` is given. A 304 does not count against the rate limit."""
    headers = _headers(token)
    if etag:
        headers['If-None-Match'] = etag
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as response:
            return True, json.loads(response.read() or b'null'), response.headers.get('ETag')
    except urllib.error.HTTPError as exc:
        if exc.code == 304:
            return False, None, etag
        refusal = _named_refusal(exc)
        if refusal is exc:
            raise
        raise refusal from exc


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


class SharedReads:
    """A `Transport` that answers each GET it has answered before from a JSON file, and adds the others.

    Two checks in one job, such as the base's and the head's in `sync-check`, then read GitHub once
    and compare against the same state. Writes and failed reads always go to GitHub. `save` writes
    the file; a missing or unreadable file starts empty. Threads may call it at once: a URL that two
    of them ask for is still read once, and the second waits for the first one's reply.
    """

    def __init__(self, path: Path, transport: Transport = urllib_transport) -> None:
        self.path, self.transport = path, transport
        try:
            saved = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            saved = None
        self.replies: dict[str, Any] = saved if isinstance(saved, dict) else {}
        self.added = False
        self._lock = threading.Lock()
        self._reading: dict[str, threading.Lock] = {}  # one per URL, held while its read is under way

    def __call__(self, method: str, url: str, token: str, payload: dict | None = None) -> Any:
        if method != 'GET':
            return self.transport(method, url, token, payload)
        with self._lock:
            reading = self._reading.setdefault(url, threading.Lock())
        with reading:
            if url not in self.replies:
                reply = self.transport(method, url, token, payload)
                with self._lock:
                    self.replies[url] = reply
                    self.added = True
            return copy.deepcopy(self.replies[url])

    def save(self) -> None:
        if self.added:  # sorted, so the file does not depend on the order the replies arrived in
            self.path.write_text(json.dumps(self.replies, sort_keys=True), encoding='utf-8')


class ETagReads:
    """A `Transport` whose GETs are conditional: a reply is kept with its ETag, and the next read of
    the same URL sends it back in `If-None-Match`. A 304 answers from the kept body and does not count
    against the rate limit; any other reply replaces it. A kept body is never used without that 304.

    Writes go to `transport` and touch nothing here. `path` holds the replies between runs as gzipped
    JSON (URLs, ETags and bodies; no token). A missing, unreadable or malformed file, or an entry of the
    wrong shape, means plain requests. Each page of a paginated list has its own URL, so its own ETag.
    `save` ends a run: a complete run keeps only what it read, so the file does not grow with old URLs.
    Threads may call it at once: the request runs outside the lock that guards the replies and the
    counts. Call `save` when no read is under way.
    """

    def __init__(self, path: Path, transport: Transport = urllib_transport, fetch: Fetch = urllib_fetch) -> None:
        self.path, self.transport, self.fetch = path, transport, fetch
        try:
            saved = json.loads(gzip.decompress(path.read_bytes()))
        except (OSError, ValueError, EOFError):  # a bad gzip stream is an OSError or EOFError
            saved = None
        self.kept: dict[str, dict[str, Any]] = {
            url: entry for url, entry in (saved if isinstance(saved, dict) else {}).items()
            if isinstance(url, str) and isinstance(entry, dict) and isinstance(entry.get('etag'), str)
            and 'body' in entry}
        self.loaded = dict(self.kept)
        self.read: set[str] = set()
        self.requests = self.not_modified = 0
        self._lock = threading.Lock()

    def __call__(self, method: str, url: str, token: str, payload: dict | None = None) -> Any:
        if method != 'GET':
            return self.transport(method, url, token, payload)
        with self._lock:
            self.requests += 1
            kept = self.kept.get(url)
        modified, body, etag = self.fetch(url, token, kept['etag'] if kept else None)
        if not modified and kept is None:  # a 304 for a request that sent no ETag: nothing to answer from
            raise urllib.error.HTTPError(url, 304, 'Not Modified without a stored reply', None, None)  # type: ignore[arg-type]
        with self._lock:
            if not modified and kept is not None:
                self.not_modified += 1
                self.read.add(url)
                return copy.deepcopy(kept['body'])
            if etag:
                self.kept[url] = {'etag': etag, 'body': body}
                self.read.add(url)
            else:
                self.kept.pop(url, None)
        return copy.deepcopy(body)

    def save(self, complete: bool = True) -> None:
        """Write the replies. A `complete` run keeps only those it read; one that stopped early also
        keeps what an earlier run held. Nothing is written when the result equals the file."""
        keep = {url: entry for url, entry in self.kept.items() if url in self.read or not complete}
        if keep != self.loaded:
            try:
                self.path.write_bytes(gzip.compress(json.dumps(keep, sort_keys=True).encode(), mtime=0))
            except OSError as exc:  # the store is an aid: a read-only path costs only the next run's 304s
                print(f'warning: GitHub ETags not saved: {exc}', file=sys.stderr)
        print(f'github reads: {self.requests} requests, {self.not_modified} answered 304 Not Modified '
              f'from {len(self.loaded)} stored replies', file=sys.stderr)


# GitHub asks clients to make requests one after another, and answers a burst with a secondary rate
# limit (a 403 with `retry-after`). So the reads run only a few at a time: enough to stop waiting on
# one connection after another, far below the 100 concurrent requests GitHub allows.
READ_WORKERS = 4
MAX_READ_WORKERS = 8

_Item = TypeVar('_Item')
_Read = TypeVar('_Read')


class _Stopped(Exception):
    """A read that did not start, because an earlier one failed."""


def read_workers(value: str) -> int:
    """The number of GitHub reads under way at once, from `UBIQ_GITHUB_WORKERS`: `READ_WORKERS` when it
    is unset, 1 to read one at a time. Raises ValueError for anything but 1 to `MAX_READ_WORKERS`."""
    if not value.strip():
        return READ_WORKERS
    try:
        workers = int(value)
    except ValueError:
        workers = 0
    if not 1 <= workers <= MAX_READ_WORKERS:
        raise ValueError(f'UBIQ_GITHUB_WORKERS: expected a whole number from 1 to {MAX_READ_WORKERS}, got {value!r}')
    return workers


class GitHub:
    """Read the issue snapshot and perform actions on one repository.

    `workers` is how many of the reads that cost one request per issue or pull request run at once
    (`_each`); 1 reads them one after another. Lists are paged, and writes made, one at a time always.
    """

    def __init__(self, repo: str, token: str = '', transport: Transport = urllib_transport,
                 pause: float = 1.0, workers: int = 1) -> None:
        self.repo, self.token, self.transport, self.pause, self.workers = repo, token, transport, pause, workers
        self.api = f'https://api.github.com/repos/{repo}'
        self.base = f'{self.api}/issues'
        self.handlers: dict[str, Callable[[Action], None]] = {
            'create': self._create, 'close': self._close, 'label': self._label,
            'link': self._link, 'unlink': self._unlink, 'body': self._body, 'comment': self._comment,
            'decision-comment': self._decision_comment,
            'decision-comment-update': self._decision_comment_update}

    def _call(self, method: str, url: str, payload: dict | None = None) -> Any:
        return self.transport(method, url, self.token, payload)

    def _each(self, read: Callable[[_Item], _Read], items: Iterable[_Item]) -> list[_Read]:
        """`read(item)` for each item, in the order of `items`, with up to `self.workers` under way at once.

        The result does not depend on which reply arrives first. When a read fails, no item after it
        is started, those under way finish, and the error raised is the one of the first item that
        failed, as when the items are read one after another.
        """
        items = list(items)
        if self.workers <= 1 or len(items) < 2:
            return [read(item) for item in items]
        failed = [len(items)]  # the index of the first item whose read failed
        lock = threading.Lock()

        def guarded(index: int) -> _Read:
            with lock:
                if index > failed[0]:
                    raise _Stopped
            try:
                return read(items[index])
            except BaseException:
                with lock:
                    failed[0] = min(failed[0], index)
                raise

        with ThreadPoolExecutor(max_workers=min(self.workers, len(items))) as pool:
            futures = [pool.submit(guarded, index) for index in range(len(items))]
            try:
                # An item is stopped only after an earlier one failed, so the first error in order is a real one.
                return [future.result() for future in futures]
            except BaseException:
                with lock:
                    failed[0] = -1  # an interrupt as well: start nothing more
                raise

    def _paged(self, path: str, query: str = '', pages: int | None = None) -> Iterator[Any]:
        """Every item of a list endpoint under the repository (`path`), page by page, 100 to a page.

        `query` is added before the paging parameters. A short page, or a reply that is not a list,
        ends the read; `pages` stops it after that many pages.
        """
        prefix = f'{self.api}{path}?{query}&' if query else f'{self.api}{path}?'
        page = 1
        while pages is None or page <= pages:
            batch = self._call('GET', f'{prefix}per_page=100&page={page}')
            if not isinstance(batch, list):
                return
            yield from batch
            if len(batch) < 100:
                return
            page += 1

    def snapshot(self, parents: Iterable[int] = ()) -> list[Issue]:
        """Every issue (not pull request) in the repository, open or closed."""
        listed = [i for i in self._paged('/issues', 'state=all') if 'pull_request' not in i]
        return self.with_sub_issues(self._each(self._with_links, listed), parents)

    def with_sub_issues(self, snapshot: Sequence[Issue], parents: Iterable[int]) -> list[Issue]:
        """`snapshot` with `sub_issues` read for each issue in `parents`, and the sub-issues it omits."""
        issues = list(snapshot)
        by_number: dict[int, Any] = {i['number']: i for i in issues}
        tracked = [parent for parent in dict.fromkeys(parents) if parent in by_number]
        for parent, children in zip(tracked, self._each(self._sub_issues, tracked)):
            by_number[parent]['sub_issues'] = children
        # The list lags behind issues created minutes ago. Read each sub-issue it omits directly,
        # so that its body (markers) and id are known.
        omitted = [n for n in dict.fromkeys(n for i in list(by_number.values()) for n in i.get('sub_issues', ()))
                   if n not in by_number]
        for n, fetched in zip(omitted, self._each(self._issue, omitted)):
            if fetched is not None:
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
        return [i['number'] for i in self._paged(f'/issues/{parent}/sub_issues')]

    def _attach(self, parent: int, sub_issue_id: Any) -> None:
        # One parent per issue: replace_parent moves an issue that has another parent.
        self._call('POST', f'{self.base}/{parent}/sub_issues',
                   {'sub_issue_id': sub_issue_id, 'replace_parent': True})

    def branches(self) -> list[str]:
        """The names of every branch in the repository."""
        return [b['name'] for b in self._paged('/branches')]

    def open_heads(self) -> list[Pull]:
        """Each open pull request's number, head commit, and base commit: one list call, nothing per pull request."""
        return [{'number': pull['number'], 'head': pull['head'].get('sha', ''),
                 'base': (pull.get('base') or {}).get('sha', '')}
                for pull in self._paged('/pulls', 'state=open')]

    def pulls(self, plan_paths: Mapping[str, str] | None = None) -> list[Pull]:
        """Every open pull request, with separate closing and stacked-review references.

        With `plan_paths` (plan file path -> plan name), `steps` lists the `(plan, step)` pairs whose
        frontmatter each pull request edits (`_edited_plan_steps`); without it, `steps` is empty.
        """
        found: list[Pull] = []
        same_repo_heads: set[str] = set()
        pending_intent: list[tuple[dict[str, Any], tuple[int, ...]]] = []
        def details(pull: Mapping[str, Any]) -> tuple[list[str], tuple[tuple[str, str], ...]]:
            """What costs requests of its own: the commit messages, and the plan steps the diff edits."""
            return ([((c.get('commit') or {}).get('message') or '')
                     for c in self._paged(f"/pulls/{pull['number']}/commits") if isinstance(c, dict)],
                    self._edited_plan_steps(pull, plan_paths) if plan_paths else ())

        listed = list(self._paged('/pulls', 'state=open'))
        for pull, (messages, steps) in zip(listed, self._each(details, listed)):
            head = pull['head']['ref']
            base = pull['base']['ref']
            head_repo = (pull['head'].get('repo') or {}).get('full_name', '')
            if head_repo.casefold() == self.repo.casefold():
                same_repo_heads.add(head)
            default = (pull['base'].get('repo') or {}).get('default_branch', base)
            references = closing_numbers(pull.get('body'), self.repo)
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
                'steps': steps}
            found.append(entry)
            if base != default and references:
                pending_intent.append((entry, references))
        for entry, references in pending_intent:
            if entry['base'] in same_repo_heads:
                entry['closing_intent'] = references
        return found

    def _edited_plan_steps(self, pull: Mapping[str, Any], plan_paths: Mapping[str, str]) -> tuple[tuple[str, str], ...]:
        """The `(plan, step)` pairs whose frontmatter the pull request's diff changes."""
        found: list[tuple[str, str]] = []
        for changed in self._paged(f"/pulls/{pull['number']}/files"):
            name = plan_paths.get(changed.get('filename', ''))
            if name is None or not changed.get('patch') or changed.get('status') == 'removed':
                continue
            head = self._call('GET', f"{self.api}/contents/"
                                     f"{urllib.parse.quote(changed['filename'])}?ref={pull['head'].get('sha', '')}")
            text = base64.b64decode(head.get('content', '')).decode('utf-8', 'replace')
            found += [(name, step) for step in sorted(edited_steps(text, changed['patch']))]
        return tuple(found)

    def closed_pulls(self, pages: int = CLOSED_PULL_PAGES,
                     used: Callable[[Sequence[Pull]], Collection[int]] | None = None) -> list[Pull]:
        """The most recently updated closed pull requests (`pages` of 100), for the landing checks.

        Each has `head`, `sha`, `base`, `merged`, `merged_at`, `created_at`, `trunk` (based on the
        default branch), its closing references, and what it says it works on (`refs`, `mentions`, `markers`). A merged stacked one also has `reachable`:
        whether its head is on the trunk, read only when it names issues or its base landed, to
        keep the compare calls few. `used` keeps them fewer: given the list, it returns the numbers
        whose `reachable` the caller reads, and no other pull request gets one. Each costs one
        compare call, whose reply changes with every commit on the trunk.
        """
        found: list[Pull] = []
        for pull in self._paged('/pulls', 'state=closed&sort=updated&direction=desc', pages):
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
        landed = {p['head'] for p in found if p['merged'] and p['trunk']}
        wanted = None if used is None else set(used(found))

        def reachable(index: int) -> bool:
            pull = found[index]
            try:
                status = self._call('GET', f"{self.api}/compare/{pull['default']}...{pull['sha']}").get('status')
            except urllib.error.HTTPError as exc:
                if exc.code != 404:
                    raise
                status = None  # the commit is gone: not reachable
            return status in ('identical', 'behind')

        stacked = [index for index, pull in enumerate(found)
                   if pull['merged'] and not pull['trunk'] and (pull['closes'] or pull['base'] in landed)
                   and (wanted is None or pull['number'] in wanted)]
        for index, answer in zip(stacked, self._each(reachable, stacked)):
            found[index] = {**found[index], 'reachable': answer}
        return found

    def merged_pulls(self, numbers: Iterable[int], closed: Iterable[Pull] = ()) -> dict[int, str]:
        """Return the base branch of each listed pull request that actually merged.

        A pull request in `closed` (what `closed_pulls` read) is decided from it, without a read of
        its own: the list says whether it merged and into which base. Each other number costs one read.
        """
        known = {pull['number']: pull for pull in closed}
        found = {}
        for number in dict.fromkeys(numbers):
            if number in known:
                if known[number]['merged']:
                    found[number] = known[number]['base']
                continue
            try:
                pull = self._call('GET', f'{self.api}/pulls/{number}')
            except urllib.error.HTTPError as exc:
                if exc.code == 404:  # A listed number may be missing or name an issue.
                    continue
                raise
            if pull.get('merged') is True:
                found[number] = pull['base']['ref']
        return found

    def _comment(self, action: Action) -> None:
        number = action['issue']
        comment = action['comment']
        if not has_proof_comment(comment, self.comments(number)):
            self._call('POST', f'{self.base}/{number}/comments', {'body': comment})

    def _with_links(self, issue: dict) -> dict:
        """`issue` plus `blocked_by`: the issues that block it, read only when it has any and is not closed.

        The summary's `blocked_by` counts open blockers only; `total_blocked_by` includes closed ones.
        The sync compares the links of open issues only (`_fact_requires`) and never reopens an issue,
        so the links of a closed issue decide nothing: one read saved for each.
        """
        summary = issue.get('issue_dependencies_summary') or {}
        if issue.get('state') == 'closed' or not (summary.get('total_blocked_by') or summary.get('blocked_by')):
            return issue
        links = self._paged(f"/issues/{issue['number']}/dependencies/blocked_by")
        return {**issue, 'blocked_by': [{'number': b['number'], 'id': b.get('id')} for b in links]}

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
        return list(self._paged(f'/issues/{number}/comments'))

    def with_comments(self, snapshot: Sequence[Issue], numbers: Iterable[int]) -> list[Issue]:
        """`snapshot` with `ubiq_comments` added to the issues in `numbers`, for `_fact_comment`."""
        wanted = set(numbers)
        read = [i['number'] for i in snapshot if i['number'] in wanted]
        comments = iter(self._each(self.comments, read))
        return [{**i, 'ubiq_comments': next(comments)} if i['number'] in wanted else i for i in snapshot]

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
