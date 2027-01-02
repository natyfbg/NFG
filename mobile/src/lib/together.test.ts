import assert from 'node:assert/strict';
import { test } from 'node:test';

import { blocks, joined, matesOf, togetherText, turn, yourTurn } from './together.ts';

const it = (done: number, total: number, together = 0) => ({
  done,
  rows: Array(total).fill(0),
  together,
});

test('a circuit goes round, one set of each', () => {
  const items = [it(0, 3, 1), it(0, 3, 1), it(0, 3, 1), it(0, 3)];
  const seen = [0];
  for (let i = 0, at = 0; i < 9; i++) {
    const next = turn(items, at, 1);
    items[at].done += 1;
    if (next < 0) break;
    seen.push((at = next));
  }
  assert.deepEqual(seen, [0, 1, 2, 0, 1, 2, 0, 1, 2]);
  assert.equal(turn(items, 3, 1), -1); // on its own
});

test('it opens where the round was left', () => {
  assert.equal(yourTurn([it(2, 3, 1), it(1, 3, 1), it(1, 3, 1)], 0), 1);
  assert.equal(yourTurn([it(1, 3, 1), it(1, 3, 1)], 0), 0);
  assert.equal(yourTurn([it(1, 3), it(0, 3)], 0), 0);
});

test('a set done out of turn is caught up', () => {
  assert.equal(turn([it(2, 3, 1), it(0, 3, 1)], 0, 0), 1);
  assert.equal(turn([it(1, 3, 1), it(3, 3, 1)], 0, 1), 0); // the other one is finished
});

test('who goes together, and what it says above them', () => {
  const items = [it(0, 3, 1), it(0, 3, 1), it(0, 3, 2), it(0, 3, 2), it(0, 3)];
  assert.equal(matesOf(items, 0).length, 2);
  assert.deepEqual(matesOf(items, 4), []);
  assert.deepEqual(matesOf([it(0, 3, 1), it(0, 3)], 0), []); // the other was taken out
  assert.deepEqual(
    items.map((_, i) => joined(items, i)),
    [false, true, false, true, false],
  );
  assert.deepEqual(
    blocks([...items, it(0, 1)]).map((b) => [b.from, b.items.length]),
    [
      [0, 2],
      [2, 2],
      [4, 2],
    ],
  );
  assert.deepEqual(togetherText(2, 3, '60s'), ['Superset', 'One set of each, then rest 60 s']);
  assert.deepEqual(togetherText(6, 3, '90s'), ['Circuit', '3 rounds, rest 90 s after each']);
  assert.deepEqual(togetherText(3, 1, ''), ['Circuit', '1 round']);
});
