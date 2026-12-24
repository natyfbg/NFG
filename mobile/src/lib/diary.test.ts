import assert from 'node:assert/strict';
import test from 'node:test';

import {
  type AddOp,
  blankDay,
  dayNow,
  type DiaryOp,
  helping,
  inUnits,
  isWeight,
  note,
  readDiary,
  request,
  told,
  typed,
  weighedNow,
  withEntry,
} from './diary.ts';
import type { FoodDay, FoodEntry } from './types.ts';

const D = '2026-12-24';
const food = (id: string, kcal: number, protein = 10): FoodEntry => ({
  id,
  name: id,
  recipe: null,
  servings: null,
  kcal,
  protein,
  carbs: 0,
  fat: 0,
});
const add = (id: string, kcal: number, date = D): AddOp => ({
  id,
  action: 'add',
  date,
  entry: food(id, kcal),
});
const day: FoodDay = {
  ...blankDay(D),
  entries: [food('s1', 500), food('s2', 300)],
  totals: { kcal: 800, protein: 20, carbs: 0, fat: 0 },
};
const form = (x: object) => ({ name: '', kcal: '', protein: '', carbs: '', fat: '', ...x });

test('what is typed becomes a line, with the calories worked out when left empty', () => {
  assert.deepEqual(typed(form({ name: ' Rice ', kcal: '320', protein: '6,5' }), 'a'), {
    ...food('a', 320, 6.5),
    name: 'Rice',
  });
  const macros = typed(form({ protein: '30', carbs: '40', fat: '10' }), 'a') as FoodEntry;
  assert.deepEqual([macros.kcal, macros.name], [370, 'Quick add']);
  for (const bad of [{}, { kcal: '0' }, { kcal: 'a' }, { kcal: '5001' }, { fat: '1.2.3' }])
    assert.ok('problem' in typed(form(bad), 'a'), JSON.stringify(bad));
});

test('a recipe counts by the serving', () => {
  const bowl = { slug: 'bowl', name: 'Bowl', kcal: 510, protein: 41.2, carbs: 50, fat: 12 };
  const half = helping(bowl, 0.5, 'a');
  assert.deepEqual([half.kcal, half.protein, half.recipe, half.servings], [255, 20.6, 'bowl', 0.5]);
  const [path, body] = request({ id: 'a', action: 'add', date: D, entry: half });
  assert.equal(path, '/macros/log');
  assert.deepEqual(body, { recipe: 'bowl', servings: 0.5, date: D, client_id: 'a' });
});

test('the day shows what the server has not heard, and only that day', () => {
  const ops: DiaryOp[] = [
    add('p1', 200),
    add('old', 999, '2026-12-23'),
    { id: 't', action: 'take', date: D, entry: 's1' },
  ];
  const now = dayNow(day, ops);
  assert.deepEqual(
    now.entries.map((e) => e.id),
    ['s2', 'p1'],
  );
  assert.equal(now.totals.kcal, 500);
  assert.equal(dayNow(day, []), day);
  assert.deepEqual(dayNow(blankDay(D), [add('p1', 200)]).totals.kcal, 200);
});

test('nothing is counted twice while the answer comes in', () => {
  // The server's copy is in the day before the op is gone.
  const heard = withEntry(day, { ...food('s3', 200), client: 'p1' });
  assert.equal(dayNow(heard, [add('p1', 200)]).totals.kcal, 1000);
  assert.equal(dayNow(heard, []).totals.kcal, 1000);
  const { client, ...plain } = food('s3', 200) as FoodEntry;
  assert.equal(client, undefined);
  assert.equal(dayNow(withEntry(day, plain), [add('p1', 200)]).totals.kcal, 1200);
  assert.equal(withEntry(heard, { ...food('s3', 200), client: 'p1' }), heard);
});

test('taken out before it was sent: never sent', () => {
  const ops = note(note([], add('p1', 200)), { id: 't', action: 'take', date: D, entry: 'p1' });
  assert.deepEqual(ops, []);
});

test('taken out while it is on its way: goes by its new name', () => {
  const p1 = add('p1', 200);
  const ops = note([p1], { id: 't', action: 'take', date: D, entry: 'p1' }, 'p1');
  assert.equal(ops.length, 2);
  assert.equal(dayNow(day, ops).totals.kcal, 800);
  const left = told(ops, p1, 's9');
  assert.deepEqual(request(left[0]), ['/macros/log/s9']);
});

test('one weight a day: the last one goes, and taking it out takes it back', () => {
  const weigh = (id: string, weight: string): DiaryOp => ({
    id,
    action: 'weigh',
    date: D,
    weight,
    units: 'imperial',
  });
  const ops = note(note([], weigh('a', '180')), weigh('b', '181'));
  assert.deepEqual(
    ops.map((o) => o.id),
    ['b'],
  );
  assert.equal(weighedNow(ops).get(D)?.weight, '181');
  assert.deepEqual(note(ops, { id: 'x', action: 'unweigh', date: D }), []);
  // One the server has: it has to be told.
  const gone = note([], { id: 'x', action: 'unweigh', date: D });
  assert.deepEqual(request(gone[0]), [`/macros/weight/${D}`]);
  assert.equal(weighedNow(gone).get(D), null);
  // Sending already: the new one goes after it.
  assert.equal(note([weigh('a', '180')], weigh('b', '181'), 'a').length, 2);
});

test('weights: what counts as one, and pounds or kilograms', () => {
  assert.ok(isWeight('180,5', 'imperial') && isWeight('80', 'metric'));
  for (const bad of ['', 'x', '7', '1.2.3', '900'])
    assert.ok(!isWeight(bad, 'imperial') && !isWeight(bad, 'metric'), bad);
  const op = { id: 'a', action: 'weigh', date: D, weight: '100', units: 'metric' } as const;
  assert.equal(inUnits(op, 'metric'), 100);
  assert.equal(inUnits(op, 'imperial').toFixed(1), '220.5');
});

test('whatever is on the phone can be read', () => {
  assert.deepEqual(readDiary(null), []);
  assert.deepEqual(readDiary('{broken'), []);
  assert.deepEqual(readDiary('{}'), []);
  assert.equal(readDiary(JSON.stringify([add('a', 1)])).length, 1);
});
