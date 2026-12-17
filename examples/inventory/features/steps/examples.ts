import assert from 'node:assert/strict';
import { Then, When } from '@cucumber/cucumber';
import { runWords, unitsOf, type Service } from '../../scripts/bindings.js';

/** The steps of the Gherkin that scripts/examples.ts generates from a table. They run the operations of the same registry. */
interface ExamplesWorld { inventory: Service; observed: string }

When('I run {string}', function (this: ExamplesWorld, words: string) {
  this.observed = runWords(this.inventory, words);
});
Then('the result is {string}', function (this: ExamplesWorld, result: string) { assert.equal(this.observed, result); });
Then('{string} has {int} units left', function (this: ExamplesWorld, itemId: string, units: number) {
  assert.equal(unitsOf(this.inventory, itemId), units);
});
