import assert from 'node:assert/strict';
import test from 'node:test';

import { hints, placeholder, shown, sourcePath, toLog } from './sets.ts';
import type { WorkoutItem } from './types.ts';

const row = (over = {}) => ({
  done: false,
  weight: '',
  weight_kg: null,
  reps: null,
  seconds: null,
  minutes: null,
  at: null,
  suggested: { weight: '', reps: '10', seconds: '', minutes: '' },
  ...over,
});
const item = (over = {}) =>
  ({
    key: 'k',
    kind: 'weight_reps',
    rows: [row(), row(), row()],
    ...over,
  }) as unknown as WorkoutItem;

test('the weight of the last set carries to the next ones', () => {
  const it = item({ rows: [row({ done: true, weight: '135', reps: 8 }), row(), row()] });
  assert.equal(hints(it, 2, {}).weight, '135');
  assert.equal(hints(it, 2, { 'k:1': { weight: '140' } }).weight, '140');
  assert.deepEqual(toLog(it, 1, {}), { values: { weight: '135', reps: '10' } });
});

test('what you typed wins, commas count as points, and a count is needed', () => {
  assert.deepEqual(toLog(item(), 0, { 'k:0': { weight: '22,5', reps: '6' } }), {
    values: { weight: '22.5', reps: '6' },
  });
  const timed = item({ kind: 'seconds' });
  assert.deepEqual(toLog(timed, 0, {}), { missing: 'seconds' });
  assert.deepEqual(toLog(timed, 0, { 'k:0': { seconds: '0' } }), { missing: 'seconds' });
});

test('a ticked set shows what was logged', () => {
  const it = item({ rows: [row({ done: true, weight: '50', reps: 9 })] });
  assert.equal(shown(it, 0, 'reps', { 'k:0': { reps: '4' } }), '9');
});

test('an empty box shows the range, and a tick logs its middle', () => {
  const it = item({ rows: [row({ hint: '8–12' }), row()] });
  assert.equal(placeholder(it, 0, 'reps', {}), '8–12');
  assert.equal(shown(it, 0, 'reps', {}), '');
  assert.deepEqual(toLog(it, 0, {}), { values: { weight: '', reps: '10' } });
  assert.equal(placeholder(it, 1, 'reps', {}), '10'); // a workout saved before ranges came along
  assert.equal(placeholder(it, 0, 'weight', {}), '–');
});

test('the title knows the screen a workout came from', () => {
  assert.equal(sourcePath({ key: 'session:push:beginner:gym:' }), '/session/push');
  assert.equal(sourcePath({ key: 'exercise:push-up' }), '/exercise/push-up');
  const day = { hub: 'ppl', week: 2, day: 'pull', level: 'beginner', env: 'gym' };
  assert.equal(
    sourcePath({ key: 'program:ppl-beginner:2:pull', ...day }),
    '/program/ppl/day?week=2&day=pull&level=beginner&env=gym',
  );
  assert.equal(sourcePath({ key: 'mix:chest:beginner:gym' }), null);
  assert.equal(sourcePath({}), null);
});
