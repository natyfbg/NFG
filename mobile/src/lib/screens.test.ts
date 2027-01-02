import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import test from 'node:test';

const APP = new URL('../app/', import.meta.url);

test('every screen is for members or named as open to all', () => {
  const files = (readdirSync(APP, { recursive: true }) as string[])
    .filter((f) => f.endsWith('.tsx') && !f.includes('_layout') && !f.startsWith('(tabs)'))
    .map((f) => f.replaceAll('\\', '/').replace('.tsx', ''));
  const layout = readFileSync(new URL('_layout.tsx', APP), 'utf8');
  const missing = files.filter((f) => ![`'${f}'`, `"${f}"`].some((name) => layout.includes(name)));
  assert.deepEqual(missing, []);
});
