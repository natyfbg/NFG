import assert from 'node:assert/strict';
import test from 'node:test';

import {
  applyPending,
  clock,
  current,
  EMPTY,
  emptyWorkout,
  endOp,
  enqueue,
  exerciseWorkout,
  heard,
  importBody,
  isOlder,
  itemRequest,
  MAX_EXERCISES,
  nextItem,
  over,
  readBox,
  rescue,
  summary,
  swapFor,
  withAdded,
  withoutItem,
  withRows,
  withSwap,
} from './outbox.ts';
import type { AddOp, Box, EndOp, NewExercise, RemoveOp, SetOp, SwapOp } from './outbox.ts';
import type { Row, SwapChoice, Workout } from './types.ts';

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

const T0 = '2026-12-22T10:00:00.000Z';
const NOW = '2026-12-22T12:00:00.000Z';
const full = (...rows: Row[][]): Workout => {
  const w = workout(...rows);
  return {
    ...w,
    title: 'Push',
    started_at: T0,
    units: 'imperial',
    unit: 'lb',
    items: w.items.map((i, n) => ({
      ...i,
      slug: `lift-${n}`,
      name: `Lift ${n}`,
      group: null,
      note: '',
      role: 'main',
      target: { sets: i.rows.length, reps: '8-10' },
    })),
  } as Workout;
};
const end = (over: Partial<EndOp> = {}): EndOp => ({
  id: 'e',
  wid: 'w',
  action: 'finish',
  at: '2026-12-22T10:45:00.000Z',
  ...over,
});

test('finishing here hides the workout but keeps its unsent sets in line first', () => {
  const ops = endOp([op()], end());
  assert.deepEqual(
    ops.map((o) => o.action),
    ['log', 'finish'],
  );
  assert.equal(applyPending(full([row()]), ops), null);
  assert.deepEqual(
    endOp([op(), op({ wid: 'other' })], end({ action: 'discard' })).map((o) => o.wid),
    ['other', 'w'],
  );
});

test('a workout started with no signal is the one in progress', () => {
  const mine = { ...full([row()]), id: 'phone-1' };
  const base = { workout: full([row()]), start: null, date: '2026-12-22' };
  const local = { workout: mine, start: null as never, date: '2026-12-22' };
  assert.equal(current({ ...EMPTY, base, local })?.id, 'phone-1');
  assert.equal(current({ ...EMPTY, base })?.id, 'w');
  assert.equal(current(EMPTY), null);
});

test('what the server says replaces its copy, unless sets for it are still waiting', () => {
  const start = { from: 'session', p: 'push', level: 'beginner', env: 'gym', add: [] } as const;
  const base = { workout: full([row()]), start: { ...start, add: [] }, date: '2026-12-22' };
  const newer = full([row(true)]);
  const same = heard({ ...EMPTY, base }, newer, '2026-12-23');
  assert.equal(same.base?.workout, newer);
  assert.deepEqual([same.base?.start?.from, same.base?.date], ['session', '2026-12-22']);
  assert.equal(heard({ ...EMPTY, base }, null, '2026-12-23').base, null);
  const waiting = { ...EMPTY, base, ops: [op()] };
  assert.equal(heard(waiting, null, '2026-12-23'), waiting);
  assert.equal(heard(waiting, { ...newer, id: 'other' }, '2026-12-23'), waiting);
  assert.equal(over({ ...EMPTY, base }, 'w').base, null);
  assert.equal(over({ ...EMPTY, base }, 'other').base, base);
});

test('a workout the server closed is sent whole, with its own times', () => {
  const base = { workout: full([row(true), row()], [row()]), start: null, date: '2026-12-22' };
  const box: Box = { ...EMPTY, base, ops: endOp([op({ row: 1 })], end()) };
  const out = rescue(box, 'w', NOW);
  assert.deepEqual(out.ops, []);
  assert.equal(out.uploads[0].client_id, 'w');
  assert.equal(out.uploads[0].finished_at, '2026-12-22T10:45:00.000Z');
  assert.equal(out.uploads[0].workout.progress.done, 2);
  // Not finished here: it ended with its last set.
  const left = rescue({ ...box, ops: [op({ row: 1, done_at: NOW })] }, 'w', '2026-12-23T00:00:00Z');
  assert.equal(left.uploads[0].finished_at, NOW);
});

test('nothing is made up when there is nothing to rescue', () => {
  const base = { workout: full([row()]), start: null, date: '2026-12-22' };
  assert.deepEqual(rescue({ ...EMPTY, base, ops: [end()] }, 'w', NOW).uploads, []);
  assert.deepEqual(rescue({ ...EMPTY, ops: [op()] }, 'w', NOW), EMPTY);
  const thrown = { ...EMPTY, base, ops: endOp([op()], end({ action: 'discard' })) };
  assert.deepEqual(rescue(thrown, 'w', NOW).uploads, []);
});

test('what is sent names every set, done or not', () => {
  const w = applyPending(full([row(), row()]), [op({ values: { reps: '8' } })])!;
  const start = { from: 'session', p: 'push', level: 'beginner', env: 'gym', add: [] } as const;
  const body = importBody({
    client_id: 'phone-1',
    start: { ...start, add: [] },
    workout: w,
    finished_at: NOW,
    date: '2026-12-22',
  }) as { p: string; items: { slug: string; rows: object[] }[] };
  assert.equal(body.p, 'push');
  assert.deepEqual(body.items[0].rows, [
    { done: true, weight: '50', reps: 8, seconds: null, minutes: null, done_at: op().done_at },
    { done: false },
  ]);
});

test("the summary made here reads like the server's", () => {
  const w = applyPending(full([row(), row()], [row()]), [
    op({ values: { weight: '135', reps: '10' } }),
    op({ row: 1, values: { weight: '135', reps: '8' } }),
  ])!;
  const s = summary(w, 'phone-1', '2026-12-22T10:45:00.000Z');
  assert.equal(s.volume, '2,430 lb');
  assert.equal(s.minutes, 45);
  assert.deepEqual(
    s.items[0].sets.map((x) => x.text),
    ['135 lb × 10', '135 lb × 8'],
  );
  assert.deepEqual(s.skipped, ['Lift 1']);
});

test('adding and removing sets', () => {
  const w = full([row(true)]);
  const more = withRows(w, 'k0', 'add');
  assert.deepEqual(more.progress, { done: 1, total: 2 });
  assert.equal(more.items[0].rows[1].suggested.weight, '50');
  assert.equal(withRows(more, 'k0', 'remove').items[0].rows.length, 1);
  assert.equal(withRows(w, 'k0', 'remove').items[0].rows.length, 1); // never the last one
});

test('what an older version of the app saved still reads', () => {
  assert.equal(readBox(JSON.stringify([op()])).ops.length, 1);
  assert.deepEqual(readBox('not json'), EMPTY);
  assert.deepEqual(readBox(null), EMPTY);
});

test('versions', () => {
  assert.ok(isOlder('0.1.0', '0.2'));
  assert.ok(isOlder('0.9.1', '0.10.0'));
  assert.ok(!isOlder('0.2.0', '0.2'));
  assert.ok(!isOlder('1.0', '0.9.9'));
});

const plan = (...rows: Row[][]): Workout => {
  const w = workout(...rows);
  const items = w.items.map((i) => ({ ...i, slug: i.key, target: { sets: 3, reps: '8–10' } }));
  return { ...w, items };
};
const pick: SwapChoice = {
  slug: 'db',
  name: 'Dumbbells',
  equipment: 'Dumbbells',
  group: null,
  kind: 'weight_reps',
  reps: '8–10',
  works: { primary: ['chest'], secondary: [] },
  suggested: { weight: '', reps: '9', seconds: '', minutes: '' },
  hint: '8–10',
};
const swapOp = { id: 's', wid: 'w', key: 'k0', action: 'swap', pick, new_key: 'new1' } as SwapOp;

test('a swap before any set replaces the exercise, and can be swapped back', () => {
  const w = withSwap(plan([row(), row(), row()], [row()]), 'k0', pick, 'new1');
  assert.deepEqual(
    w.items.map((i) => [i.key, i.rows.length]),
    [
      ['new1', 3],
      ['k1', 1],
    ],
  );
  assert.equal(w.items[0].swaps![0].slug, 'k0');
  assert.equal(withSwap(w, 'k0', pick, 'new1'), w); // the server already did it
});

test('sets done before a swap stay with the old exercise, the rest go to the new one', () => {
  let ops = enqueue([], op());
  ops = [...ops, swapOp];
  ops = enqueue(ops, op({ id: 'n', key: 'new1' }));
  const w = applyPending(plan([row(), row(), row()]), ops)!;
  assert.deepEqual(
    w.items.map((i) => [i.key, i.done, i.total]),
    [
      ['k0', 1, 1],
      ['new1', 1, 2],
    ],
  );
  assert.deepEqual(w.progress, { done: 2, total: 3 });
  // Undoing that first set comes after the swap, or the swap would find nothing to keep.
  ops = enqueue(ops, op({ id: 'u', action: 'undo' }));
  assert.deepEqual(
    ops.map((o) => o.id),
    ['a', 's', 'n', 'u'],
  );
});

test('a swapped workout the server closed is sent whole, with the new exercise', () => {
  const base = { workout: plan([row(), row()]), start: null, date: '2026-12-23' };
  const ops = [swapOp, op({ key: 'new1' })];
  const [up] = rescue({ ...EMPTY, base, ops }, 'w', '2026-12-23T11:00:00Z').uploads;
  const body = importBody(up) as { items: { key: string; slug: string }[] };
  assert.deepEqual([body.items[0].key, body.items[0].slug], ['new1', 'db']);
});

const plank: NewExercise = {
  ...pick,
  ...{ slug: 'plank', name: 'Plank', kind: 'seconds', reps: '30–45 s', hint: '30–45' },
  suggested: { weight: '', reps: '', seconds: '38', minutes: '' },
  ...{ sets: 2, rest_seconds: 60 },
};
const addOp: AddOp = {
  ...{ id: 'p', wid: 'w', key: 'new2', action: 'add', pick: plank, level: 'beginner' },
};
const removeOp = (key: string): RemoveOp => ({ id: `r-${key}`, wid: 'w', key, action: 'remove' });

test('an exercise added with no signal can be logged at once', () => {
  let ops: Box['ops'] = [addOp];
  ops = enqueue(ops, op({ key: 'new2' }));
  ops = enqueue(ops, op({ id: 'b', key: 'new2', row: 1 }));
  const w = applyPending(plan([row()]), ops)!;
  assert.deepEqual(w.progress, { done: 2, total: 3 });
  assert.equal(w.items[1].rows[0].seconds, 38);
  assert.equal(w.items[1].rest_seconds, 60);
  assert.equal(withAdded(w, plank, 'new2'), w); // the server already did it
  assert.equal(nextItem(w), 0);
});

test('one exercise on its own starts with no signal, as the server would start it', () => {
  const w = exerciseWorkout(plank, 'imperial');
  assert.equal(w.source.key, `exercise:${plank.slug}`);
  assert.equal(w.title, plank.name);
  assert.deepEqual([w.items.length, w.progress.total], [1, plank.sets]);
  assert.match(w.items[0].key, /^[A-Za-z0-9]{4,32}$/); // what the server takes
});

test('one taken out is gone, unless a set of it is done', () => {
  const w = plan([row(true), row()], [row()]);
  assert.deepEqual(
    applyPending(w, [removeOp('k0'), removeOp('k1')])!.items.map((i) => i.key),
    ['k0'],
  );
  // added and thought better of, all with no signal
  assert.equal(applyPending(plan([row()]), [addOp, removeOp('new2')])!.items.length, 1);
  assert.equal(withoutItem(plan([row()]), 'k0').items.length, 0);
});

test('an empty workout fills up to the limit', () => {
  let w = emptyWorkout('metric');
  assert.deepEqual([w.unit, w.items.length, nextItem(w)], ['kg', 0, -1]);
  for (let i = 0; i < MAX_EXERCISES + 5; i++) w = withAdded(w, plank, `n${i}`);
  assert.equal(w.items.length, MAX_EXERCISES);
});

test('any exercise can take the place of another; the reps stay if counted the same way', () => {
  const [item] = plan([row()]).items;
  const old = { ...item, kind: 'weight_reps' as const, target: { sets: 1, reps: '5' } };
  assert.equal(swapFor(old, plank), plank);
  const same = swapFor(old, pick);
  assert.deepEqual([same.slug, same.reps, same.suggested.weight], ['db', '5', '']);
});

test('what the server is asked for', () => {
  assert.deepEqual(itemRequest(addOp, 'metric'), [
    '/workout/items',
    {
      wid: 'w',
      action: 'add',
      slug: 'plank',
      new_key: 'new2',
      level: 'beginner',
      units: 'metric',
    },
  ]);
  assert.deepEqual(itemRequest(removeOp('k0'), 'metric')[1], {
    ...{ wid: 'w', key: 'k0', action: 'remove', units: 'metric' },
  });
  assert.equal(itemRequest(swapOp, 'metric')[0], '/workout/swap');
});
