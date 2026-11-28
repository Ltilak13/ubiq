"""Run this checkout's scenarios and reject execution errors before GitHub sync."""
from __future__ import annotations

import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def main() -> int:
    results = Path(sys.argv[1])
    junit = results.with_suffix('.xml')
    results.unlink(missing_ok=True)
    junit.unlink(missing_ok=True)
    status = subprocess.run(
        [sys.executable, '-m', 'pytest', 'tests/scenarios', '-q', '-p', 'ubiq.pytest_plugin',
         '--ubiq-results', str(results), '--junitxml', str(junit)], check=False,
    ).returncode
    try:
        report = json.loads(results.read_text(encoding='utf-8'))
        cases = list(ET.parse(junit).getroot().iter('testcase'))
        failures = sum(case.find('failure') is not None for case in cases)
        errors = sum(case.find('error') is not None for case in cases)
        failed_scenarios = sum(item.get('outcome') == 'failed' for item in report['results'])
        valid = (status in (0, 1) and not errors and not report.get('execution_error', False)
                 and failures == failed_scenarios
                 and ((status == 0 and failures == 0) or (status == 1 and failures > 0)))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, ET.ParseError):
        valid = False
    if not valid:
        print('scenario execution failed; sync was not run', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
