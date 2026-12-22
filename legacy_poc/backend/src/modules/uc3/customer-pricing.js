// Allocate the approved selling price over lines without exposing internal supplier costs.
const money = value => Math.round((value + Number.EPSILON) * 100) / 100;

export function allocateCustomerLines(costLines, sellingPrice) {
  if (!Array.isArray(costLines) || !costLines.length) throw new Error('At least one costing line is required');
  if (!Number.isFinite(sellingPrice) || sellingPrice < 0) throw new Error('sellingPrice must be a non-negative number');
  const subtotal = costLines.reduce((sum, line) => sum + Number(line.line_cost), 0);
  if (costLines.some(line => !Number.isFinite(Number(line.line_cost)) || Number(line.line_cost) < 0)) {
    throw new Error('Costing line totals must be non-negative numbers');
  }
  if (subtotal === 0 && sellingPrice !== 0) throw new Error('Cannot allocate a positive selling price over zero-cost lines');
  const factor = subtotal > 0 ? sellingPrice / subtotal : 0;
  const totals = costLines.map(line => money(Number(line.line_cost) * factor));
  // Put any cent-rounding remainder on the final line so exported lines reconcile exactly.
  const allocated = totals.reduce((sum, value) => sum + value, 0);
  totals[totals.length - 1] = money(totals[totals.length - 1] + money(sellingPrice - allocated));
  return costLines.map((line, index) => {
    const lineTotal = totals[index];
    const quantity = Number(line.quantity);
    return {
      itemCode: line.item_code,
      description: line.description,
      quantity,
      unit: line.unit ?? null,
      unitRate: quantity > 0 ? Math.round((lineTotal / quantity + Number.EPSILON) * 10000) / 10000 : 0,
      lineTotal,
    };
  });
}
