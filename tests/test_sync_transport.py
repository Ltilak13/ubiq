"""The GitHub transport waits out secondary rate limits and keeps the body of other errors."""
import io
import urllib.error
import urllib.request

import pytest

from ubiq import sync

URL = 'https://api.github.com/repos/o/r/issues'


def _http_error(code, body, headers=None):
    return urllib.error.HTTPError(URL, code, 'Forbidden', headers or {}, io.BytesIO(body.encode()))


def _script(monkeypatch, *outcomes):
    """Make urlopen return or raise each outcome in turn, and record the waits."""
    calls, waits = [], []
    queue = list(outcomes)

    def fake_urlopen(request, timeout):
        calls.append(request.full_url)
        outcome = queue.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return io.BytesIO(outcome.encode())

    monkeypatch.setattr(urllib.request, 'urlopen', fake_urlopen)
    monkeypatch.setattr(sync.time, 'sleep', waits.append)
    return calls, waits


def test_secondary_rate_limit_waits_then_succeeds(monkeypatch):
    limited = _http_error(403, '{"message": "You have exceeded a secondary rate limit."}',
                          {'Retry-After': '7'})
    calls, waits = _script(monkeypatch, limited, '[1, 2]')

    assert sync._urllib_transport('GET', URL, '') == [1, 2]
    assert len(calls) == 2
    assert waits == [7.0]


def test_other_forbidden_raises_with_the_body(monkeypatch):
    calls, waits = _script(monkeypatch, _http_error(403, '{"message": "Resource not accessible"}'))

    with pytest.raises(urllib.error.HTTPError) as caught:
        sync._urllib_transport('GET', URL, '')
    assert caught.value.code == 403
    assert 'Resource not accessible' in str(caught.value)
    assert len(calls) == 1
    assert waits == []
