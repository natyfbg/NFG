import assert from 'node:assert/strict';
import test from 'node:test';

import { along, daysBefore, evenly, fitting, nearest, scale } from './chart.ts';

test('the scale has round steps and holds every value', () => {
  assert.deepEqual(scale([181.2, 189.7]).ticks, [180, 185, 190]);
  assert.deepEqual(scale([0, 2320], true).ticks, [0, 1000, 2000, 3000]);
  for (const values of [[80, 80], [80.1, 80.4], [5], [0.5, 140], [12, 12.9, 13.4], [1999, 2001]]) {
    const s = scale(values);
    assert.ok(s.lo <= Math.min(...values) && s.hi >= Math.max(...values), String(values));
    assert.ok(s.ticks.length >= 2 && s.ticks.length <= 6, `${values}: ${s.ticks}`);
    // As written on the axis, no two are the same.
    const words = s.ticks.map((t) => t.toFixed(s.digits));
    assert.equal(new Set(words).size, words.length, String(words));
    assert.ok(
      words.every((w, i) => Number(w) === s.ticks[i]),
      String(words),
    );
  }
  assert.deepEqual(scale([0, 0], true).ticks[0], 0);
});

test('a finger picks the nearest point', () => {
  assert.equal(nearest([0, 0.5, 1], 0.3), 1);
  assert.equal(nearest([0, 0.5, 1], -4), 0);
  assert.equal(nearest([0.1, 0.2, 0.9], 2), 2);
  assert.deepEqual(evenly(3), [0, 0.5, 1]);
  assert.deepEqual(evenly(1), [0.5]);
});

test('words under the chart never touch', () => {
  const months = ['Jan', 'Feb', 'Mar', 'Apr'].map((text, i) => ({ at: i * 0.08, text }));
  assert.deepEqual(
    fitting(months, 270).map((w) => w.text),
    ['Feb', 'Apr'],
  );
  assert.equal(fitting(months, 700).length, 4);
});

test('days along the chart, over months and years', () => {
  assert.deepEqual(
    along(['2026-12-24', '2026-12-09', '2026-11-24'], '2026-12-24', 30),
    [1, 0.5, 0],
  );
  assert.equal(daysBefore('2027-01-05', 30), '2026-12-06');
  assert.equal(daysBefore('2028-03-01', 1), '2028-02-29');
});
