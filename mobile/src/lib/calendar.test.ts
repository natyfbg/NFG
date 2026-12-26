import assert from 'node:assert/strict';
import { test } from 'node:test';

import { monthOf } from './calendar.ts';

const days = { '2026-10-30': 'a', '2026-12-02': 'b', '2026-12-26': 'c' };

test('a month starts under its weekday and ends with whole weeks', () => {
  const m = monthOf(days, '2026-12-26', '2026-12');
  assert.equal(m.weeks.length, 5);
  assert.deepEqual(
    m.weeks[0].map((d) => d?.n ?? 0),
    [0, 1, 2, 3, 4, 5, 6],
  );
  assert.equal(m.weeks[4].filter(Boolean).length, 4);
  assert.equal(m.weeks[0][2]?.id, 'b');
  const now = m.weeks[3][5];
  assert.ok(now?.today && now.id === 'c' && !now.ahead);
  assert.ok(m.weeks[3][6]?.ahead);
  assert.equal(m.count, 2);
});

test('it turns back to the first workout and never past today', () => {
  assert.deepEqual(
    ['2026-12', '2026-11', '2026-10'].map((k) => {
      const { before, after } = monthOf(days, '2026-12-26', k);
      return [before, after];
    }),
    [
      ['2026-11', ''],
      ['2026-10', '2026-12'],
      ['', '2026-11'],
    ],
  );
  const january = monthOf({ '2025-12-31': 'x' }, '2026-01-03', '2026-01');
  assert.equal(january.before, '2025-12');
  assert.deepEqual(monthOf({}, '2026-01-03', '2026-01').before, '');
});
