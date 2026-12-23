import assert from 'node:assert/strict';
import test from 'node:test';

import { hints, shown, toLog } from './sets.ts';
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
