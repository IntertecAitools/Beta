import test from 'node:test';
import assert from 'node:assert/strict';
import { allocateCustomerLines } from '../src/modules/uc3/customer-pricing.js';

test('customer line allocation reconciles to selling price exactly', () => {
  const lines = allocateCustomerLines([
    { item_code: 'A', description: 'A', quantity: 3, unit: 'Nos', line_cost: 10 },
    { item_code: 'B', description: 'B', quantity: 2, unit: 'Nos', line_cost: 20 },
    { item_code: 'C', description: 'C', quantity: 1, unit: 'Nos', line_cost: 5 },
  ], 41.18);
  assert.equal(Math.round(lines.reduce((sum, line) => sum + line.lineTotal, 0) * 100), 4118);
  assert.equal(lines.length, 3);
  assert.equal(lines[0].itemCode, 'A');
  assert.ok(lines[0].unitRate > 0);
  assert.equal(Object.hasOwn(lines[0], 'line_cost'), false);
});

test('zero cost lines cannot create a positive customer price', () => {
  assert.throws(() => allocateCustomerLines([{ item_code: 'A', quantity: 1, line_cost: 0 }], 10));
});
