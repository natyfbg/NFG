import assert from 'node:assert/strict';
import { test } from 'node:test';

import { workoutColor } from './daycolor.ts';

const of = (...colors: (string | null)[]) =>
  colors.map((color) => ({ group: color ? { key: 'x', color } : null }));

test('a workout’s page has its day’s color', () => {
  assert.equal(workoutColor('Full Push', of('#1', '#2')), '#D63A2F');
  assert.equal(workoutColor('Leg day', of('#1', '#2')), '#2E8A5F');
});

test('one exercise, or a name without a day, has its muscle’s', () => {
  assert.equal(workoutColor('Cable Pull-Through', of('#9C3F8C')), '#9C3F8C');
  assert.equal(workoutColor('Tuesday', of('#1', '#2', '#2')), '#2');
});

test('an empty one has none', () => {
  assert.equal(workoutColor('New workout', of(null)), undefined);
});
