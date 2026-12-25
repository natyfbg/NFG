import assert from 'node:assert/strict';
import test from 'node:test';

import { ALL, caloriesLeft, FITS, pick, type RecipeFilter } from './recipes.ts';
import type { Recipe, RecipeList } from './types.ts';

const recipe = (slug: string, meal: string, kcal: number, protein: number, find = slug) =>
  ({ slug, meal, kcal, protein, find, tags: [], goals: kcal < 500 ? ['cut'] : [] }) as never;
const list = {
  items: [
    recipe('oats', 'breakfast', 510, 48, 'oats with an egg'),
    recipe('scramble', 'breakfast', 495, 45, 'large eggs'),
    recipe('pudding', 'snack', 345, 41),
    recipe('chili', 'dinner', 700, 55),
  ] as Recipe[],
  sorts: [
    { key: 'kcal', label: 'Fewest calories', by: 'kcal', down: false, unit: 'kcal' },
    { key: 'protein', label: 'Most protein', by: 'protein', down: true, unit: 'g protein' },
  ],
} as unknown as RecipeList;
const slugs = (f: Partial<RecipeFilter>, left: number | null = null) =>
  pick(list, { ...ALL, ...f }, left).map((r) => r.slug);

test('sorted by a number, or as they came', () => {
  assert.deepEqual(slugs({}), ['oats', 'scramble', 'pudding', 'chili']);
  assert.deepEqual(slugs({ sort: 'kcal' }), ['pudding', 'scramble', 'oats', 'chili']);
  assert.deepEqual(slugs({ sort: 'protein' }), ['chili', 'oats', 'scramble', 'pudding']);
});

test('search and filters add up', () => {
  assert.deepEqual(slugs({ q: 'Eggs' }), ['oats', 'scramble']);
  assert.deepEqual(slugs({ q: 'egg', goal: 'cut' }), ['scramble']);
  assert.deepEqual(slugs({ meal: 'snack', q: 'zzz' }), []);
});

test('what fits today', () => {
  const day = (kcal: number) => ({ targets: { kcal: 2000 }, totals: { kcal } });
  assert.equal(caloriesLeft(list, day(1500)), 500);
  assert.equal(caloriesLeft(list, day(1700)), null); // nothing is that small
  assert.equal(caloriesLeft(list, { ...day(0), targets: null }), null);
  assert.deepEqual(slugs({ sort: FITS }, 500), ['scramble', 'pudding']);
});

test('only the ones with a heart, and all of them when the last heart is gone', () => {
  const f = { ...ALL, saved: true };
  assert.deepEqual(
    pick(list, f, null, ['chili', 'oats']).map((r) => r.slug),
    ['oats', 'chili'],
  );
  assert.equal(pick(list, f, null, []).length, 4);
});
