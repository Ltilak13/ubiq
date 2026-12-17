import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { items } from '../src/schema.js';
import { openInventory } from '../src/inventory.js';
import { bindings as registered, unitsOf, type Binding, type Service } from './bindings.js';

export interface Step { operation: string; args: string[] }
export interface Example {
  name: string; line: number; stockItem: string; stockUnits: number;
  steps: Step[]; result: string; unitsLeft: number;
}
export interface Problem { file: string; line: number; message: string }

const COLUMNS = ['Example', 'Stock', 'Steps', 'Result', 'Units left'];

/** Read the example table of a Markdown record. The only input of the interpreter and the generator. */
export function parseExamples(file: string, markdown: string): { examples: Example[]; problems: Problem[] } {
  const examples: Example[] = [];
  const problems: Problem[] = [];
  const cells = (row: string) => row.trim().replace(/^\||\|$/g, '').split('|').map((cell) => cell.trim());
  const lines = markdown.split('\n');
  const header = lines.findIndex((row) => row.startsWith('|') && cells(row).join('|') === COLUMNS.join('|'));
  if (header < 0) return { examples, problems: [{ file, line: 1, message: `no table with the columns ${COLUMNS.join(', ')}` }] };
  for (let at = header + 2; at < lines.length && lines[at]!.startsWith('|'); at++) {
    const row = cells(lines[at]!);
    const [name = '', stock = '', steps = '', result = '', units = ''] = row;
    const [stockItem, stockUnits, ...extra] = stock.split(/\s+/);
    const parts = steps.split(';').map((step) => step.trim().split(/\s+/).filter(Boolean));
    const bad = row.length !== COLUMNS.length || !name || !stockItem || !/^\d+$/.test(stockUnits ?? '') || extra.length > 0
      || !steps || parts.some((part) => part.length === 0) || !result || !/^\d+$/.test(units);
    if (bad) {
      problems.push({ file, line: at + 1, message: `the row must have an example, a stock of "item units", steps with no empty step, a result, and a number of units left` });
      continue;
    }
    if (examples.some((example) => example.name === name)) {
      problems.push({ file, line: at + 1, message: `the example name "${name}" is used twice` });
      continue;
    }
    examples.push({
      name, line: at + 1, stockItem: stockItem!, stockUnits: Number(stockUnits), result, unitsLeft: Number(units),
      steps: parts.map(([operation, ...args]) => ({ operation: operation!, args })),
    });
  }
  return { examples, problems };
}

/** Name every operation that no binding registers, at the row that needs it, before any step runs. */
export function missingBindings(file: string, examples: Example[], bindings: Record<string, Binding>): Problem[] {
  return examples.flatMap((example) => example.steps
    .map((step) => step.operation)
    .filter((operation, index, all) => all.indexOf(operation) === index && !Object.hasOwn(bindings, operation))
    .map((operation) => ({ file, line: example.line,
      message: `example "${example.name}" needs the operation "${operation}", which has no binding. Register it in scripts/bindings.ts` })));
}

/** Run one example on a fresh service. Returns the problems, and none when it holds. */
export function runExample(file: string, example: Example, open: () => Service & { close(): void }, bindings: Record<string, Binding>): Problem[] {
  const service = open();
  try {
    (service as unknown as { db: { insert(table: typeof items): { values(row: object): { run(): void } } } })
      .db.insert(items).values({ id: example.stockItem, available: example.stockUnits }).run();
    let observed = 'ok';
    for (const step of example.steps) {
      const outcome = bindings[step.operation]!(service, step.args);
      observed = outcome.ok ? 'ok' : outcome.error;
    }
    const units = unitsOf(service, example.stockItem);
    const problems: Problem[] = [];
    if (observed !== example.result)
      problems.push({ file, line: example.line, message: `example "${example.name}": expected the result ${example.result}, observed ${observed}` });
    if (units !== example.unitsLeft)
      problems.push({ file, line: example.line, message: `example "${example.name}": expected ${example.unitsLeft} units left, observed ${units}` });
    return problems;
  } finally { service.close(); }
}

/** Render the examples as Gherkin. A pure function of the table. */
export function renderFeature(file: string, examples: Example[]): string {
  const words = (step: Step) => [step.operation, ...step.args].join(' ');
  const scenarios = examples.map((example) => [
    `  Scenario: ${example.name}`,
    `    Given item "${example.stockItem}" has ${example.stockUnits} available units`,
    ...example.steps.map((step, index) => `    ${index === 0 ? 'When' : 'And'} I run "${words(step)}"`),
    `    Then the last result is "${example.result}"`,
    `    And ${example.unitsLeft} units remain available`,
  ].join('\n'));
  return [`# Generated from ${file} by scripts/examples.ts. Edit the table, then run npm run examples -- --write.`,
    'Feature: Examples of the release record', ...scenarios].join('\n') + '\n';
}

function report(problems: Problem[]) { for (const p of problems) console.error(`${p.file}:${p.line}: ${p.message}`); }

/** The documented command: interpret every example, then check the generated file, and write it only with --write. */
export function main(argv: string[], root = '.'): number {
  const file = 'specs/release-examples.md';
  const target = `${root}/features/generated/release-examples.feature`;
  const { examples, problems } = parseExamples(file, readFileSync(`${root}/${file}`, 'utf8'));
  const unbound = missingBindings(file, examples, registered);
  if (problems.length || unbound.length) { report([...problems, ...unbound]); return 1; }
  const failures = examples.flatMap((example) => runExample(file, example, () => openInventory() as unknown as Service & { close(): void }, registered));
  if (failures.length) { report(failures); return 1; }
  const generated = renderFeature(file, examples);
  let current: string | undefined;
  try { current = readFileSync(target, 'utf8'); } catch { current = undefined; }
  if (current !== generated) {
    if (!argv.includes('--write')) { console.error(`${target}: out of date with ${file}. Run npm run examples -- --write.`); return 1; }
    mkdirSync(dirname(target), { recursive: true });
    writeFileSync(target, generated);
    console.log(`wrote ${target}`);
  }
  console.log(`Examples passed: ${examples.length} run against the service, generated file current.`);
  return 0;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) process.exit(main(process.argv.slice(2)));
