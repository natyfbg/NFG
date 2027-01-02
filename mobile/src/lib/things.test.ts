import assert from 'node:assert/strict';
import { test } from 'node:test';

import { favorites, ownThings } from './things.ts';
import type { ProgramCard, Recipe, Saved } from './types.ts';

const program = (slug: string, more = {}) =>
  ({
    slug,
    title: slug,
    goal: 'Lose fat',
    weeks: 8,
    accent: '#111111',
    progress: null,
    ...more,
  }) as unknown as ProgramCard;
const heart = (kind: string, slug: string, start: object) => ({
  ...{ kind, slug, title: slug, text: '', color: '#222222', drawing: 'push', picture: '' },
  ...{ train_key: '', start },
});
const saved = {
  workouts: [],
  hearts: [
    heart('session', 'push', { from: 'session', p: 'push', level: 'beginner', env: 'gym' }),
    heart('day', 'power~advanced~gym~upper-a', { from: 'program', hub: 'power', day: 'upper-a' }),
  ],
  exercises: [{ slug: 'plank', name: 'Plank', equipment: '', level: 'Beginner', group: null }],
  programs: ['gone', 'power'],
  recipes: ['oats'],
  order: [
    'recipe:oats',
    'session:push',
    'program:power',
    'exercise:plank',
    'day:power~advanced~gym~upper-a',
  ],
  recent: [],
  rest_options: [],
} as unknown as Saved;
const oats = { slug: 'oats', name: 'Oats', color: '#333333', kcal: 400, protein: 30 } as Recipe;
const setup = { level: 'advanced', env: 'home' };

test('favorites: the newest first, what is gone left out', () => {
  const list = favorites(saved, [program('power')], [oats], setup);
  assert.deepEqual(
    list.map((t) => t.key),
    saved.order,
  );
  assert.equal(list[0].number, 30);
  assert.equal(list[3].text, 'Beginner'); // no equipment: no dot in front
});

test('a session starts the way they train now, a day opens in the week that is theirs', () => {
  const [push, day] = favorites({ ...saved, order: undefined }, [], [], setup);
  assert.deepEqual(push.start?.from, { from: 'session', p: 'push', ...setup });
  assert.deepEqual(day.to, {
    pathname: '/program/[slug]/day',
    params: { slug: 'power', week: '0', day: 'upper-a', level: 'advanced', env: 'gym' },
  });
});

test('an older server: no workouts, no order', () => {
  const old = { ...saved, hearts: undefined, order: undefined, recipes: undefined };
  assert.deepEqual(
    favorites(old, [program('power')], [], setup).map((t) => t.key),
    ['program:power', 'exercise:plank'],
  );
});

test('their own: the program they are in, then the last one changed', () => {
  const item = { key: 'a', slug: 'plank', name: 'Plank', group: null, art: '/p.webp' };
  const workout = (id: string, changed: string, items = [item]) => ({
    ...{ id, title: id, minutes: 30, last_done: null, changed, train_key: `saved:${id}` },
    items,
  });
  const mine = {
    ...saved,
    workouts: [workout('w1', '2027-01-03'), workout('w2', '2027-01-01', [])],
  };
  const list = ownThings(mine as unknown as Saved, [
    program('coach'),
    program('p1', { own: true, changed: '2027-01-02', facts: ['3 days a week'], week: [] }),
    program('p2', {
      ...{ own: true, changed: '2026-12-01' },
      progress: { status: 'Week 2 · Pull', percent: 20, finished: false },
    }),
  ]);
  assert.deepEqual(
    list.map((t) => `${t.title}: ${t.text}`),
    [
      'p2: Week 2 · Pull',
      'w1: 1 exercise · 30 min',
      'p1: 3 days a week',
      'w2: 0 exercises · 30 min',
    ],
  );
  assert.equal(list[1].picture, '/p.webp');
  assert.equal(list[3].start, undefined); // nothing in it to start
  assert.deepEqual(ownThings(undefined, []), []);
});
