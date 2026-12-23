import assert from 'node:assert/strict';
import test from 'node:test';

import { applyPending, clock, enqueue, nextItem } from './outbox.ts';
import type { SetOp } from './outbox.ts';
import type { Row, Workout } from './types.ts';

const row = (done = false): Row => ({
  done,
  weight: '',
  weight_kg: null,
  reps: null,
  seconds: null,
  minutes: null,
  at: null,
  suggested: { weight: '50', reps: '10', seconds: '', minutes: '' },
});
const workout = (...rows: Row[][]): Workout =>
  ({
    id: 'w',
    progress: { done: 0, total: 0 },
    items: rows.map((r, i) => ({ key: `k${i}`, rows: r, done: 0, total: r.length })),
  }) as unknown as Workout;
const op = (over: Partial<SetOp> = {}): SetOp => ({
  id: 'a',
  wid: 'w',
  key: 'k0',
  row: 0,
  action: 'log',
  values: {},
  units: 'imperial',
  done_at: '2026-12-22T10:00:00Z',
  ...over,
});

test('a tick with nothing typed logs the suggested numbers', () => {
  const w = applyPending(workout([row(), row()]), [op({ values: { reps: '8' } })])!;
  assert.equal(w.items[0].rows[0].weight, '50');
  assert.equal(w.items[0].rows[0].reps, 8);
  assert.deepEqual(w.progress, { done: 1, total: 2 });
  assert.equal(w.items[0].done, 1);
});

test('an undo replaces an unsent tick for the same set only', () => {
  let ops = enqueue([], op());
  ops = enqueue(ops, op({ id: 'b', row: 1 }));
  ops = enqueue(ops, op({ id: 'c', action: 'undo' }));
  assert.deepEqual(
    ops.map((o) => o.id),
    ['b', 'c'],
  );
  const w = applyPending(workout([row(true), row()]), ops)!;
  assert.deepEqual(
    w.items[0].rows.map((r) => r.done),
    [false, true],
  );
});

test("another workout's sets are left alone", () => {
  const w = applyPending(workout([row()]), [op({ wid: 'other' })])!;
  assert.equal(w.items[0].rows[0].done, false);
  assert.equal(applyPending(null, [op()]), null);
});

test('next goes forward, then back to what was skipped, then stops', () => {
  const w = applyPending(workout([row()], [row()], [row()]), [op({ key: 'k1' })])!;
  assert.equal(nextItem(w, 0), 2);
  assert.equal(nextItem(w, 2), 0);
  const all = applyPending(w, [op(), op({ key: 'k2' })])!;
  assert.equal(nextItem(all, 0), -1);
});

test('clock', () => {
  assert.equal(clock(65), '1:05');
  assert.equal(clock(3725), '1:02:05');
  assert.equal(clock(-3), '0:00');
});
