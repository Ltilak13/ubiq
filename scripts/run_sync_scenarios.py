"""Run this checkout's scenarios and cited tests, and reject execution errors before GitHub sync.

Records prove themselves with tagged scenarios (tests/scenarios) and with the tests they cite in
`checks:` (ubiq.proof). Both run in one pytest session so one results file holds every proof.
The session runs on every core with pytest-xdist; the plugin collects the workers' reports.
"""
from __future__ import annotations

import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from ubiq.config import load_config
from ubiq.index import Index
from ubiq.proof import all_cited, is_test
from ubiq.tracking.sync import tracked_kinds_and_records


def cited_checks(root: Path) -> list[str]:
    """Every test that the synced records cite, so the run includes it. A formal citation
    (`tla:specs/x.tla#Name`) is no pytest node id, so pytest never gets one."""
    cfg = load_config(root)
    if cfg.sync is None:
        return []
    return [node for node in all_cited(tracked_kinds_and_records(Index(cfg))) if is_test(node)]


def portable(report: dict, root: Path) -> dict:
    """`report` with each feature path relative to `root`, so another checkout of the commit can use it.

    The plugin writes absolute paths, and `--results` drops a result whose path is outside its
    root. CI caches the file by commit and restores it in a job that checks the commit out elsewhere.
    """
    root = root.resolve()
    for item in report['results']:
        feature = Path(item.get('feature') or '')
        if feature.is_absolute() and feature.resolve().is_relative_to(root):
            item['feature'] = feature.resolve().relative_to(root).as_posix()
    return report


def main() -> int:
    results = Path(sys.argv[1])
    checks = cited_checks(Path.cwd())
    junit = results.with_suffix('.xml')
    results.unlink(missing_ok=True)
    junit.unlink(missing_ok=True)
    status = subprocess.run(
        [sys.executable, '-m', 'pytest', 'tests/scenarios', *checks, '-q', '-n', 'auto', '--dist', 'worksteal',
         '-p', 'ubiq.pytest_plugin', '--ubiq-results', str(results), '--junitxml', str(junit)], check=False,
    ).returncode
    try:
        report = json.loads(results.read_text(encoding='utf-8'))
        suite = ET.parse(junit).getroot()
        failures = list(suite.iter('failure'))
        errors = next(suite.iter('error'), None) is not None
        failed_scenarios = (sum(item.get('outcome') == 'failed' for item in report['results'])
                            + sum(item.get('outcome') == 'failed' for item in report.get('checks', [])))
        valid = (status in (0, 1) and not errors and not report.get('execution_error', False)
                 and len(failures) == failed_scenarios
                 and ((status == 0 and not failures) or (status == 1 and failures)))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, ET.ParseError):
        valid = False
    if not valid:
        print('scenario execution failed; sync was not run', file=sys.stderr)
        return 1
    results.write_text(json.dumps(portable(report, Path.cwd()), indent=2) + '\n', encoding='utf-8')
    return 0


if __name__ == '__main__':
    sys.exit(main())
