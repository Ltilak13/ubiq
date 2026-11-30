"""The `runtime` marker: run a test only where a feature's declared runtime is met.

    @pytest.mark.runtime(python=">=3.11", extra="jsonpath", module="jsonpath_ng")

The keywords are those of `ubiq.support.unmet`; an unmet requirement skips the
test with the same actionable message a user would see.
"""

import re

import pytest

from ubiq.support import skip_reason

_config = None


def pytest_configure(config):
    global _config
    _config = config
    config.addinivalue_line(
        "markers",
        "runtime(python=None, extra=None, module=None, feature=None): skip unless the "
        "declared Python version, pip extra, or module is available")


def pytest_runtest_setup(item):
    for marker in item.iter_markers("runtime"):
        reason = skip_reason(*marker.args, **marker.kwargs)
        if reason:
            pytest.skip(reason)


@pytest.hookimpl(tryfirst=True, optionalhook=True)
def pytest_bdd_apply_tag(tag, function):
    """Register each `@AC<n>` Gherkin tag as a marker before pytest-bdd applies it.

    The tags are criterion numbers that vary by feature, so they cannot be a
    fixed list. Returning None leaves pytest-bdd to apply the marker.
    """
    if _config is not None and re.fullmatch(r"AC\d+", tag):
        _config.addinivalue_line("markers", f"{tag}: acceptance criterion {tag[2:]}")
