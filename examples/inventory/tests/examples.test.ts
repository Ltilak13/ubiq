import assert from 'node:assert/strict';
import { mkdtempSync, mkdirSync, readFileSync, rmSync, writeFileSync, cpSync, existsSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { openInventory } from '../src/inventory.js';
import { bindings, type Binding, type Service } from '../scripts/bindings.js';
import { main, missingBindings, parseExamples, renderFeature, runExample } from '../scripts/examples.js';

const FILE = 'specs/release-examples.md';
const table = (...rows: string[]) => ['| Example | Stock | Steps | Result | Units left |', '| --- | --- | --- | --- | --- |', ...rows].join('\n');
const open = () => openInventory() as unknown as Service & { close(): void };
const run = (markdown: string, registry: Record<string, Binding> = bindings) => {
  const { examples } = parseExamples(FILE, markdown);
  return examples.flatMap((example) => runExample(FILE, example, open, registry));
};
const REPEAT = '| Repeat | widget 5 | reserve r1 widget 3; release r1; release r1 | ok | 5 |';

test('the committed examples hold against the service', () => {
  const { examples, problems } = parseExamples(FILE, readFileSync(FILE, 'utf8'));
  assert.deepEqual(problems, []);
  assert.ok(examples.length >= 3);
  assert.deepEqual(examples.flatMap((example) => runExample(FILE, example, open, bindings)), []);
});

test('a changed expected result fails on the old service at the table row', () => {
  const problems = run(['', table('| Repeat | widget 5 | reserve r1 widget 3; release r1; release r1 | already_released | 5 |')].join('\n'));
  assert.equal(problems.length, 1);
  assert.match(problems[0]!.message, /expected the result already_released, observed ok/);
  assert.equal(problems[0]!.line, 4);
});

test('a rewrite that returns the right error and restores stock again fails the units column', () => {
  const faulty: Record<string, Binding> = {
    ...bindings,
    release: (service, [reservationId]) => {
      const first = service.release({ reservationId });
      const raw = service as unknown as { sqlite: { prepare(sql: string): { run(...args: unknown[]): void } } };
      raw.sqlite.prepare('UPDATE items SET available = available + 3').run();
      return first.ok && reservationId === 'r1' ? { ok: false, error: 'duplicate_reservation' } : first;
    },
  };
  const problems = run(table('| Release | widget 5 | reserve r1 widget 3; release r1 | duplicate_reservation | 5 |'), faulty);
  assert.equal(problems.length, 1);
  assert.match(problems[0]!.message, /expected 5 units left, observed 8/);
});

test('an operation with no binding is reported at its row before any step runs', () => {
  const { examples } = parseExamples(FILE, table('| Cancel | widget 5 | cancel r1 | ok | 5 |'));
  const problems = missingBindings(FILE, examples, bindings);
  assert.equal(problems.length, 1);
  assert.equal(`${problems[0]!.file}:${problems[0]!.line}`, 'specs/release-examples.md:3');
  assert.match(problems[0]!.message, /"cancel".*no binding.*scripts\/bindings\.ts/);
});

test('the generator is a pure function of the table', () => {
  const { examples } = parseExamples(FILE, table(REPEAT));
  const once = renderFeature(FILE, examples);
  assert.equal(renderFeature(FILE, parseExamples(FILE, table(REPEAT)).examples), once);
  assert.match(once, /Then the last result is "ok"/);
});

function copy(): string {
  const root = mkdtempSync(join(tmpdir(), 'examples-'));
  mkdirSync(join(root, 'specs'));
  cpSync(FILE, join(root, FILE));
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
    writeFileSync(join(root, FILE), readFileSync(join(root, FILE), 'utf8').replace('| ok | 5 |', '| ok | 4 |'));
    assert.equal(main(['--write'], root), 1);
    assert.equal(readFileSync(target, 'utf8'), first);
  } finally { rmSync(root, { recursive: true, force: true }); }
});
