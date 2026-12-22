// Conservative deterministic catalogue filter. Curve interpolation is linear and never extrapolates.
const supplied = value => value !== undefined && value !== null && value !== '';

function interpolate(points, airflow) {
  const ordered = [...points].sort((a, b) => Number(a.airflow) - Number(b.airflow));
  if (!ordered.length || airflow < Number(ordered[0].airflow) || airflow > Number(ordered[ordered.length - 1].airflow)) return null;
  const exact = ordered.find(point => Number(point.airflow) === airflow);
  if (exact) return exact;
  let lower = null, upper = null;
  for (let index = 1; index < ordered.length; index += 1) {
    if (Number(ordered[index].airflow) > airflow) {
      lower = ordered[index - 1]; upper = ordered[index]; break;
    }
  }
  if (!lower || !upper) return null;
  const ratio = (airflow - Number(lower.airflow)) / (Number(upper.airflow) - Number(lower.airflow));
  const value = { airflow };
  for (const key of ['velocity', 'nc_rating', 'pressure_drop', 'throw']) {
    if (lower[key] == null || upper[key] == null) value[key] = null;
    else value[key] = Number(lower[key]) + (Number(upper[key]) - Number(lower[key])) * ratio;
  }
  return value;
}

export function filterProducts(products, request) {
  const candidates = [];
  for (const product of products) {
    const reasons = [];
    let pass = true;
    const curvePoints = product.curve_points || [];
    if (curvePoints.length) {
      const point = interpolate(curvePoints, Number(request.airflow));
      if (!point) { pass = false; reasons.push('Required airflow is outside supplied performance curve points; extrapolation is not allowed'); }
      else {
        for (const [requestKey, pointKey, label] of [
          ['maxVelocity', 'velocity', 'velocity'],
          ['maxNc', 'nc_rating', 'NC'],
          ['maxPressureDrop', 'pressure_drop', 'pressure-drop'],
        ]) {
          if (supplied(request[requestKey])) {
            if (point[pointKey] == null) { pass = false; reasons.push(`Performance curve ${label} value missing at requested airflow`); }
            else if (point[pointKey] > Number(request[requestKey])) { pass = false; reasons.push(`Interpolated ${label} exceeds request limit`); }
          }
        }
        if (supplied(request.minThrow) || supplied(request.maxThrow)) {
          if (point.throw == null) { pass = false; reasons.push('Performance curve throw value missing at requested airflow'); }
          else {
            if (supplied(request.minThrow) && point.throw < Number(request.minThrow)) { pass = false; reasons.push('Interpolated throw is below requested minimum'); }
            if (supplied(request.maxThrow) && point.throw > Number(request.maxThrow)) { pass = false; reasons.push('Interpolated throw exceeds requested maximum'); }
          }
        }
        reasons.push('Linear interpolation between supplied catalogue points; engineer review required');
      }
    } else {
      if (product.airflow_min == null || product.airflow_max == null) {
        pass = false; reasons.push('Catalogue airflow envelope is missing');
      } else if (request.airflow < product.airflow_min || request.airflow > product.airflow_max) {
        pass = false; reasons.push('Required airflow is outside catalogue envelope');
      }
      for (const [key, field, label] of [
        ['maxVelocity', 'max_velocity', 'velocity'],
        ['maxNc', 'nc_rating', 'NC'],
        ['maxPressureDrop', 'max_pressure_drop', 'pressure-drop'],
      ]) {
        if (supplied(request[key])) {
          if (product[field] == null) { pass = false; reasons.push(`Catalogue ${label} value missing`); }
          else if (product[field] > Number(request[key])) { pass = false; reasons.push(`${label} exceeds request limit`); }
        }
      }
      if (supplied(request.minThrow) || supplied(request.maxThrow)) {
        if (product.throw_min == null || product.throw_max == null) {
          pass = false; reasons.push('Catalogue throw range missing');
        } else {
          if (supplied(request.minThrow) && product.throw_max < Number(request.minThrow)) { pass = false; reasons.push('Catalogue throw range is below requested range'); }
          if (supplied(request.maxThrow) && product.throw_min > Number(request.maxThrow)) { pass = false; reasons.push('Catalogue throw range is above requested range'); }
        }
      }
      reasons.push('Envelope filter only; performance-curve interpolation is not available for this product');
    }
    if (pass) candidates.push({ product, reasons });
  }
  return candidates.sort((a, b) => String(a.product.product_code).localeCompare(String(b.product.product_code)));
}
