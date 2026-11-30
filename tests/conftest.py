"""The `runtime` marker: run a test only where a feature's declared runtime is met.

    @pytest.mark.runtime(python=">=3.11", extra="jsonpath", module="jsonpath_ng")

The keywords are those of `ubiq.support.unmet`; an unmet requirement skips the
test with the same actionable message a user would see.
"""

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
    """Register each Gherkin tag as a marker before pytest-bdd applies it.

    Feature files tag scenarios with free-form identifiers (criteria such as
    `@AC4`, plan steps, scenario and requirement ids), so they cannot be a
    fixed list. Returning None leaves pytest-bdd to apply the marker.
    """
    if _config is not None:
        _config.addinivalue_line("markers", f"{tag}: Gherkin tag")
