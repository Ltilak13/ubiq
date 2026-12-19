"""A GitHub rate-limit refusal names the quota left and when it resets, not just "Forbidden"."""

import email.message
import urllib.error
import urllib.request

import pytest

from ubiq.tracking.github import GitHub

RESET = 1796615510  # 2026-12-07T03:51:50Z


def refuse(monkeypatch, code, **headers):
    message = email.message.Message()
    for name, value in headers.items():
        message[name.replace("_", "-")] = value

    def urlopen(request, timeout):
        raise urllib.error.HTTPError(request.full_url, code, "Forbidden", message, None)
    monkeypatch.setattr(urllib.request, "urlopen", urlopen)


def test_a_rate_limit_403_names_the_quota_and_the_reset_time(monkeypatch):
    refuse(monkeypatch, 403, x_ratelimit_remaining="0", x_ratelimit_limit="1000",
           x_ratelimit_reset=str(RESET), x_ratelimit_resource="core")
    with pytest.raises(urllib.error.HTTPError) as caught:
        GitHub("o/r", "t").snapshot()
    assert caught.value.code == 403
    text = str(caught.value)
    assert "rate limit" in text and "0 of 1000" in text and "2026-12-07T03:51:50Z" in text


@pytest.mark.parametrize("reset", ["99999999999999", "999999999999999999999", "", "soon"])
def test_a_reset_time_out_of_range_or_unreadable_is_an_unknown_time(monkeypatch, reset):
    refuse(monkeypatch, 403, x_ratelimit_remaining="0", x_ratelimit_limit="1000", x_ratelimit_reset=reset)
    with pytest.raises(urllib.error.HTTPError) as caught:
        GitHub("o/r", "t").snapshot()
    assert "0 of 1000" in str(caught.value) and "resets at an unknown time" in str(caught.value)


def test_a_secondary_rate_limit_names_the_wait(monkeypatch):
    refuse(monkeypatch, 403, retry_after="60")
    with pytest.raises(urllib.error.HTTPError) as caught:
        GitHub("o/r", "t").snapshot()
    assert "rate limit" in str(caught.value) and "60 s" in str(caught.value)


@pytest.mark.parametrize("code, headers", [(403, {"x_ratelimit_remaining": "12"}), (404, {})])
def test_other_refusals_are_unchanged(monkeypatch, code, headers):
    refuse(monkeypatch, code, **headers)
    with pytest.raises(urllib.error.HTTPError) as caught:
        GitHub("o/r", "t").snapshot()
    assert caught.value.code == code and "rate limit" not in str(caught.value)
