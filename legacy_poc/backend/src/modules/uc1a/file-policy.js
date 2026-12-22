import path from 'node:path';

const ALLOWED_EXTENSIONS = new Set(['.pdf', '.dxf', '.dwg', '.xlsx', '.csv']);

export function validateUploadName(originalName) {
  const extension = path.extname(String(originalName || '')).toLowerCase();
  if (!ALLOWED_EXTENSIONS.has(extension)) {
    throw new Error('Unsupported file type. Allowed: PDF, DXF, DWG, XLSX and CSV.');
  }
  return extension;
}

export function validateDxfExtractionDocument(document) {
  if (!document) throw new Error('Document not found');
  if (document.stage !== 'UC1A') throw new Error('Only UC1A documents can be processed by the drawing extractor');
  if (path.extname(document.filename).toLowerCase() !== '.dxf') {
    throw new Error('The current extraction adapter supports DXF only. PDF/DWG adapters are not enabled.');
  }
}
