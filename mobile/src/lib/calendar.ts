/* The training calendar's months, as the website draws them (backend/progress.py). */

export type Day = { n: number; date: string; id: string; today: boolean; ahead: boolean };
export type Month = {
  key: string;
  weeks: (Day | null)[][];
  /** Days with a workout. */
  count: number;
  /** The months either side, "" when there's nothing to see there. */
  before: string;
  after: string;
};

const pad = (n: number) => String(n).padStart(2, '0');

/** `key` as 2026-12, `days` as { "2026-12-26": workout id }. Weeks start on Monday. */
export function monthOf(days: Record<string, string>, today: string, key: string): Month {
  const [year, month] = key.split('-').map(Number);
  const step = (by: number) => {
    const d = new Date(year, month - 1 + by, 1);
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}`;
  };
  const length = new Date(year, month, 0).getDate();
  const lead = (new Date(year, month - 1, 1).getDay() + 6) % 7;
  const cells: (Day | null)[] = Array.from({ length: lead }, () => null);
  for (let n = 1; n <= length; n++) {
    const date = `${key}-${pad(n)}`;
    cells.push({ n, date, id: days[date] ?? '', today: date === today, ahead: date > today });
  }
  while (cells.length % 7) cells.push(null);
  const weeks = Array.from({ length: cells.length / 7 }, (_, i) => cells.slice(i * 7, i * 7 + 7));
  const all = Object.keys(days);
  const oldest = all.reduce((a, b) => (a < b ? a : b), today).slice(0, 7);
  const [before, after] = [step(-1), step(1)];
  return {
    key,
    weeks,
    count: all.filter((d) => d.startsWith(key)).length,
    before: before >= oldest ? before : '',
    after: after <= today.slice(0, 7) ? after : '',
  };
}
