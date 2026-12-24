import assert from 'node:assert/strict';
import test from 'node:test';

import { find } from './catalog.ts';
import type { Catalog, CatalogEntry } from './types.ts';

const entry = (name: string, groups: string[], main = 1, envs = ['gym'], equipment = '') =>
  ({
    ...{ slug: name, name, groups, main, envs, equipment },
    eq: equipment ? equipment.toLowerCase().split(' + ') : ['bodyweight'],
    level: name.includes('Bench') ? 'Beginner' : 'Advanced',
    find: groups.join(' '),
    added: `2026-12-${name.length + 10}`,
  }) as CatalogEntry;
const catalog: Catalog = {
  items: [
    entry('Barbell Bench Press', ['chest', 'triceps'], 1, ['gym'], 'Barbell + Bench'),
    entry('Pull-Up', ['back', 'biceps'], 1, ['home', 'gym']),
    entry('Plank', ['core'], 1, ['home', 'gym']),
    entry('Bench Dip', ['triceps', 'chest'], 1, ['home', 'gym'], 'Bench'),
    entry('Workbench Row', ['back', 'biceps'], 1, ['gym']),
    entry('Dumbbell Curl', ['biceps'], 1, ['gym'], 'Dumbbells'),
  ],
  equipment: [],
  words: { chest: ['chest'], triceps: ['triceps'], abs: ['core'], biceps: ['biceps'] },
};
const names = (what: Parameters<typeof find>[1]) => find(catalog, what).map((x) => x.name);

test('with nothing asked, everything in its popular order', () => {
  assert.deepEqual(
    names({}),
    catalog.items.map((x) => x.name),
  );
  assert.deepEqual(names({ env: 'home' }), ['Pull-Up', 'Plank', 'Bench Dip']);
  assert.deepEqual(names({ groups: ['biceps'] }), ['Dumbbell Curl']);
});

test('filters add up, and several muscles mean all of them', () => {
  assert.deepEqual(names({ eq: 'bench', level: 'Beginner' }), ['Barbell Bench Press', 'Bench Dip']);
  assert.deepEqual(names({ eq: 'bodyweight', env: 'home' }), ['Pull-Up', 'Plank']);
  assert.deepEqual(names({ groups: ['back', 'biceps'] }), ['Pull-Up', 'Workbench Row']);
  assert.deepEqual(names({ groups: ['back', 'core'] }), []);
});

test('A to Z and newest go over everything else', () => {
  assert.deepEqual(names({ sort: 'name', q: 'bench' }), [
    'Barbell Bench Press',
    'Bench Dip',
    'Workbench Row',
  ]);
  assert.equal(names({ sort: 'new' })[0], 'Barbell Bench Press');
  assert.equal(names({ sort: 'name' })[5], 'Workbench Row');
});

test('names that start with what was typed come first', () => {
  assert.deepEqual(names({ q: 'bench' }), ['Barbell Bench Press', 'Bench Dip', 'Workbench Row']);
  assert.deepEqual(names({ q: 'barb be' }), ['Barbell Bench Press']);
  assert.deepEqual(names({ q: 'dumbbells' }), ['Dumbbell Curl']); // the equipment
  for (const q of ['pull up', 'pullup', 'Pull-Ups', 'pullups']) {
    assert.deepEqual(names({ q }), ['Pull-Up']);
  }
  assert.deepEqual(names({ q: 'zzz' }), []);
});

test('a muscle finds what is made for it', () => {
  assert.deepEqual(names({ q: 'abs' }), ['Plank']);
  assert.deepEqual(names({ q: 'triceps' }), ['Bench Dip']);
  assert.deepEqual(names({ q: 'Chest and abs' }), ['Barbell Bench Press', 'Plank']);
});
