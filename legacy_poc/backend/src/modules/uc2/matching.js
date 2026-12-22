// Safe baseline: exact item-code matches only. Description similarity is deliberately not auto-approved.
export function matchScheduleLine(line, erpItems) {
  if (line.itemCode) {
    const exact = erpItems.find(x => String(x.code).trim().toLowerCase() === String(line.itemCode).trim().toLowerCase());
    if (exact) return { status: 'MATCHED_EXACT', erpCode: exact.code, confidence: 1 };
  }
  return { status: 'REVIEW_REQUIRED', erpCode: null, confidence: 0 };
}
