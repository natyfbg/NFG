import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import { look, off, withCoach } from './search.ts';
import type {
  Catalog,
  CatalogEntry,
  CoachCard,
  FoundSession,
  ProgramCard,
  Recipe,
} from './types.ts';

type Cases = {
  exercises: CatalogEntry[];
  programs: ProgramCard[];
  recipes: Recipe[];
  sessions: FoundSession[];
  words: Catalog['words'];
  pages: Catalog['pages'];
  short: Catalog['short'];
  cases: { q: string; found: [string, string[]][]; instead?: string }[];
};
// The website's list: both have to give the same answers.
const file = new URL('../../../backend/tests/search_cases.json', import.meta.url);
const { cases, programs, recipes, ...rest } = JSON.parse(readFileSync(file, 'utf8')) as Cases;
const items = rest.exercises.map((x) => ({ ...x, slug: x.name, envs: [], eq: [], level: '' }));
const { words, sessions, pages, short } = rest;
const catalog = { items, words, sessions, pages, short, equipment: [] };
const all = { catalog: catalog as unknown as Catalog, programs, recipes };

const names = (group: ReturnType<typeof look>['groups'][number]) =>
  group.items.slice(0, group.first).map((x) => ('title' in x ? x.title : x.name));

test('the same answers as the website', () => {
  for (const c of cases) {
    const got = look(c.q, all);
    const shown = got.groups.map((g) => [g.kind, names(g)]);
    // Beside other kinds the phone shows four exercises, the website up to eight.
    const found = c.found.map(([kind, list]) => [
      kind,
      kind === 'exercises' && c.found.length > 1 ? list.slice(0, 4) : list,
    ]);
    assert.deepEqual(shown, found, c.q);
    assert.equal(got.instead, c.instead ?? '', c.q);
  }
});

test('the coach’s workouts are found by their name and their day', () => {
  const card = { slug: 'iron-garden', title: 'Iron Garden', day: 'Push', day_key: 'push' };
  const coach = [{ ...card, minutes: 44, color: '#1', find: 'iron garden push coach' }];
  const more = { ...all, catalog: withCoach(all.catalog, coach as CoachCard[]) };
  const first = (q: string) => look(q, more).groups[0];
  assert.deepEqual(names(first('iron garden')), ['Iron Garden']);
  assert.deepEqual(names(first('iron gardn')), ['Iron Garden']);
  assert.deepEqual(names(first('push')).slice(0, 1), ['Push']);
  assert.ok(look('push', more).groups.some((g) => names(g).includes('Iron Garden')));
});

test('the words for the page of one kind, without what it was called', () => {
  assert.equal(look('chest workout', all).q, 'chest');
  assert.equal(look('exercises', all).q, '');
  assert.equal(look('dumbell exercises', all).q, 'dumbbell');
  assert.deepEqual(look('  ', all), { groups: [], q: '', instead: '' });
});

test('with an older server, or before anything has come', () => {
  assert.deepEqual(look('chest', { programs: [], recipes: [] }).groups, []);
  const old = {
    ...all,
    catalog: { ...all.catalog, sessions: undefined, pages: undefined, short: undefined },
  };
  assert.deepEqual(
    look('chest', old).groups.map((g) => g.kind),
    ['exercises'],
  );
});

test('letters off', () => {
  assert.equal(off('dumbell', 'dumbbell'), 1);
  assert.equal(off('sqaut', 'squat'), 1);
  assert.equal(off('curl', 'curl'), 0);
  assert.equal(off('cable', 'table'), 1);
});
