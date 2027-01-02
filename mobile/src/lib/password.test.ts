import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import { ratePassword } from './password.ts';

type Case = { password: string; username?: string; email?: string; level: number };

test('a password is rated like on the server and the website', () => {
  const file = new URL('../../../backend/tests/password_cases.json', import.meta.url);
  const { cases } = JSON.parse(readFileSync(file, 'utf8')) as { cases: Case[] };
  assert.ok(cases.length > 20);
  for (const c of cases) {
    assert.equal(ratePassword(c.password, c.username, c.email).level, c.level, c.password);
  }
});
