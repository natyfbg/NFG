import assert from 'node:assert/strict';
import test from 'node:test';

import { amountOf, fullName, portionOf, sizes } from './foods.ts';
import type { Food, FoodEntry } from './types.ts';

const chicken: Food = {
  ...{ id: 'usda-1', name: 'Chicken breast, grilled', brand: '', source: 'usda', unit: 'g' },
  per: { kcal: 176, protein: 29.62, carbs: 0, fat: 5.45 },
  portions: [
    { label: '1 medium breast', amount: 120 },
    { label: '1 slice', amount: 85 },
  ],
};
const milk: Food = { ...chicken, name: 'Oat milk', brand: 'Chobani', unit: 'ml', portions: [] };

test('amounts to pick from: its own portions first, then by weight', () => {
  assert.deepEqual(
    sizes(chicken).map((s) => s.label),
    ['1 medium breast (120 g)', '1 slice (85 g)', 'Grams', 'Ounces'],
  );
  assert.deepEqual(
    sizes(milk).map((s) => [s.label, s.start]),
    [
      ['Milliliters', '100'],
      ['Fluid ounces', '8'],
    ],
  );
});

test('an amount becomes the line the website makes', () => {
  // tests/test_foods.py: the same food, the same numbers
  const line = portionOf(chicken, sizes(chicken)[0], '2', 'a') as FoodEntry;
  assert.deepEqual(line, {
    ...{ id: 'a', name: 'Chicken breast, grilled (240 g)', recipe: null, servings: null },
    ...{ kcal: 422, protein: 71.1, carbs: 0, fat: 13.1 },
  });
  assert.equal(amountOf(chicken, sizes(chicken)[2], '62,5')?.kcal, 110);
  for (const bad of ['', '0', '-1', 'x', '900'])
    assert.ok('problem' in portionOf(chicken, sizes(chicken)[0], bad, 'a'), bad);
});

test('the brand is in the name once, and the name fits', () => {
  assert.equal(fullName(milk), 'Chobani Oat milk');
  assert.equal(fullName({ ...milk, name: 'Chobani Oat Milk' }), 'Chobani Oat Milk');
  const long = portionOf({ ...milk, name: 'x'.repeat(200) }, sizes(milk)[0], '100', 'a');
  assert.ok('name' in long && long.name.length === 80 && long.name.endsWith(' (100 ml)'));
});
