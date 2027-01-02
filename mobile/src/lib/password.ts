/** How good a new password is while it's typed: the server's rules (backend/passwords.py)
    without its list of common ones. Tested with backend/tests/password_cases.json. */
const MIN = 8;
const ROWS = ['abcdefghijklmnopqrstuvwxyz', '01234567890123456789', 'qwertyuiopasdfghjklzxcvbnm'];
const BOTH_WAYS = [...ROWS, ...ROWS.map((row) => [...row].reverse().join(''))];

export const PASSWORD_HINT = 'At least 8 characters. Three random words work well.';

/** 0 too short, 1 easy to guess, 2 okay, 3 strong; and the line under the box. */
export type Rating = { level: 0 | 1 | 2 | 3; text: string };

export function ratePassword(typed: string, username = '', email = ''): Rating {
  const password = typed.trim();
  const low = password.toLowerCase();
  const length = [...password].length;
  if (length < MIN) {
    return { level: 0, text: length ? `Too short: ${MIN - length} more` : PASSWORD_HINT };
  }
  if (new Set(low).size < 4) return { level: 1, text: 'Easy to guess: the same few characters' };
  if (BOTH_WAYS.some((row) => row.includes(low))) {
    return { level: 1, text: 'Easy to guess: keys in a row' };
  }
  const names = [username, email.split('@')[0], 'qiltsim'].map((n) => n.trim().toLowerCase());
  if (names.some((n) => n.length >= 4 && low.includes(n) && length - [...n].length < 5)) {
    return { level: 1, text: 'Easy to guess: it’s your name or email' };
  }
  const kinds = [/\p{Ll}/u, /\p{Lu}/u, /\d/, /[^\p{L}\d]/u].filter((k) => k.test(password)).length;
  if (length >= 15 || (length >= 12 && kinds >= 3)) return { level: 3, text: 'Strong' };
  return { level: 2, text: 'Okay. Longer is stronger.' };
}
