import test from 'node:test';
import assert from 'node:assert/strict';
import { filterProducts } from '../src/modules/uc1b/filter.js';
const base={product_code:'OUT-1',airflow_min:300,airflow_max:700,max_velocity:2,nc_rating:25,max_pressure_drop:30,throw_min:2,throw_max:5};
test('UC1B keeps products within airflow and supplied limits',()=>{
 const result=filterProducts([base,{...base,product_code:'OUT-2',nc_rating:40}],{airflow:500,maxNc:30});
 assert.deepEqual(result.map(x=>x.product.product_code),['OUT-1']);
});
test('UC1B does not pass a requested constraint when catalogue metric is missing',()=>{
 const result=filterProducts([{...base,max_velocity:null}],{airflow:500,maxVelocity:2});
 assert.equal(result.length,0);
});
test('UC1B requires airflow envelope and uses throw-range intersection',()=>{
 assert.equal(filterProducts([{...base,airflow_max:null}],{airflow:500}).length,0);
 assert.equal(filterProducts([{...base,throw_min:1,throw_max:4}],{airflow:500,minThrow:3,maxThrow:5}).length,1);
});

test('UC1B linearly interpolates supplied curve points without extrapolating', async () => {
  const { filterProducts } = await import('../src/modules/uc1b/filter.js');
  const products = [{
    product_code: 'CURVE-1', description: 'Curve product', curve_points: [
      { airflow: 100, velocity: 1, nc_rating: 20, pressure_drop: 10, throw: 2 },
      { airflow: 300, velocity: 3, nc_rating: 30, pressure_drop: 30, throw: 6 },
    ],
  }];
  const at200 = filterProducts(products, { airflow: 200, maxVelocity: 2, maxNc: 25, maxPressureDrop: 20, minThrow: 3, maxThrow: 5 });
  assert.equal(at200.length, 1);
  assert.match(at200[0].reasons.join(' '), /Linear interpolation/);
  assert.equal(filterProducts(products, { airflow: 400 }).length, 0);
});

test('UC1B curve points with missing requested metrics do not pass', async () => {
  const { filterProducts } = await import('../src/modules/uc1b/filter.js');
  const products = [{ product_code: 'CURVE-2', description: 'Incomplete curve', curve_points: [
    { airflow: 100, velocity: null, nc_rating: 20 },
    { airflow: 200, velocity: null, nc_rating: 22 },
  ] }];
  assert.equal(filterProducts(products, { airflow: 150, maxVelocity: 2 }).length, 0);
});
