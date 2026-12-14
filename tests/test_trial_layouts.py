"""A first `ubiq init` and `ubiq check` on the five skills-repository trial layouts.

Each fixture keeps only the layout of one trial repository from the init-apply plan:
where its skills, commands, references, scripts, and manifests live, and the slash
references that broke the first run. No file content comes from those repositories.
"""

import json

import pytest

from ubiq.cli import main


def _skill(name):
    return f'---\nname: {name}\ndescription: Does {name}.\n---\nBody.\n'


def _command(text='Run it.'):
    return f'---\ndescription: A command.\n---\n{text}\n'


MANIFEST = '{"name": "bundle", "version": "1.0.0"}\n'

LAYOUTS = {
    # Flat skills plus commands, one command and one skill sharing a name.
    'claude-bughunter': {
        'README.md': 'Start with /recon, then /web3-audit.\n',
        'CLAUDE.md': 'Use /hunt for a full pass.\n',
        'skills/recon/SKILL.md': _skill('recon'),
        'skills/web3-audit/SKILL.md': _skill('web3-audit'),
        'skills/xss/SKILL.md': _skill('xss'),
        'commands/hunt.md': _command('Run /recon and /xss.'),
        'commands/web3-audit.md': _command('Load /web3-audit.'),
        '.claude-plugin/plugin.json': MANIFEST,
        'docs/index.md': '# Index\n',
    },
    # Flat skills with per-skill references, prompts, and scripts; many manifests.
    'superpowers': {
        'README.md': 'Use /brainstorming before /tdd.\n',
        'skills/brainstorming/SKILL.md': _skill('brainstorming'),
        'skills/brainstorming/prompts/reviewer.md': 'Review the design.\n',
        'skills/tdd/SKILL.md': _skill('tdd'),
        'skills/tdd/references/anti-patterns.md': 'Avoid mocks.\n',
        'skills/tdd/scripts/run.sh': '#!/bin/sh\ntrue\n',
        '.claude-plugin/plugin.json': MANIFEST,
        '.cursor-plugin/plugin.json': MANIFEST,
        'gemini-extension.json': MANIFEST,
    },
    # One skill with many references, commands, and per-harness prompt copies.
    'diagram-design': {
        'README.md': 'Run /diagram-design:export-diagram or /export-diagram.\n',
        'CHANGELOG.md': '# Changelog\n',
        'skills/diagram-design/SKILL.md': _skill('diagram-design'),
        'skills/diagram-design/references/type-flow.md': 'Flow diagrams.\n',
        'skills/diagram-design/references/type-tree.md': 'Tree diagrams.\n',
        'commands/export-diagram.md': _command(),
        'commands/import-diagram.md': _command(),
        'prompts/export-diagram.md': 'Export the diagram.\n',
        '.claude-plugin/plugin.json': MANIFEST,
        '.codex-plugin/plugin.json': MANIFEST,
    },
    # One skill with routed references, a script engine, and a concepts glossary.
    'last30days-skill': {
        'README.md': 'Ask /last30days about a topic.\n',
        'CONCEPTS.md': '# Concepts\n\n## Source\n\nWhere a post came from.\n',
        'skills/last30days/SKILL.md': _skill('last30days'),
        'skills/last30days/references/routing.md': 'Route the query.\n',
        'skills/last30days/references/sources.md': 'List the sources.\n',
        'skills/last30days/scripts/last30days.py': 'print("run")\n',
        'skills/last30days/scripts/lib/util.py': 'X = 1\n',
        'docs/solutions/rate-limits.md': '# Rate limits\n',
        '.claude-plugin/plugin.json': MANIFEST,
        'gemini-extension.json': MANIFEST,
    },
    # Skills under plugins, names with a double colon, and a marketplace manifest.
    'stitch-skills': {
        'README.md': 'Use stitch::design-md, then /stitch::loop.\n',
        'plugins/stitch/plugin.json': MANIFEST,
        'plugins/stitch/skills/design-md/SKILL.md': _skill('stitch::design-md'),
        'plugins/stitch/skills/design-md/README.md': 'About design-md.\n',
        'plugins/stitch/skills/loop/SKILL.md': _skill('stitch::loop'),
        'plugins/stitch/skills/loop/references/baton.md': 'Pass the baton.\n',
        'plugins/stitch/skills/loop/scripts/fetch.sh': '#!/bin/sh\ntrue\n',
        'plugins/remotion/plugin.json': MANIFEST,
        'plugins/remotion/skills/remotion/SKILL.md': _skill('remotion'),
        '.agents/plugins/marketplace.json': '{"plugins": [{"name": "stitch"}]}\n',
    },
}


def _write(root, files):
    for name, body in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body)


def _skill_and_command_docs(files):
    """The Markdown files of each skill's folder and each command: what the first check must scan."""
    folders = tuple(name[:-len('SKILL.md')] for name in files if name.endswith('SKILL.md'))
    return {name for name in files if name.endswith('.md')
            and (name.startswith(folders) or name.startswith('commands/'))}


@pytest.mark.parametrize('layout', sorted(LAYOUTS))
def test_first_init_and_check_scan_every_skill_and_command(layout, tmp_path, capsys):
    files = LAYOUTS[layout]
    _write(tmp_path, files)
    named = sum(name.endswith('SKILL.md') or name.startswith('commands/') for name in files)

    assert main(['init', '--root', str(tmp_path)]) == 0
    capsys.readouterr()
    assert main(['check', '--root', str(tmp_path), '--json']) == 0
    result = json.loads(capsys.readouterr().out)
    assert result['errors'] == 0, result['diagnostics']
    assert result['terms'] >= named

    assert main(['explain', '--root', str(tmp_path), '--json']) == 0
    scanned = {item['file'] for item in json.loads(capsys.readouterr().out)['files'] if item['scanned']}
    assert _skill_and_command_docs(files) <= scanned


def _uses(root, query, capsys):
    assert main(['terms', '--refs', query, '--root', str(root), '--json']) in (0, 1)
    return sorted((r['file'], r['raw']) for r in json.loads(capsys.readouterr().out)['references'])


def test_a_name_shared_by_a_skill_and_a_command_resolves_once_to_the_skill(tmp_path, capsys):
    # Claude Code runs the skill when a skill and a command share a name:
    # https://code.claude.com/docs/en/skills#resolve-skills-that-share-a-name
    _write(tmp_path, LAYOUTS['claude-bughunter'])
    assert main(['init', '--root', str(tmp_path)]) == 0
    capsys.readouterr()
    uses = [('README.md', '/web3-audit'), ('commands/web3-audit.md', '/web3-audit')]
    assert _uses(tmp_path, 'web3-audit', capsys) == uses
    assert _uses(tmp_path, 'skill:web3-audit', capsys) == uses
    assert _uses(tmp_path, 'command:web3-audit', capsys) == []
    (tmp_path / 'README.md').write_text('Start with /recon, then /command:web3-audit.\n')
    assert _uses(tmp_path, 'command:web3-audit', capsys) == [('README.md', '/command:web3-audit')]
