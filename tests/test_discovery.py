"""Repository layout discovery and non-destructive grouped initialization."""

import json
import re

import yaml

from ubiq.cli import main


def write(root, name, body=''):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body)
    return path


def test_discover_groups_assets_and_distinguishes_context_evidence(tmp_path, capsys):
    sources = {
        'skills/review/SKILL.md': '---\nname: review\n---\nReview changes.',
        '.cursor/rules/style.mdc': '---\ndescription: Style\n---\nUse plain names.',
        'packages/billing/scripts/check.py': 'print("ok")',
        'scripts/hooks/post-commit': '#!/bin/sh\ntrue',
        'src/ordering/GLOSSARY.md': '# Ordering\n',
        'src/billing/invoice.py': '',
        'src/shared/types.py': '',
        'node_modules/pkg/scripts/no.sh': '',
        '.git/hooks/no': '',
        'dist/scripts/no.sh': '',
    }
    for name, body in sources.items():
        write(tmp_path, name, body)
    external = tmp_path.parent / (tmp_path.name + '-external')
    write(external, 'scripts/no.sh')
    (tmp_path / 'external').symlink_to(external, target_is_directory=True)
    assert main(['discover', '--root', str(tmp_path), '--json']) == 0
    result = json.loads(capsys.readouterr().out)
    assert result['groups']['skills/review']['skills'] == ['skills/review/SKILL.md']
    assert result['groups']['packages/billing/scripts']['scripts'] == ['packages/billing/scripts/check.py']
    assert result['groups']['scripts/hooks']['hooks'] == ['scripts/hooks/post-commit']
    assert result['groups']['.cursor/rules']['rules'] == ['.cursor/rules/style.mdc']
    assert {c['path']: c['evidence'] for c in result['contexts']} == {
        'packages/billing': 'directory', 'src/billing': 'directory',
        'src/ordering': 'glossary',
    }
    assert not (tmp_path / '.ubiq').exists()
    assert all('no' not in p for group in result['groups'].values() for paths in group.values() for p in paths)


def test_init_preserves_existing_metadata_and_refuses_collisions(tmp_path, capsys):
    write(tmp_path, 'scripts/check.sh', 'true')
    prior = write(tmp_path, '.ubiq/discovery.json', '{"keep": true}')
    assert main(['init', '--root', str(tmp_path)]) == 1
    assert prior.read_text() == '{"keep": true}'
    assert not (tmp_path / 'ubiq.yaml').exists()


def test_discover_respects_config_ignore_and_does_not_invent_contexts(tmp_path, capsys):
    write(tmp_path, 'ubiq.yaml', 'ignore: [private/**]\n')
    write(tmp_path, 'private/scripts/secret.py')
    write(tmp_path, 'scripts/setup.sh')
    write(tmp_path, 'src/utils/helper.py')
    assert main(['discover', '--root', str(tmp_path), '--json']) == 0
    result = json.loads(capsys.readouterr().out)
    assert list(result['groups']) == ['scripts']
    assert result['contexts'] == []


def test_init_includes_existing_domain_glossaries_as_scan_roots(tmp_path, capsys):
    write(tmp_path, 'services/billing/GLOSSARY.md', '# Billing\n')
    write(tmp_path, 'GLOSSARY-MAP.md', '# Contexts\n')
    assert main(['init', '--root', str(tmp_path)]) == 0
    config = yaml.safe_load((tmp_path / 'ubiq.yaml').read_text())
    assert 'services/billing/GLOSSARY.md' in config['docs']
    assert 'GLOSSARY-MAP.md' in config['docs']
    report = json.loads((tmp_path / '.ubiq/discovery.json').read_text())
    assert report['contexts'] == [{'path': 'services/billing', 'evidence': 'glossary'}]


def test_schema_proposals_follow_file_metadata_and_keep_mixed_formats_separate(tmp_path, capsys):
    write(tmp_path, 'src/billing/glossary/invoice.md',
          '---\nterm: Invoice\nns: billing\naliases: [Bill]\nid: BILL-1\n---\nA payment request.')
    write(tmp_path, 'src/billing/glossary/payment.md',
          '---\ntitle: Payment\n---\nMoney received.')
    write(tmp_path, 'src/billing/glossary/account.md',
          '---\nentity: Account\n---\nA customer account.')
    write(tmp_path, 'skills/review/SKILL.md', '---\nname: review\n---\nReview changes.')
    write(tmp_path, 'scripts/setup.sh', '#!/bin/sh\ntrue')
    assert main(['discover', '--root', str(tmp_path), '--json']) == 0
    report = json.loads(capsys.readouterr().out)
    by_file = {source: schema for schema in report['schemas'] for source in schema['files']}
    invoice = by_file['src/billing/glossary/invoice.md']
    assert invoice['term_field'] == 'term'
    assert invoice['ns'] == 'billing' and invoice['namespace_evidence'] == 'frontmatter'
    assert invoice['fields'] == ['aliases', 'id', 'ns', 'term']
    payment = by_file['src/billing/glossary/payment.md']
    assert payment['term_field'] == 'title'
    assert payment['ns'] == 'billing' and payment['namespace_evidence'] == 'directory-candidate'
    assert by_file['src/billing/glossary/account.md']['term_field'] is None
    assert by_file['skills/review/SKILL.md']['term_field'] == 'name'
    assert by_file['scripts/setup.sh']['storage'] == 'overlay'
    assert by_file['scripts/setup.sh']['name_source'] == 'relative_path'
    assert not (tmp_path / 'ubiq.yaml').exists()


def test_init_keeps_existing_grouped_glossary_out_of_asset_classification(tmp_path, capsys):
    write(tmp_path, '.ubiq/glossary/rules/style.md', '---\nterm: style\nns: rule\n---\nNaming style.')
    assert main(['init', '--root', str(tmp_path)]) == 0
    capsys.readouterr()
    assert main(['check', '--root', str(tmp_path), '--json']) == 0
    result = json.loads(capsys.readouterr().out)
    assert result['errors'] == 0 and result['terms'] == 1
    report = json.loads((tmp_path / '.ubiq/discovery.json').read_text())
    assert report['groups'] == {}
    assert report['schemas'][0]['ns'] == 'rule'


def test_init_escapes_literal_paths_in_glossary_and_coverage_globs(tmp_path, capsys):
    write(tmp_path, 'skills/review[1]/SKILL.md', '---\nname: review\n---\nReview changes.')
    write(tmp_path, 'scripts/check[1].sh', 'true')
    write(tmp_path, 'services/billing[1]/GLOSSARY.md', '# Billing\n')
    assert main(['init', '--root', str(tmp_path)]) == 0
    capsys.readouterr()
    assert main(['check', '--root', str(tmp_path), '--json']) == 0
    capsys.readouterr()
    config = yaml.safe_load((tmp_path / 'ubiq.yaml').read_text())
    assert 'services/billing[[]1]/GLOSSARY.md' in config['docs']


def _skill(root, path, name):
    write(root, f'{path}/SKILL.md', f'---\nname: {name}\n---\nBody.')


def _starter(root):
    return yaml.safe_load((root / 'ubiq.yaml').read_text())


def test_init_registers_one_glob_for_a_flat_skill_root(tmp_path, capsys):
    for i in range(15):
        _skill(tmp_path, f'skills/skill-{i:02d}', f'skill-{i:02d}')
    assert main(['init', '--root', str(tmp_path)]) == 0
    capsys.readouterr()
    config = _starter(tmp_path)
    assert [r for r in config['glossary'] if isinstance(r, dict)] == [
        {'glob': 'skills/*/SKILL.md', 'term_field': ['name'], 'ns': 'skill'}]
    assert main(['check', '--root', str(tmp_path), '--json']) == 0
    assert json.loads(capsys.readouterr().out)['terms'] == 15


def test_init_uses_a_recursive_glob_when_skill_depths_vary(tmp_path, capsys):
    _skill(tmp_path, 'skills/alpha', 'alpha')
    _skill(tmp_path, 'skills/group/beta', 'beta')
    assert main(['init', '--root', str(tmp_path)]) == 0
    capsys.readouterr()
    globs = [r['glob'] if isinstance(r, dict) else r for r in _starter(tmp_path)['glossary']]
    assert 'skills/**/SKILL.md' in globs
    assert 'skills/*/SKILL.md' not in globs


def _term_names(root, capsys):
    assert main(['terms', '--root', str(root)]) == 0
    return [line.split(' — ')[0] for line in capsys.readouterr().out.splitlines() if ' — ' in line]


def test_init_gives_each_skill_root_its_own_rule_without_double_registration(tmp_path, capsys):
    _skill(tmp_path, 'skills/review', 'review')
    _skill(tmp_path, 'plugins/p/skills/lint', 'lint')
    _skill(tmp_path, 'plugins/p/skills/fmt', 'fmt')
    assert main(['init', '--root', str(tmp_path)]) == 0
    capsys.readouterr()
    config = _starter(tmp_path)
    globs = [r['glob'] for r in config['glossary'] if isinstance(r, dict)]
    assert sorted(globs) == ['plugins/p/skills/*/SKILL.md', 'skills/*/SKILL.md']
    assert main(['check', '--root', str(tmp_path), '--json']) == 0
    assert json.loads(capsys.readouterr().out)['errors'] == 0
    names = _term_names(tmp_path, capsys)
    assert sorted(n for n in names if n.startswith('skill:')) == ['skill:fmt', 'skill:lint', 'skill:review']


def test_init_gives_a_root_level_skill_its_own_rule(tmp_path, capsys):
    _skill(tmp_path, '.', 'solo')
    _skill(tmp_path, 'skills/review', 'review')
    assert main(['init', '--root', str(tmp_path)]) == 0
    capsys.readouterr()
    globs = [r['glob'] for r in _starter(tmp_path)['glossary'] if isinstance(r, dict)]
    assert 'SKILL.md' in globs and 'skills/*/SKILL.md' in globs
    assert main(['check', '--root', str(tmp_path), '--json']) == 0
    assert json.loads(capsys.readouterr().out)['errors'] == 0
    names = _term_names(tmp_path, capsys)
    assert sorted(n for n in names if n.startswith('skill:')) == ['skill:review', 'skill:solo']


def test_init_limits_root_skill_docs_to_the_skills_own_files(tmp_path, capsys):
    write(tmp_path, 'SKILL.md', '---\nname: solo\n---\nBody.')
    _skill(tmp_path, 'review', 'review')
    write(tmp_path, 'review/references/notes.md', 'Notes.')
    write(tmp_path, 'notes/unrelated.md', 'Not a skill.')
    assert main(['init', '--root', str(tmp_path)]) == 0
    capsys.readouterr()
    docs = _starter(tmp_path)['docs']
    assert 'SKILL.md' in docs and 'review/**/*.md' in docs
    assert '**/*.md' not in docs and 'notes/**/*.md' not in docs


def test_init_docs_list_only_guides_and_folders_that_exist(tmp_path, capsys):
    write(tmp_path, 'README.md', '# Project\n')
    _skill(tmp_path, 'skills/review', 'review')
    write(tmp_path, 'skills/review/references/notes.md', 'Notes.')
    assert main(['init', '--root', str(tmp_path)]) == 0
    capsys.readouterr()
    config = _starter(tmp_path)
    assert config['docs'] == ['README.md', '.ubiq/**/*.md', 'skills/**/*.md']
    assert 'historical' not in config


def test_init_writes_historical_only_for_changelogs_that_exist(tmp_path, capsys):
    write(tmp_path, 'RELEASE-NOTES.md', '# Notes\n')
    assert main(['init', '--root', str(tmp_path)]) == 0
    capsys.readouterr()
    assert _starter(tmp_path)['historical'] == ['RELEASE-NOTES.md']


def test_init_sets_slash_delimiter_when_skills_exist(tmp_path, capsys):
    _skill(tmp_path, 'skills/review', 'review')
    assert main(['init', '--root', str(tmp_path)]) == 0
    capsys.readouterr()
    assert _starter(tmp_path)['delimiters'] == [{'pattern': '/', 'only_known': True}]


def test_init_and_check_scan_every_skill_file(tmp_path, capsys):
    write(tmp_path, 'README.md', 'See [[review]].\n')
    _skill(tmp_path, 'skills/review', 'review')
    write(tmp_path, 'skills/review/references/notes.md', 'Notes.')
    _skill(tmp_path, 'plugins/p/skills/lint', 'lint')
    assert main(['init', '--root', str(tmp_path)]) == 0
    init_out = capsys.readouterr().out
    assert re.search(r'scanned (\d+) of (\d+) Markdown files', init_out)
    assert main(['check', '--root', str(tmp_path)]) == 0
    text = capsys.readouterr().out
    scanned = re.search(r'scanned (\d+) of (\d+) Markdown files', text)
    assert scanned and scanned.group(1) == scanned.group(2)
    assert main(['check', '--root', str(tmp_path), '--json']) == 0
    assert set(json.loads(capsys.readouterr().out)) == {
        'terms', 'refs', 'errors', 'warnings', 'diagnostics'}


INVENTORY_SOURCES = {
    'skills/review/SKILL.md': '---\nname: review\n---\nReview changes.',
    'cursor/rules/style.mdc': '---\ntitle: Style\n---\nUse plain names.',
    'rules/policy.mdc': '---\ndescription: Policy\n---\nRule body.',
    'scripts/check.sh': '#!/bin/sh\ntrue',
    'packages/billing/scripts/lib.py': 'x = 1',
    '.githooks/post-commit': '#!/bin/sh\ntrue',
}


def test_init_writes_no_asset_catalog_or_sidecars(tmp_path, capsys):
    for name, body in INVENTORY_SOURCES.items():
        write(tmp_path, name, body)
    assert main(['init', '--root', str(tmp_path)]) == 0
    capsys.readouterr()
    assert not (tmp_path / '.ubiq/catalogs').exists()
    assert not (tmp_path / '.ubiq/overlays').exists()
    config = _starter(tmp_path)
    assert 'catalogs' not in config
    globs = [r['glob'] for r in config['glossary'] if isinstance(r, dict)]
    assert sorted(globs) == ['cursor/rules/style.mdc', 'skills/*/SKILL.md']
    assert main(['check', '--root', str(tmp_path), '--json']) == 0
    for name, body in INVENTORY_SOURCES.items():
        assert (tmp_path / name).read_text() == body


def test_init_keeps_unnamed_assets_as_proposals_in_discovery_json(tmp_path, capsys):
    for name, body in INVENTORY_SOURCES.items():
        write(tmp_path, name, body)
    assert main(['init', '--root', str(tmp_path)]) == 0
    capsys.readouterr()
    assert not (tmp_path / '.ubiq/overlays/assets/rules/rules/policy.mdc.md').exists()
    report = json.loads((tmp_path / '.ubiq/discovery.json').read_text())
    assert report['groups']['scripts']['scripts'] == ['scripts/check.sh']
    assert report['groups']['packages/billing/scripts']['scripts'] == ['packages/billing/scripts/lib.py']
    assert report['groups']['.githooks']['hooks'] == ['.githooks/post-commit']
    assert report['groups']['rules']['rules'] == ['rules/policy.mdc']
    by_file = {source: schema for schema in report['schemas'] for source in schema['files']}
    assert {by_file[s]['storage'] for s in ('scripts/check.sh', '.githooks/post-commit',
                                            'rules/policy.mdc')} == {'overlay'}


def test_discover_groups_command_files_in_the_command_namespace(tmp_path, capsys):
    write(tmp_path, 'commands/deploy.md', '---\ndescription: Deploy\n---\nShip it.')
    write(tmp_path, '.claude/commands/review.md', 'Review it.')
    assert main(['discover', '--root', str(tmp_path), '--json']) == 0
    result = json.loads(capsys.readouterr().out)
    assert result['groups']['commands']['commands'] == ['commands/deploy.md']
    assert result['groups']['.claude/commands']['commands'] == ['.claude/commands/review.md']
    schema = next(s for s in result['schemas'] if 'commands/deploy.md' in s['files'])
    assert (schema['ns'], schema['name_source'], schema['requires_review']) == ('command', 'stem', False)


def test_init_names_commands_by_their_file_stem_with_one_rule_per_folder(tmp_path, capsys):
    write(tmp_path, 'README.md', 'Run /deploy or /command:review.\n')
    write(tmp_path, 'commands/deploy.md', '---\ndescription: Deploy\n---\nShip it.')
    write(tmp_path, 'commands/review.md', 'Review it.')
    write(tmp_path, '.claude/commands/fix.md', 'Fix it.')
    assert main(['init', '--root', str(tmp_path)]) == 0
    capsys.readouterr()
    config = _starter(tmp_path)
    rules = [r for r in config['glossary'] if isinstance(r, dict)]
    assert sorted(rules, key=lambda r: r['glob']) == [
        {'glob': '.claude/commands/*.md', 'term_from': 'stem', 'ns': 'command'},
        {'glob': 'commands/*.md', 'term_from': 'stem', 'ns': 'command'}]
    assert config['delimiters'] == [{'pattern': '/', 'only_known': True}]
    assert 'commands/*.md' in config['docs']
    assert not (tmp_path / '.ubiq/catalogs').exists()
    assert main(['check', '--root', str(tmp_path), '--json']) == 0
    assert json.loads(capsys.readouterr().out)['errors'] == 0
    assert {'command:deploy', 'command:review', 'command:fix'} <= set(_term_names(tmp_path, capsys))
    assert main(['terms', '--refs', 'deploy', '--root', str(tmp_path), '--json']) == 0
    refs = json.loads(capsys.readouterr().out)['references']
    assert [(r['file'], r['raw']) for r in refs] == [('README.md', '/deploy')]


def test_a_command_folders_own_ns_overrides_the_command_namespace(tmp_path, capsys):
    # Frontmatter `ns` beats the rule's `ns`, as for every other record. With a skill
    # present, init's `/` delimiters mean `skill` or `command`, so `/deploy` misses it.
    _skill(tmp_path, 'skills/review', 'review')
    write(tmp_path, 'README.md', 'Run /deploy and /review.\n')
    write(tmp_path, '.claude/commands/deploy.md', '---\nns: ops\n---\nShip it.')
    assert main(['init', '--root', str(tmp_path)]) == 0
    capsys.readouterr()
    assert 'ops:deploy' in _term_names(tmp_path, capsys)
    # No record is left in `command`, so init leaves it out of the delimiter's `ns`
    # and its first check passes with no hand edits.
    assert main(['check', '--root', str(tmp_path), '--json']) == 0
    diagnostics = json.loads(capsys.readouterr().out)['diagnostics']
    assert any(d['code'] == 'W001' and 'ops:deploy' in d['message'] for d in diagnostics)
    assert [d for d in diagnostics if d['code'].startswith('E')] == []
    assert main(['terms', '--refs', 'deploy', '--root', str(tmp_path), '--json']) == 0
    assert json.loads(capsys.readouterr().out)['references'] == []


def test_discover_does_not_file_test_files_as_hooks_or_scripts(tmp_path, capsys):
    write(tmp_path, 'hooks/pre-commit', '#!/bin/sh\ntrue')
    write(tmp_path, 'tests/hooks/test_pre_commit.py', 'def test_hook(): pass')
    write(tmp_path, 'tests/scripts/test_release.py', 'def test_release(): pass')
    assert main(['discover', '--root', str(tmp_path), '--json']) == 0
    groups = json.loads(capsys.readouterr().out)['groups']
    assert list(groups) == ['hooks']


def test_discover_counts_extensionless_executables_under_scripts(tmp_path, capsys):
    write(tmp_path, 'scripts/release', '#!/bin/sh\ntrue').chmod(0o755)
    write(tmp_path, 'scripts/NOTES', 'Not a script.').chmod(0o644)
    assert main(['discover', '--root', str(tmp_path), '--json']) == 0
    groups = json.loads(capsys.readouterr().out)['groups']
    assert groups['scripts']['scripts'] == ['scripts/release']


def test_init_adds_concepts_md_as_a_docs_root(tmp_path, capsys):
    write(tmp_path, 'CONCEPTS.md', '# Concepts\n')
    assert main(['init', '--root', str(tmp_path)]) == 0
    capsys.readouterr()
    assert 'CONCEPTS.md' in _starter(tmp_path)['docs']
