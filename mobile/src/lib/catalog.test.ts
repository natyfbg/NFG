import assert from 'node:assert/strict';
import test from 'node:test';

import { find } from './catalog.ts';
import type { Catalog, CatalogEntry } from './types.ts';

const entry = (name: string, groups: string[], main = 1, envs = ['gym'], equipment = '') =>
  ({ slug: name, name, groups, main, envs, equipment }) as CatalogEntry;
const catalog: Catalog = {
  items: [
    entry('Barbell Bench Press', ['chest', 'triceps'], 1, ['gym'], 'Barbell + Bench'),
    entry('Pull-Up', ['back', 'biceps'], 1, ['home', 'gym']),
    entry('Plank', ['core'], 1, ['home', 'gym']),
    entry('Bench Dip', ['triceps', 'chest'], 1, ['home', 'gym'], 'Bench'),
    entry('Workbench Row', ['back', 'biceps'], 1, ['gym']),
    entry('Dumbbell Curl', ['biceps'], 1, ['gym'], 'Dumbbells'),
  ],
  words: { chest: ['chest'], triceps: ['triceps'], abs: ['core'], biceps: ['biceps'] },
};
const names = (what: Parameters<typeof find>[1]) => find(catalog, what).map((x) => x.name);

test('with nothing asked, everything in its popular order', () => {
  assert.deepEqual(
    names({}),
    catalog.items.map((x) => x.name),
  );
  assert.deepEqual(names({ env: 'home' }), ['Pull-Up', 'Plank', 'Bench Dip']);
  assert.deepEqual(names({ group: 'biceps' }), ['Dumbbell Curl']);
});

test('names that start with what was typed come first', () => {
  assert.deepEqual(names({ q: 'bench' }), ['Barbell Bench Press', 'Bench Dip', 'Workbench Row']);
  assert.deepEqual(names({ q: 'barb be' }), ['Barbell Bench Press']);
  assert.deepEqual(names({ q: 'dumbbells' }), ['Dumbbell Curl']); // the equipment
  assert.deepEqual(names({ q: 'zzz' }), []);
});

test('a muscle finds what trains it, the ones made for it first', () => {
  assert.deepEqual(names({ q: 'abs' }), ['Plank']);
  assert.deepEqual(names({ q: 'triceps' }), ['Bench Dip', 'Barbell Bench Press']);
  assert.deepEqual(names({ q: 'Chest and abs', env: 'home' }), ['Plank', 'Bench Dip']);
});
