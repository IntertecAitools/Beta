import test from 'node:test';
import assert from 'node:assert/strict';
import { validateDxfExtractionDocument, validateUploadName } from '../src/modules/uc1a/file-policy.js';

test('upload allowlist accepts supported engineering and schedule formats', () => {
  for (const name of ['plan.pdf', 'plan.dxf', 'plan.dwg', 'schedule.xlsx', 'schedule.csv']) {
    assert.ok(validateUploadName(name));
  }
});

test('upload allowlist rejects executable and unknown extensions', () => {
  assert.throws(() => validateUploadName('drawing.exe'), /Unsupported file type/);
  assert.throws(() => validateUploadName('drawing'), /Unsupported file type/);
  assert.throws(() => validateUploadName('legacy.xls'), /Unsupported file type/);
});

test('DXF extractor is limited to UC1A DXF documents', () => {
  assert.doesNotThrow(() => validateDxfExtractionDocument({ stage: 'UC1A', filename: 'floor.dxf' }));
  assert.throws(() => validateDxfExtractionDocument({ stage: 'UC2', filename: 'floor.dxf' }), /Only UC1A/);
  assert.throws(() => validateDxfExtractionDocument({ stage: 'UC1A', filename: 'floor.dwg' }), /supports DXF only/);
});
