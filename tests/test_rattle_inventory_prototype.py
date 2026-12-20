"""The Rattle inventory prototype maps every part of its record: each type, error, function, rule, and scenario."""

import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
RECORD = ROOT / 'docs/research/prototypes/markdown-compiler/inventory.md'
README = ROOT / 'docs/research/prototypes/rattle-inventory/README.md'


def record_parts():
    text = RECORD.read_text(encoding='utf-8')
    _, front, body = text.split('---\n', 2)
    meta = yaml.safe_load(front)
    parts = [f'`state: {meta["state"]}`']
    for section, label in [('types', 'type'), ('errors', 'error'), ('functions', 'function'),
                           ('instances', 'instance')]:
        parts += [f'{label} `{name}`' for name in meta[section]]
    rules = body.split('\n## Rules\n', 1)[1].split('\n## ', 1)[0]
    parts += [f'rule: {line[2:]}' for line in rules.splitlines() if line.startswith('- ')]
    parts += re.findall(r'^### (Scenario: .+)$', body, flags=re.MULTILINE)
    return parts


def mapped_parts():
    section = README.read_text(encoding='utf-8').split('\n## Mapping\n', 1)[1].split('\n## ', 1)[0]
    rows = [line for line in section.splitlines() if line.startswith('| ')][2:]
    return [row.split(' | ', 1)[0].removeprefix('| ') for row in rows]


@pytest.mark.repo
def test_each_part_of_the_record_has_a_row():
    cells = mapped_parts()
    missing = [part for part in record_parts()
               if not any(cell == part or cell.startswith(part + ' ') for cell in cells)]
    assert missing == []
