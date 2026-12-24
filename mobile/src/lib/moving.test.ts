import assert from 'node:assert/strict';
import test from 'node:test';

import { CLEAR, develop, mix, outline, progress } from './moving.ts';
import type { Moving } from './types.ts';

// A dot and a triangle; then a bar, first behind the triangle and at the end in front.
const picture: Moving = {
  size: [100, 100],
  round: false,
  still: 2,
  seconds: 1,
  halo: 4,
  paints: [
    ['#888888', 0.5],
    ['', 1],
    ['#444444', 1],
  ],
  body: 2,
  paint: [0, 0, 2],
  order: [[0, 2, -2, 1], 0, [0, 1, 2]],
  points: [
    [[10, 10, 4], '', [2, 0, 0]],
    [[0, 0, 10, 0, 10, 10], [10, 0, 10, 0, 10, 0], ''],
    [[0, 50, 80, 50, 80, 54], '', ''],
  ],
};

test('points are added up from moment to moment', () => {
  const { frames, starts } = develop(picture);
  assert.deepEqual(starts, [0, 3, 9, 15]);
  assert.deepEqual(frames[0].slice(0, 5), [10, 10, 4, 0, 0]);
  assert.deepEqual(frames[2].slice(0, 5), [12, 10, 4, 10, 0]);
});

test('every moment draws its own order with the same paths', () => {
  const { layers } = develop(picture);
  const at = (k: number) =>
    layers.filter((l) => l.shapes[k].length).map((l) => [l.paint, ...l.shapes[k]]);
  assert.deepEqual(at(0), [
    [0, 0],
    [CLEAR, 2],
    [2, 2],
    [CLEAR, 1],
    [0, 1],
  ]);
  assert.deepEqual(at(1), at(0));
  assert.deepEqual(at(2), [
    [0, 0, 1],
    [CLEAR, 2],
    [2, 2],
  ]);
});

test('there and back, or round and round', () => {
  assert.equal(progress(false, 1, 0), 0);
  assert.equal(Math.round(progress(false, 1, 0.5) * 100), 50);
  assert.equal(progress(false, 1, 1.1), 1);
  assert.equal(Math.round(progress(false, 1, 1.72) * 100), 50);
  assert.equal(progress(true, 2, 5), 0.5);
});

test('moments are met exactly, and in between it is halfway', () => {
  const { frames, starts } = develop(picture);
  assert.equal(
    outline(frames, starts, [0], mix(false, 3, 0)),
    'M6 10a4 4 0 1 0 8 0a4 4 0 1 0 -8 0z',
  );
  assert.equal(
    outline(frames, starts, [1], mix(false, 3, 0.5)),
    'M15 5Q10 0 15 0Q20 0 20 5Q20 10 15 5z',
  );
  assert.equal(outline(frames, starts, [], mix(false, 3, 1)), 'M0 0');
  assert.deepEqual(mix(true, 8, 0.99).of, [6, 7, 0, 1]);
});
