import assert from 'node:assert/strict';
import test from 'node:test';

import { everyday } from './everyday.ts';

const first = (q: string) => everyday(q)[0]?.name;

// The same words and answers as in backend/tests/test_foods.py
test('everyday foods while typing, the likeliest first', () => {
  for (const [typed, name] of [
    ...[['eg', 'Egg, boiled'] as const, ['eggs', 'Egg, boiled'] as const],
    ...[['chick', 'Chicken breast, grilled, no skin'] as const, ['ban', 'Banana'] as const],
    ...[
      ['chicken th', 'Chicken thigh, grilled, no skin'] as const,
      ['ham', 'Ham, sliced'] as const,
    ],
    ...[['Greek yog', 'Greek yogurt, plain, nonfat'] as const, ['oats', 'Oats, dry'] as const],
  ])
    assert.equal(first(typed), name, typed);
  for (const nothing of ['', ' ', 'e', 'snickers', 'egg snickers', '%%'])
    assert.deepEqual(everyday(nothing), [], nothing);
  assert.ok(everyday('c').length === 0 && everyday('ch').length === 6);
});

test('a food from the list can be added like any other', () => {
  const [egg] = everyday('egg');
  assert.equal(egg.id, 'usda-2707154');
  assert.deepEqual(egg.portions[0], { label: '1 egg', amount: 50 });
  assert.deepEqual(egg.per, { kcal: 143, protein: 12.4, carbs: 0.96, fat: 9.96 });
});
