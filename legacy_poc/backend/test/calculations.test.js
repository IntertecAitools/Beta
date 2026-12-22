import test from 'node:test';
import assert from 'node:assert/strict';
import { calculateLineCost, calculateQuotation, calculateSpares } from '../src/modules/uc3/calculations.js';
import { matchScheduleLine } from '../src/modules/uc2/matching.js';
test('supplier discount then customs are applied deterministically',()=>assert.equal(calculateLineCost({quantity:10,unitRate:100,supplierDiscountPct:50,customsPct:5}),525));
test('margin is calculated on selling price basis',()=>assert.deepEqual(calculateQuotation({subtotalCost:262160,marginPct:15,termsAmount:40000}),{subtotalCost:262160,sellingPrice:308423.53,termsAmount:40000,totalAmount:348423.53}));
test('spares round up per line',()=>assert.equal(calculateSpares(21,5),2));
test('unknown ERP match requires review',()=>assert.deepEqual(matchScheduleLine({itemCode:'UNKNOWN'},[]),{status:'REVIEW_REQUIRED',erpCode:null,confidence:0}));
test('invalid margin is rejected',()=>assert.throws(()=>calculateQuotation({subtotalCost:100,marginPct:100,termsAmount:0})));
