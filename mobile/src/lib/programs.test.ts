import assert from 'node:assert/strict';
import { test } from 'node:test';

import { homeShelf, programSections } from './programs.ts';
import type { ProgramCard } from './types.ts';

const card = (slug: string, goal_key?: string, where = '', started = false) =>
  ({
    slug,
    goal_key,
    where,
    progress: started ? { status: '', percent: 5, finished: false } : null,
  }) as unknown as ProgramCard;
const all = [
  card('a', 'lose_fat', 'gym'),
  card('b', 'lose_fat', 'home'),
  card('c', 'build_muscle'),
  card('d', 'recomp', 'gym', true),
  card('e', 'recomp', 'home'),
];
const shape = (list: ReturnType<typeof programSections>) =>
  list.map((s) => `${s.title}: ${s.items.map((p) => p.slug).join('')}`);

test('programs under their goal, theirs first, after the one they are in', () => {
  assert.deepEqual(shape(programSections(all, 'build_muscle')), [
    'Keep going: d',
    'Build muscle: c',
    'Lose fat: ab',
    'Lose fat and build muscle: e',
  ]);
  assert.equal(programSections(all, '')[1].title, 'Lose fat');
});

test('a chip shows only its own, the one they are in included', () => {
  assert.deepEqual(shape(programSections(all, '', 'recomp')), ['Lose fat and build muscle: de']);
  assert.deepEqual(shape(programSections(all, '', 'home')), ['At home: bce']);
});

test('Home shows six, the one they are in first', () => {
  const list = homeShelf([...all, card('f'), card('g')]);
  assert.equal(list.map((p) => p.slug).join(''), 'dabcef');
});

test('an older server: one list, no headings', () => {
  assert.deepEqual(shape(programSections([card('x'), card('y')], 'recomp')), [': xy']);
});

test('their own come after the one they are in, and stay when that is one of them', () => {
  const own = (slug: string, started = false) => ({
    ...card(slug, 'build_muscle', 'gym', started),
    own: true,
  });
  assert.deepEqual(shape(programSections([own('x'), ...all], '')).slice(0, 3), [
    'Keep going: d',
    'Your own: x',
    'Lose fat: ab',
  ]);
  assert.deepEqual(shape(programSections([own('x', true), ...all], '')).slice(0, 2), [
    'Keep going: xd',
    'Your own: ',
  ]);
  assert.deepEqual(shape(programSections([own('x')], '')), ['Your own: x']);
  assert.deepEqual(shape(programSections([own('x'), ...all], '', 'build_muscle')), [
    'Build muscle: xc',
  ]);
});
