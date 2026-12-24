import assert from 'node:assert/strict';
import test from 'node:test';

import { MOVES } from '../art/moves.ts';
import { pose } from './motion.ts';

test('a shape moves between its drawn poses and stops at the ends', () => {
  const parts = 'M% %L% 10'.split('%');
  const frames = [
    [0, 0, 10],
    [10, 5, 10],
    [20, 5, -10],
  ];
  assert.equal(pose(parts, frames, 0), 'M0 0L10 10');
  assert.equal(pose(parts, frames, 0.5), 'M5 2.5L10 10');
  assert.equal(pose(parts, frames, 1.25), 'M12.5 5L5 10');
  assert.equal(pose(parts, frames, 2), 'M20 5L-10 10');
  assert.equal(pose(parts, frames, 9), 'M20 5L-10 10');
});

test('the drawings the app carries have a number for every gap', () => {
  for (const figure of Object.values(MOVES)) {
    for (const s of figure.shapes) {
      if (!s.n) continue;
      for (const at of [0, 3.3, s.n.length - 1]) {
        assert.doesNotMatch(pose(s.d.split('%'), s.n, at), /undefined|NaN|%/);
      }
    }
  }
});
