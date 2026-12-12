import { createHash } from 'node:crypto';
import { readFileSync, writeFileSync } from 'node:fs';
import { loadTrace } from './trace.js';

// Run explicitly after reviewing source changes. Checks never refresh evidence.
const trace = loadTrace();

// The paragraph that holds the anchor, as ubiq hashes it: the run of lines around the
// anchor that are not blank, joined with newlines.
function paragraph(text: string, anchor: string): string {
  const at = text.indexOf(anchor);
  const lines = text.split(/\r\n|\n|\r/);
  let first = text.slice(0, at).split('\n').length - 1;
  let last = first + anchor.split('\n').length - 1;
  while (first > 0 && lines[first - 1].trim()) first--;
  while (last + 1 < lines.length && lines[last + 1].trim()) last++;
  return lines.slice(first, last + 1).join('\n');
}

function snapshot(path: string) {
  const source = readFileSync(path, 'utf8');
  const anchor = source.trim();
  return { path, sha256: createHash('sha256').update(paragraph(source, anchor)).digest('hex'), anchor };
}
const records = [...trace.requirements, ...trace.implementations, ...trace.contracts, ...trace.acceptance, ...trace.terms];
for (const record of records) record.evidence = [snapshot(record.source)];
for (const domain of trace.domains) domain.evidence = [snapshot('.ubiq/glossary/item.md')];
for (const edge of trace.relationships) edge.evidence = snapshot(records.find((record) => record.id === edge.from)!.source);
writeFileSync('.ubiq/trace.json', JSON.stringify(trace, null, 2) + '\n');
