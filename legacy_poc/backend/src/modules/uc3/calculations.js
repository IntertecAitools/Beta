// Deterministic costing functions. Commercial inputs must be confirmed by Beta before production use.
export function calculateLineCost({ quantity, unitRate, supplierDiscountPct = 0, customsPct = 0 }) {
  for (const [name, value] of Object.entries({ quantity, unitRate, supplierDiscountPct, customsPct })) {
    if (!Number.isFinite(Number(value)) || Number(value) < 0) throw new Error(`${name} must be a non-negative number`);
  }
  if (supplierDiscountPct > 100) throw new Error('supplierDiscountPct cannot exceed 100');
  const discounted = quantity * unitRate * (1 - supplierDiscountPct / 100);
  return round2(discounted * (1 + customsPct / 100));
}
export function calculateQuotation({ subtotalCost, marginPct, termsAmount = 0 }) {
  if (![subtotalCost, marginPct, termsAmount].every(Number.isFinite)) throw new Error('All quotation inputs must be numbers');
  if (subtotalCost < 0 || termsAmount < 0 || marginPct < 0 || marginPct >= 100) throw new Error('Invalid quotation inputs');
  const sellingPrice = round2(subtotalCost / (1 - marginPct / 100));
  return { subtotalCost: round2(subtotalCost), sellingPrice, termsAmount: round2(termsAmount), totalAmount: round2(sellingPrice + termsAmount) };
}
export function calculateSpares(quantity, percentage = 5) {
  if (!Number.isFinite(quantity) || quantity < 0 || !Number.isFinite(percentage) || percentage < 0) throw new Error('Invalid spares inputs');
  return Math.ceil(quantity * percentage / 100);
}
function round2(n) { return Math.round((n + Number.EPSILON) * 100) / 100; }
