import assert from 'node:assert/strict';
import { test } from 'node:test';

import { pictureOf } from './picture.ts';

test('the picture the server names, and the flat one when it names none', () => {
  const art = '/static/img/body/s/squat.webp?v=1';
  assert.deepEqual(pictureOf({ slug: 'squat', art }), { path: art, sketch: true });
  const big = '/static/img/body/s/big/squat.webp?v=2';
  assert.deepEqual(pictureOf({ slug: 'squat', art }, big), { path: big, sketch: true });
  const flat = { path: '/static/img/body/m/squat.svg', sketch: false };
  assert.deepEqual(pictureOf({ slug: 'squat' }), flat);
  assert.deepEqual(pictureOf({ slug: 'squat', art: '' }), flat);
});
