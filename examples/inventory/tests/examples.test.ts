import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { cpSync, existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { openInventory } from '../src/inventory.js';
import { bindings, type Binding } from '../scripts/bindings.js';
import {
  checkRequirements, discoverTables, ownedBy, expectedScenarios, main, missingBindings, parseExamples, renderFeature, runExample, targetOf,
  verifyExamplesRun,
} from '../scripts/examples.js';

const FILE = 'specs/release-examples.md';
const RELEASE = 'REQ-RELEASE: Repeated release succeeds without changing stock.';
const table = (...rows: string[]) => ['| Example | Requirement | Stock | Steps | Result | Units left |', '| --- | --- | --- | --- | --- | --- |', ...rows].join('\n');
const row = (name: string, stock: string, steps: string, result: string, units: string, cite = RELEASE) =>
  `| ${name} | ${cite} | ${stock} | ${steps} | ${result} | ${units} |`;
const run = (markdown: string, registry: Record<string, Binding> = bindings) => {
  const { examples } = parseExamples(FILE, markdown);
  return examples.flatMap((example) => runExample(FILE, example, () => openInventory(), registry));
};
const REPEAT = row('Repeat', 'widget 5', 'reserve r1 widget 3; release r1; release r1', 'ok', '5');

test('the committed examples hold against the service and agree with their requirements', () => {
  const { examples, problems } = parseExamples(FILE, readFileSync(FILE, 'utf8'));
  assert.deepEqual(problems, []);
  assert.ok(examples.length >= 3);
  assert.deepEqual(examples.flatMap((example) => runExample(FILE, example, () => openInventory(), bindings)), []);
  assert.deepEqual(checkRequirements('.', FILE, examples), []);
  assert.deepEqual(discoverTables('.'), [FILE]);
});

test('a changed expected result fails on the old service at the table row', () => {
  const problems = run(['', table(row('Repeat', 'widget 5', 'reserve r1 widget 3; release r1; release r1', 'already_released', '5'))].join('\n'));
  assert.equal(problems.length, 1);
  assert.match(problems[0]!.message, /step 3 \(release r1\): expected the result already_released, observed ok/);
  assert.equal(problems[0]!.line, 4);
});

test('every step is checked, not only the last: a middle step that fails is reported even when the last one passes', () => {
  const problems = run(table(row('Hidden', 'widget 5', 'reserve r1 widget 9; reserve r2 widget 1', 'ok', '4')));
  assert.equal(problems.length, 1);
  assert.match(problems[0]!.message, /step 1 \(reserve r1 widget 9\): expected the result ok, observed insufficient_stock/);
  assert.deepEqual(run(table(row('Named', 'widget 5', 'reserve r1 widget 9 => insufficient_stock; reserve r2 widget 1', 'ok', '4'))), []);
  assert.match(run(table(row('Wrong', 'widget 5', 'reserve r1 widget 9 => duplicate_reservation; reserve r2 widget 1', 'ok', '4')))[0]!.message,
    /step 1.*expected the result duplicate_reservation, observed insufficient_stock/);
});

test('a wrong result named on a middle step fails at that step and no other', () => {
  const problems = run(table(row('Middle', 'widget 5', 'reserve r1 widget 3; reserve r2 widget 9 => unknown_item; release r1', 'ok', '5')));
  assert.equal(problems.length, 1);
  assert.match(problems[0]!.message, /step 2 \(reserve r2 widget 9\): expected the result unknown_item, observed insufficient_stock/);
});

test('every table of a file is parsed, so a second table is run and reported', () => {
  const two = [table(REPEAT), '', 'Text between.', '', table(row('Second', 'widget 5', 'release missing', 'ok', '5'))].join('\n');
  const { examples, problems } = parseExamples(FILE, two);
  assert.deepEqual(examples.map((example) => example.name), ['Repeat', 'Second']);
  assert.deepEqual(problems, []);
  const failures = run(two);
  assert.equal(failures.length, 1);
  assert.match(failures[0]!.message, /"Second", step 1.*expected the result ok, observed unknown_reservation/);
  assert.match(parseExamples(FILE, [table(REPEAT), '', table(REPEAT)].join('\n')).problems[0]!.message, /used twice/);
});

test('a requirement that the table owns and no row cites is a disagreement at each of its sentences', () => {
  const root = copy();
  try {
    const owned = ownedBy(readFileSync(join(root, FILE), 'utf8'));
    assert.deepEqual(owned, ['REQ-RELEASE']);
    const reserve = parseExamples(FILE, table(row('Only reserve', 'widget 5', 'reserve r1 widget 1', 'ok', '4',
      'REQ-RESERVE: The service reserves units from an item.'))).examples;
    const problems = checkRequirements(root, FILE, reserve, owned).map((problem) => `${problem.file}:${problem.line}`);
    assert.deepEqual(problems, ['requirements/release.md:8', 'requirements/release.md:9', 'requirements/release.md:10', 'requirements/release.md:11']);
    assert.match(checkRequirements(root, FILE, [], [])[0]!.message, /names no requirement that it owns/);
    assert.match(checkRequirements(root, FILE, [], ['REQ-NOPE'])[0]!.message, /owns REQ-NOPE/);
    const table2 = readFileSync(join(root, FILE), 'utf8').replace(/\| Release and repeat[^\n]*\n/, '').replace(/\| Reject[^\n]*\n/, '').replace(/\| Keep[^\n]*\n/, '');
    writeFileSync(join(root, FILE), `${table2}| Only reserve | REQ-RESERVE: The service reserves units from an item. | widget 5 | reserve r1 widget 1 | ok | 4 |\n`);
    assert.equal(main([], root), 1);
  } finally { rmSync(root, { recursive: true, force: true }); }
});

test('a line of two sentences is cited sentence by sentence', () => {
  const root = copy();
  try {
    const release = join(root, 'requirements/release.md');
    writeFileSync(release, readFileSync(release, 'utf8').replace('Repeated release succeeds without changing stock.', 'Repeated release succeeds. Stock stays the same.'));
    const { examples } = parseExamples(FILE, readFileSync(join(root, FILE), 'utf8'));
    const messages = checkRequirements(root, FILE, examples).map((problem) => problem.message);
    assert.equal(messages.length, 3);
    assert.match(messages.join('\n'), /Stock stays the same\..*no example/);
  } finally { rmSync(root, { recursive: true, force: true }); }
});

test('a rewrite that returns the right error and restores stock again fails the units column of the table', () => {
  const faulty: Record<string, Binding> = {
    ...bindings,
    release: (service, [reservationId]) => {
      const first = service.release({ reservationId });
      service.sqlite.prepare('UPDATE items SET available = available + 3').run();
      return first.ok && reservationId === 'r1' ? { ok: false, error: 'duplicate_reservation' } : first;
    },
  };
  const problems = run(table(row('Release', 'widget 5', 'reserve r1 widget 3; release r1', 'duplicate_reservation', '5')), faulty);
  assert.equal(problems.length, 1);
  assert.match(problems[0]!.message, /expected 5 units left of widget, observed 8/);
});

test('the item and its units come from the row: another item runs and reports with its own name', () => {
  assert.deepEqual(run(table(row('Gadgets', 'gadget 2', 'reserve r1 gadget 2; release r1', 'ok', '2'))), []);
  assert.match(run(table(row('Gadgets', 'gadget 2', 'reserve r1 gadget 2', 'ok', '2')))[0]!.message, /expected 2 units left of gadget, observed 0/);
});

test('an operation with no binding is reported once at its row', () => {
  const { examples } = parseExamples(FILE, table(row('Cancel', 'widget 5', 'cancel r1; cancel r2; toString', 'ok', '5')));
  const problems = missingBindings(FILE, examples, bindings);
  assert.equal(problems.length, 2);
  assert.equal(`${problems[0]!.file}:${problems[0]!.line}`, 'specs/release-examples.md:3');
  assert.match(problems[0]!.message, /"cancel".*no binding.*scripts\/bindings\.ts/);
  assert.match(problems[1]!.message, /"toString"/);
});

test('a malformed row is a problem at its line, not a crash', () => {
  for (const bad of ['| a |', row('a', 'widget 5 junk', 'release r1', 'ok', '5'), row('a', 'widget 5', 'release r1;', 'ok', '5'),
    row('a', 'widget 5', 'release "r1"', 'ok', '5'), row('a', 'widget 5', 'release r1 =>', 'ok', '5'), row('a', 'widget 5', 'release r1', 'ok', '5', 'no id here')])
    assert.equal(parseExamples(FILE, table(bad)).problems[0]?.line, 3, bad);
  assert.match(parseExamples(FILE, table(REPEAT, REPEAT)).problems[0]!.message, /used twice/);
  assert.match(parseExamples(FILE, table(row('a', 'widget 5', 'release r1 => ok', 'ok', '5'))).problems[0]!.message, /last step takes the Result column/);
});

test('the generator renders the table as Gherkin with the result of every step, and follows a changed cell', () => {
  const render = (line: string) => renderFeature(FILE, parseExamples(FILE, table(line)).examples);
  assert.equal(render(row('Repeat', 'widget 5', 'reserve r1 widget 9 => insufficient_stock; release r1', 'unknown_reservation', '5')), [
    `# Generated from ${FILE} by scripts/examples.ts. Edit the table, then run npm run examples -- --write.`,
    'Feature: Examples of release-examples', `  # ${RELEASE}`, '  Scenario: Repeat', '    Given item "widget" has 5 available units',
    '    When I run "reserve r1 widget 9"', '    Then the result is "insufficient_stock"',
    '    When I run "release r1"', '    Then the result is "unknown_reservation"', '    And "widget" has 5 units left', ''].join('\n'));
  assert.notEqual(render(row('Repeat', 'widget 5', 'release r1', 'already_released', '5')), render(row('Repeat', 'widget 5', 'release r1', 'ok', '5')));
  assert.equal(targetOf('specs/other-examples.md'), 'features/generated/other-examples.feature');
});

test('a changed requirement sentence is a disagreement even when the trace evidence is refreshed', () => {
  const root = copy();
  try {
    const release = join(root, 'requirements/release.md');
    writeFileSync(release, readFileSync(release, 'utf8').replace('Repeated release succeeds without changing stock.', 'Repeated release fails.'));
    const { examples } = parseExamples(FILE, readFileSync(join(root, FILE), 'utf8'));
    const problems = checkRequirements(root, FILE, examples).map((problem) => `${problem.file}:${problem.line}`);
    assert.deepEqual(problems, ['specs/release-examples.md:20', 'requirements/release.md:10']);
    assert.equal(main(['--write'], root), 1);
    assert.equal(existsSync(join(root, 'features/generated/release-examples.feature')), false);
  } finally { rmSync(root, { recursive: true, force: true }); }
});

test('a requirement sentence that no example cites, and a requirement the trace does not declare, are reported', () => {
  const root = copy();
  try {
    const release = join(root, 'requirements/release.md');
    writeFileSync(release, `${readFileSync(release, 'utf8')}A reservation that is released keeps its identifier.\n`);
    const { examples } = parseExamples(FILE, readFileSync(join(root, FILE), 'utf8'));
    const [missing] = checkRequirements(root, FILE, examples);
    assert.equal(`${missing!.file}:${missing!.line}`, 'requirements/release.md:12');
    assert.match(missing!.message, /A reservation that is released keeps its identifier\..*no example of specs\/release-examples\.md cites/);
    const unknown = parseExamples(FILE, table(row('Repeat', 'widget 5', 'release r1', 'ok', '5', 'REQ-NOPE: Anything.'))).examples;
    assert.match(checkRequirements(root, FILE, unknown)[0]!.message, /REQ-NOPE, which \.ubiq\/trace\.json does not declare/);
  } finally { rmSync(root, { recursive: true, force: true }); }
});

function copy(): string {
  const root = mkdtempSync(join(tmpdir(), 'examples-'));
  for (const path of ['specs', 'requirements', '.ubiq']) cpSync(path, join(root, path), { recursive: true });
  return root;
}

test('a stale generated file fails the check, --write fixes it, and a second write edits nothing', () => {
  const root = copy();
  try {
    const target = join(root, 'features/generated/release-examples.feature');
    assert.equal(main([], root), 1);
    assert.equal(existsSync(target), false);
    assert.equal(main(['--write'], root), 0);
    const first = readFileSync(target, 'utf8');
    assert.equal(main([], root), 0);
    assert.equal(main(['--write'], root), 0);
    assert.equal(readFileSync(target, 'utf8'), first);
    writeFileSync(target, `${first}# hand edit\n`);
    assert.equal(main([], root), 1);
    assert.equal(readFileSync(target, 'utf8'), `${first}# hand edit\n`);
    writeFileSync(target, first);
    writeFileSync(join(root, FILE), readFileSync(join(root, FILE), 'utf8').replace('| ok | 5 |', '| ok | 4 |'));
    assert.equal(main(['--write'], root), 1);
    assert.equal(readFileSync(target, 'utf8'), first);
  } finally { rmSync(root, { recursive: true, force: true }); }
});

test('any table of specs/ is found and generates its own file, and a generated file with no table fails', () => {
  const root = copy();
  try {
    const other = readFileSync(join(root, FILE), 'utf8').replace('# Release examples', '# More examples').replaceAll('widget', 'gadget');
    writeFileSync(join(root, 'specs/more-examples.md'), other);
    writeFileSync(join(root, 'specs/notes.md'), '# Notes without a table\n');
    assert.deepEqual(discoverTables(root), ['specs/more-examples.md', FILE]);
    assert.equal(main(['--write'], root), 0);
    assert.match(readFileSync(join(root, 'features/generated/more-examples.feature'), 'utf8'), /item "gadget" has 5 available units/);
    rmSync(join(root, 'specs/more-examples.md'));
    assert.equal(main([], root), 1);
  } finally { rmSync(root, { recursive: true, force: true }); }
});

test('an unbound operation stops the run with exit 1 and writes nothing', () => {
  const root = copy();
  try {
    writeFileSync(join(root, FILE), readFileSync(join(root, FILE), 'utf8').replace('release missing', 'cancel missing'));
    assert.equal(main(['--write'], root), 1);
    assert.equal(existsSync(join(root, 'features/generated/release-examples.feature')), false);
  } finally { rmSync(root, { recursive: true, force: true }); }
});

/** The messages of a cucumber run of one feature file, the way scripts/check.ts reads them. */
function cucumber(root: string, feature: string): Parameters<typeof verifyExamplesRun>[1] {
  const report = join(root, 'run.ndjson');
  spawnSync(process.execPath, ['--import', 'tsx', 'node_modules/@cucumber/cucumber/bin/cucumber.js', '--import', 'features/steps/*.ts',
    '--format', `message:${report}`, feature], { encoding: 'utf8' });
  return readFileSync(report, 'utf8').trim().split('\n').map((line) => JSON.parse(line));
}

test('cucumber parses and runs the generated file, and a step that fails in it fails the verification', () => {
  const root = mkdtempSync(join(tmpdir(), 'examples-run-'));
  try {
    const expected = expectedScenarios('.');
    assert.deepEqual(expected.map((scenario) => scenario.name), ['Release and repeat the release', 'Reject an unknown reservation', 'Keep a released reservation ID in use']);
    verifyExamplesRun(expected, cucumber(root, 'features/generated/release-examples.feature'));
    const broken = join(root, 'broken.feature');
    writeFileSync(broken, readFileSync('features/generated/release-examples.feature', 'utf8').replace('And "widget" has 5 units left', 'And "widget" has 4 units left'));
    assert.throws(() => verifyExamplesRun(expected, cucumber(root, broken)));
    assert.throws(() => verifyExamplesRun(expected.slice(1), cucumber(root, 'features/generated/release-examples.feature')), /exactly once/);
  } finally { rmSync(root, { recursive: true, force: true }); }
});
