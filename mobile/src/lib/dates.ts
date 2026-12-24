/* Dates as words. Written by hand because phones differ in what Intl they ship. */
const DAYS = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
const MONTHS = [
  'January',
  'February',
  'March',
  'April',
  'May',
  'June',
  'July',
  'August',
  'September',
  'October',
  'November',
  'December',
];

const parts = (iso: string) => {
  const [y, m, d] = iso.split('-').map(Number);
  return { y, m, d, day: new Date(y, m - 1, d).getDay() };
};

/** 2026-12-22 -> Tuesday, December 22 */
export const longDay = (iso: string) => {
  const p = parts(iso);
  return `${DAYS[p.day]}, ${MONTHS[p.m - 1]} ${p.d}`;
};

/** 2026-12-22 -> December 2026 */
export const month = (iso: string) => {
  const p = parts(iso);
  return `${MONTHS[p.m - 1]} ${p.y}`;
};

/** 2026-12-22 -> ['Tue', '22'] */
export const shortDay = (iso: string): [string, string] => {
  const p = parts(iso);
  return [DAYS[p.day].slice(0, 3), String(p.d)];
};

/** 2026-12-22 -> Dec 22 */
export const shortDate = (iso: string) => {
  const p = parts(iso);
  return `${MONTHS[p.m - 1].slice(0, 3)} ${p.d}`;
};
