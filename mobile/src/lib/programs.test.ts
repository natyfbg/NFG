import assert from 'node:assert/strict';
import { test } from 'node:test';

import { homeShelf, trainPrograms } from './programs.ts';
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
const names = (list: ProgramCard[]) => list.map((p) => p.slug).join('');

test('the one they are in first, then theirs by goal', () => {
  assert.equal(names(trainPrograms(all, 'build_muscle')), 'dcabe');
  assert.equal(names(trainPrograms(all, '')), 'dabce');
});

test('a chip shows only its own', () => {
  assert.equal(names(trainPrograms(all, '', 'recomp')), 'de');
  assert.equal(names(trainPrograms(all, '', 'home')), 'bce');
});

test('Home shows six, the one they are in first', () => {
  const list = homeShelf([...all, card('f'), card('g')]);
  assert.equal(list.map((p) => p.slug).join(''), 'dabcef');
});

test('one without a goal comes last, their own are not in it', () => {
  const own = { ...card('x', 'build_muscle'), own: true };
  assert.equal(names(trainPrograms([own, card('y'), ...all], 'recomp')), 'deabcy');
});
