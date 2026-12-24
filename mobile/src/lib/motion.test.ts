import assert from 'node:assert/strict';
import test from 'node:test';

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
