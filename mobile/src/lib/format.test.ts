import assert from 'node:assert/strict';
import { test } from 'node:test';

import { maintenance, restText, thousands } from './format.ts';

test('rest reads like on the website', () => {
  assert.equal(restText(45), '45 s');
  assert.equal(restText(90), '90 s');
  assert.equal(restText(120), '2 min');
  assert.equal(restText(150), '2½ min');
  assert.equal(restText(180), '3 min');
  assert.equal(restText(135), '135 s');
});

test('thousands get a comma', () => {
  assert.equal(thousands(2400.4), '2,400');
  assert.equal(thousands(980), '980');
});

test('maintenance says when the weekly check changed it', () => {
  assert.equal(maintenance({ tdee: 2650 }), 'Maintenance is about 2,650 kcal a day.');
  assert.equal(
    maintenance({ tdee: 2450, adjusted: -200 }),
    'Maintenance is about 2,450 kcal a day, 200 less than the formula says, going by your weight.',
  );
});
