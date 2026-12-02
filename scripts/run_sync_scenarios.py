"""Run this checkout's scenarios and cited tests, and reject execution errors before GitHub sync.

Records prove themselves with tagged scenarios (tests/scenarios) and with the tests they cite in
`checks:` (ubiq.proof). Both run in one pytest session so one results file holds every proof.
"""
from __future__ import annotations

import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def cited_checks(root: Path) -> list[str]:
    """Every test that the synced records cite, so the run includes it."""
    from ubiq.config import load_config
    from ubiq.proof import all_cited
    from ubiq.sync import tracked_kinds_and_records

    cfg = load_config(root)
    if cfg.sync is None:
        return []
    return all_cited(tracked_kinds_and_records(cfg))


def main() -> int:
    results = Path(sys.argv[1])
    checks = cited_checks(Path.cwd())
    junit = results.with_suffix('.xml')
    results.unlink(missing_ok=True)
    junit.unlink(missing_ok=True)
    status = subprocess.run(
        [sys.executable, '-m', 'pytest', 'tests/scenarios', *checks, '-q', '-p', 'ubiq.pytest_plugin',
         '--ubiq-results', str(results), '--junitxml', str(junit)], check=False,
    ).returncode
    try:
        report = json.loads(results.read_text(encoding='utf-8'))
        suite = ET.parse(junit).getroot()
        failures = list(suite.iter('failure'))
        errors = next(suite.iter('error'), None) is not None
        # Older result plugins report an unbound Gherkin step as a failed call.
        missing_step = any(
            failure.get('message', '').partition(':')[0].endswith('StepDefinitionNotFoundError')
            for failure in failures
        )
        failed_scenarios = (sum(item.get('outcome') == 'failed' for item in report['results'])
                            + sum(item.get('outcome') == 'failed' for item in report.get('checks', [])))
        valid = (status in (0, 1) and not errors and not missing_step and not report.get('execution_error', False)
                 and len(failures) == failed_scenarios
                 and ((status == 0 and not failures) or (status == 1 and failures)))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, ET.ParseError):
        valid = False
    if not valid:
        print('scenario execution failed; sync was not run', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
