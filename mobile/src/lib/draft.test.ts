import assert from 'node:assert/strict';
import { test } from 'node:test';

import { MOST_IN_A_DAY, picks, withDay } from './draft.ts';
import type { OwnDay } from './types.ts';

const push = { token: 'session:push', base: 'session~push' } as unknown as OwnDay;

test('a day changed by hand remembers what it was', () => {
  assert.equal(picks(push, ['a', 'b', 'a']), 'pick:session~push:a.b');
  assert.equal(picks(null, ['a']), 'pick::a');
  assert.equal(picks(push, []), ''); // nothing left is rest
  const many = Array.from({ length: 40 }, (_, i) => `x${i}`);
  assert.equal(picks(null, many).split('.').length, MOST_IN_A_DAY);
});

test('one day changes, the rest stays', () => {
  const draft = { of: 'mine-1', weeks: 8, d0: 'session:push' };
  assert.deepEqual(withDay(draft, 4, 'mix:chest.back'), { ...draft, d4: 'mix:chest.back' });
  assert.deepEqual(withDay(draft, 0, ''), { ...draft, d0: '' });
});
