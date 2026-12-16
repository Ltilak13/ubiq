import assert from 'node:assert/strict';
import { existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { basename, dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { type Envelope } from '@cucumber/messages';
import { openInventory } from '../src/inventory.js';
import { bindings as registered, observe, seed, unitsOf, type Binding, type Service } from './bindings.js';

export interface Step { operation: string; args: string[]; expect: string }
export interface Citation { requirement: string; sentences: string[] }
export interface Example {
  name: string; line: number; cites: Citation; stockItem: string; stockUnits: number;
  steps: Step[]; result: string; unitsLeft: number;
}
export interface Problem { file: string; line: number; message: string }

const COLUMNS = ['Example', 'Requirement', 'Stock', 'Steps', 'Result', 'Units left'];
const GENERATED = 'features/generated';

/**
 * Read the example table of a Markdown record. The only input of the interpreter and the generator.
 * Each step of a row must succeed unless it names its result after `=>`; the Result column is the result of the last step.
 */
export function parseExamples(file: string, markdown: string): { examples: Example[]; problems: Problem[] } {
  const examples: Example[] = [];
  const problems: Problem[] = [];
  const cells = (row: string) => row.trim().replace(/^\||\|$/g, '').split('|').map((cell) => cell.trim());
  const lines = markdown.split('\n');
  const headers = lines.flatMap((row, index) => row.startsWith('|') && cells(row).join('|') === COLUMNS.join('|') ? [index] : []);
  if (!headers.length) return { examples, problems: [{ file, line: 1, message: `no table with the columns ${COLUMNS.join(', ')}` }] };
  for (const header of headers) for (let at = header + 2; at < lines.length && lines[at]!.startsWith('|'); at++) {
    const row = cells(lines[at]!);
    const [name = '', cited = '', stock = '', steps = '', result = '', units = ''] = row;
    const [stockItem, stockUnits, ...extra] = stock.split(/\s+/);
    const cite = /^(\S+):\s+(\S.*)$/.exec(cited);
    const parts = steps.split(';').map((step) => {
      const [call = '', expected, ...more] = step.split('=>').map((half) => half.trim());
      return { words: call.split(/\s+/).filter(Boolean), expected, more };
    });
    const bad = row.length !== COLUMNS.length || !name || !cite || !stockItem || !/^\d+$/.test(stockUnits ?? '') || extra.length > 0
      || !steps || parts.some((part) => part.words.length === 0 || part.more.length > 0 || (part.expected !== undefined && !/^\S+$/.test(part.expected)))
      || !result || !/^\d+$/.test(units) || /"/.test(`${name}${stock}${steps}`);
    if (bad || !cite) {
      problems.push({ file, line: at + 1, message: `the row must have an example, a requirement as "REQ-ID: sentence", a stock of "item units", steps with no empty step and no quote, a result, and a number of units left` });
      continue;
    }
    if (parts.at(-1)!.expected !== undefined) {
      problems.push({ file, line: at + 1, message: `only a step before the last names its result after "=>"; the last step takes the Result column` });
      continue;
    }
    if (examples.some((example) => example.name === name)) {
      problems.push({ file, line: at + 1, message: `the example name "${name}" is used twice` });
      continue;
    }
    examples.push({
      name, line: at + 1, stockItem: stockItem!, stockUnits: Number(stockUnits), result, unitsLeft: Number(units),
      cites: { requirement: cite[1]!, sentences: splitSentences(cite[2]!) },
      steps: parts.map(({ words: [operation = '', ...args], expected }, index) => ({
        operation, args, expect: index === parts.length - 1 ? result : (expected ?? 'ok'),
      })),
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

/** The sentences of a line: a citation and a requirement are split the same way, after each full stop. */
const splitSentences = (text: string) => text.trim().split(/(?<=\.)\s+/).filter(Boolean);

/** The sentences of a requirement record: each line of its body, with its line number and its `[[term]]` links as plain words. */
function sentencesOf(markdown: string): { line: number; text: string }[] {
  const lines = markdown.split('\n');
  let at = 0;
  if (lines[0]?.trim() === '---') at = lines.findIndex((row, index) => index > 0 && row.trim() === '---') + 1;
  return lines.flatMap((text, index) => index < at || !text.trim() || text.startsWith('#')
    ? [] : splitSentences(text.replace(/\[\[([^\]]+)\]\]/g, '$1')).map((sentence) => ({ line: index + 1, text: sentence })));
}

/** The requirement IDs that a table owns: its front matter line `requirement: REQ-ID`, one record for each table (decision 0033). */
export function ownedBy(markdown: string): string[] {
  const lines = markdown.split('\n');
  if (lines[0]?.trim() !== '---') return [];
  const end = lines.findIndex((row, index) => index > 0 && row.trim() === '---');
  const line = lines.slice(1, end < 0 ? 0 : end).find((row) => row.startsWith('requirement:'));
  return line ? line.slice('requirement:'.length).split(',').map((id) => id.trim()).filter(Boolean) : [];
}

/**
 * Tie the table to the requirements that the trace declares. The table owns the requirements named in its front matter: each
 * needs a row for every sentence, so a requirement with no rows is a disagreement. A row cites the sentences of any declared
 * requirement word for word. Changing a sentence, adding one or dropping one is a
 * disagreement at the table row or at the requirement line, and refreshing the evidence of the trace does not hide it.
 */
export function checkRequirements(root: string, file: string, examples: Example[], owned = ownedBy(readFileSync(join(root, file), 'utf8'))): Problem[] {
  const tracePath = join(root, '.ubiq/trace.json');
  if (!existsSync(tracePath)) return [{ file: '.ubiq/trace.json', line: 1, message: 'the trace that declares the requirements of the table does not exist' }];
  const declared: { id: string; source: string }[] = JSON.parse(readFileSync(tracePath, 'utf8')).requirements ?? [];
  const problems: Problem[] = [];
  const covered = new Map<string, Set<string>>();
  if (!owned.length) problems.push({ file, line: 1, message: 'the table names no requirement that it owns. Add the front matter line "requirement: REQ-ID"' });
  for (const id of owned) {
    if (declared.some((record) => record.id === id)) covered.set(id, new Set<string>());
    else problems.push({ file, line: 1, message: `the table owns ${id}, which .ubiq/trace.json does not declare` });
  }
  for (const example of examples) {
    const requirement = declared.find((record) => record.id === example.cites.requirement);
    if (!requirement) {
      problems.push({ file, line: example.line, message: `example "${example.name}" cites ${example.cites.requirement}, which .ubiq/trace.json does not declare` });
      continue;
    }
    const held = sentencesOf(readFileSync(join(root, requirement.source), 'utf8')).map((sentence) => sentence.text);
    const set = covered.get(requirement.id) ?? new Set<string>();
    for (const sentence of example.cites.sentences) {
      set.add(sentence);
      if (!held.includes(sentence))
        problems.push({ file, line: example.line, message: `example "${example.name}" cites ${requirement.id}: "${sentence}", which ${requirement.source} no longer holds` });
    }
  }
  for (const [id, set] of covered) {
    const source = declared.find((record) => record.id === id)!.source;
    if (!owned.includes(id)) continue;
    for (const sentence of sentencesOf(readFileSync(join(root, source), 'utf8')))
      if (!set.has(sentence.text))
        problems.push({ file: source, line: sentence.line, message: `${id} says "${sentence.text}", which no example of ${file} cites` });
  }
  return problems;
}

/** Run one example on a fresh service, and check the result of every step and the units left. */
export function runExample(file: string, example: Example, open: () => Service, bindings: Record<string, Binding>): Problem[] {
  const service = open();
  const problems: Problem[] = [];
  try {
    seed(service, example.stockItem, example.stockUnits);
    example.steps.forEach((step, index) => {
      const observed = observe(bindings[step.operation]!(service, step.args));
      if (observed !== step.expect)
        problems.push({ file, line: example.line, message: `example "${example.name}", step ${index + 1} (${[step.operation, ...step.args].join(' ')}): expected the result ${step.expect}, observed ${observed}` });
    });
    const units = unitsOf(service, example.stockItem);
    if (units !== example.unitsLeft)
      problems.push({ file, line: example.line, message: `example "${example.name}": expected ${example.unitsLeft} units left of ${example.stockItem}, observed ${units}` });
    return problems;
  } finally { service.close(); }
}

/** Where the generator writes the Gherkin of a table. */
export const targetOf = (file: string) => `${GENERATED}/${basename(file, '.md')}.feature`;

/** Render the examples as Gherkin. A pure function of the table. */
export function renderFeature(file: string, examples: Example[]): string {
  const words = (step: Step) => [step.operation, ...step.args].join(' ');
  const scenarios = examples.map((example) => [
    `  # ${example.cites.requirement}: ${example.cites.sentences.join(' ')}`,
    `  Scenario: ${example.name}`,
    `    Given item "${example.stockItem}" has ${example.stockUnits} available units`,
    ...example.steps.flatMap((step) => [`    When I run "${words(step)}"`, `    Then the result is "${step.expect}"`]),
    `    And "${example.stockItem}" has ${example.unitsLeft} units left`,
  ].join('\n'));
  return [`# Generated from ${file} by scripts/examples.ts. Edit the table, then run npm run examples -- --write.`,
    `Feature: Examples of ${basename(file, '.md')}`, ...scenarios].join('\n') + '\n';
}

/** The Markdown files of `specs/` that hold an example table, as paths relative to the root. */
export function discoverTables(root: string): string[] {
  const dir = join(root, 'specs');
  if (!existsSync(dir)) return [];
  return readdirSync(dir).filter((name) => name.endsWith('.md')).sort().map((name) => `specs/${name}`)
    .filter((file) => parseExamples(file, readFileSync(join(root, file), 'utf8')).problems.every((p) => !p.message.startsWith('no table')));
}

/** The scenarios that cucumber must run from the generated files: one for each row of each table. */
export function expectedScenarios(root: string, files = discoverTables(root)): { uri: string; name: string }[] {
  return files.flatMap((file) => parseExamples(file, readFileSync(join(root, file), 'utf8')).examples
    .map((example) => ({ uri: targetOf(file), name: example.name })));
}

/** Check a cucumber run of the generated files: every expected scenario ran once, and every step of each passed. */
export function verifyExamplesRun(expected: { uri: string; name: string }[], messages: Envelope[]): void {
  const pickles = new Map(messages.flatMap((message) => message.pickle ? [[message.pickle.id, message.pickle] as const] : []));
  const cases = new Map(messages.flatMap((message) => message.testCase ? [[message.testCase.id, message.testCase] as const] : []));
  assert.equal(messages.filter((message) => message.testRunFinished?.success).length, 1, 'The run of the generated examples must finish successfully');
  const ran: string[] = [];
  for (const start of messages.flatMap((message) => message.testCaseStarted ? [message.testCaseStarted] : [])) {
    const testCase = cases.get(start.testCaseId);
    const pickle = testCase && pickles.get(testCase.pickleId);
    assert(testCase && pickle, 'Execution refers to a missing test case or scenario');
    const steps = messages.flatMap((message) => message.testStepFinished?.testCaseStartedId === start.id ? [message.testStepFinished] : []);
    assert.deepEqual(steps.map((step) => step.testStepId).sort(), testCase.testSteps.map((step) => step.id).sort(), `${pickle.name}: missing or duplicate step results`);
    assert(steps.length > 0 && steps.every((step) => step.testStepResult.status === 'PASSED'), `${pickle.uri}: every step of "${pickle.name}" must pass`);
    ran.push(`${pickle.uri} ${pickle.name}`);
  }
  assert.deepEqual(ran.sort(), expected.map((scenario) => `${scenario.uri} ${scenario.name}`).sort(), 'Every generated example must run exactly once');
}

function report(problems: Problem[]) { for (const p of problems) console.error(`${p.file}:${p.line}: ${p.message}`); }

/**
 * The documented command: for every table of `specs/` (or the files named on the command line), tie it to its requirements,
 * interpret every example, then check the generated file, and write it only with --write.
 */
export function main(argv: string[], root = '.'): number {
  const named = argv.filter((arg) => !arg.startsWith('--'));
  const files = named.length ? named : discoverTables(root);
  if (!files.length) { console.error(`${join(root, 'specs')}: no Markdown file holds a table with the columns ${COLUMNS.join(', ')}`); return 1; }
  const tables = files.map((file) => ({ file, ...parseExamples(file, readFileSync(join(root, file), 'utf8')) }));
  const static_ = tables.flatMap(({ file, examples, problems }) =>
    [...problems, ...missingBindings(file, examples, registered), ...checkRequirements(root, file, examples)]);
  const generatedDir = join(root, GENERATED);
  const orphans = (existsSync(generatedDir) ? readdirSync(generatedDir) : []).map((name) => `${GENERATED}/${name}`)
    .filter((path) => !files.some((file) => targetOf(file) === path))
    .map((path) => ({ file: path, line: 1, message: 'no table of specs/ generates this file. Delete it' }));
  if (static_.length || orphans.length) { report([...static_, ...orphans]); return 1; }
  const failures = tables.flatMap(({ file, examples }) =>
    examples.flatMap((example) => runExample(file, example, () => openInventory(), registered)));
  if (failures.length) { report(failures); return 1; }
  let stale = false;
  let total = 0;
  for (const { file, examples } of tables) {
    total += examples.length;
    const target = join(root, targetOf(file));
    const generated = renderFeature(file, examples);
    const current = existsSync(target) ? readFileSync(target, 'utf8') : undefined;
    if (current === generated) continue;
    if (!argv.includes('--write')) { console.error(`${targetOf(file)}: out of date with ${file}. Run npm run examples -- --write.`); stale = true; continue; }
    mkdirSync(dirname(target), { recursive: true });
    writeFileSync(target, generated);
    console.log(`wrote ${targetOf(file)}`);
  }
  if (stale) return 1;
  console.log(`Examples passed: ${total} run against the service, generated files current.`);
  return 0;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) process.exit(main(process.argv.slice(2)));
