import assert from 'node:assert/strict';
import { test } from 'node:test';

import { sameCrash, whatBroke, withoutNames } from './crash.ts';

test('it says what broke, where and on which screen', () => {
  const error = new TypeError("Cannot read property 'sets' of undefined");
  error.stack = `TypeError: Cannot read property 'sets' of undefined
with sam@example.com
    at Exercise (address at /private/var/containers/1F2E/main.jsbundle:1:512345)
    at renderWithHooks (/data/user/0/app/index.android.bundle:1:99)
    at anonymous (native)`;
  assert.deepEqual(whatBroke(error, 'session/[key]'), {
    error: "TypeError: Cannot read property 'sets' of undefined",
    where:
      'at Exercise (main.jsbundle:1:512345)\nat renderWithHooks (index.android.bundle:1:99)\nat anonymous (native)',
    screen: 'session/[key]',
  });
  assert.equal(whatBroke(error, '', true).closed, true);
});

test('anything can be thrown', () => {
  assert.equal(whatBroke('no', 'x').error, 'Error: no');
  assert.equal(whatBroke(undefined, 'x').error, 'Error: undefined');
  const deep = new Error('x'.repeat(5000));
  deep.stack = 'at f (a.js:1:1)\n'.repeat(500);
  const said = whatBroke(deep, 'y'.repeat(500));
  assert.ok(JSON.stringify(said).length < 1000);
});

test('nothing about who', () => {
  assert.equal(
    withoutNames(
      'No sam.b@example.com at https://qiltsim.com/reset?token=abc for 65f0c2aa91b2c3d4e5f60718',
    ),
    'No (email) at https://qiltsim.com/reset for (id)',
  );
});

test('the same thing is said once', () => {
  const [a, b] = [new Error('a'), new Error('b')];
  assert.ok(sameCrash(whatBroke(a, 'x'), whatBroke(a, 'x')));
  assert.ok(!sameCrash(whatBroke(a, 'x'), whatBroke(a, 'y')));
  assert.ok(!sameCrash(whatBroke(a, 'x'), whatBroke(b, 'x')));
});
