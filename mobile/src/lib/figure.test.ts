import assert from 'node:assert/strict';
import { test } from 'node:test';

import { GROUPS, TAPS } from '../art/mixer.ts';
import { groupAt, groupShapes, levelShapes, type Side, toFigure } from './figure.ts';

const middle = (shape: number[]) => {
  const n = shape.length / 2;
  const sum = (from: number) => shape.reduce((t, v, i) => t + (i % 2 === from ? v : 0), 0) / n;
  return [sum(0), sum(1)] as const;
};

test('a tap in the middle of a muscle picks that muscle', () => {
  for (const side of ['mf', 'mb'] as Side[]) {
    for (const region of TAPS[side]) {
      const biggest = [...region.p].sort((a, b) => b.length - a.length)[0];
      assert.equal(groupAt(side, ...middle(biggest), 30), region.g, `${side} ${region.g}`);
    }
  }
});

test('a tap just beside a thin muscle still counts, one in the air or on the face does not', () => {
  const forearm = TAPS.mf.find((r) => r.g === 'forearms')!.p[0];
  const x = Math.min(...forearm.filter((_, i) => i % 2 === 0));
  const y = forearm[forearm.indexOf(x) + 1];
  assert.equal(groupAt('mf', x - 12, y, 30), 'forearms');
  assert.equal(groupAt('mf', x - 60, y, 30), null);
  assert.equal(groupAt('mf', 364, 150, 30), null);
});

test('every group on the body can be drawn and tapped', () => {
  const drawn = new Set(
    (['mf', 'mb'] as Side[]).flatMap((side) => groupShapes(side).groups.map(([key]) => key)),
  );
  assert.deepEqual(
    [...drawn].sort(),
    GROUPS.filter((g) => g.onBody)
      .map((g) => g.key)
      .sort(),
  );
  assert.ok(groupShapes('mf').rest.length > 100);
});

test('screen spots land on the drawing whatever its size', () => {
  const at = toFigure('mf', 100, 200, 200, 400);
  assert.ok(Math.abs(at.x - (42 + 645 / 2)) < 0.01);
  assert.ok(Math.abs(at.y - (90 + 1269 / 2)) < 0.01);
});

test('every muscle is drawn once, under how much it was trained', () => {
  const none = levelShapes('mb', {});
  assert.ok(none.levels[0] && !none.levels[1] && !none.levels[2] && !none.levels[3]);
  // The rotator cuff has no shape of its own: it's drawn on the rear delts.
  const some = levelShapes('mb', { lats: 3, rotator_cuff: 1, chest: 2 });
  assert.ok(some.levels[3] && some.levels[1] && !some.levels[2]);
  assert.equal(some.rest, none.rest);
  assert.equal(some.levels.join('').length, none.levels[0].length);
});
