/* The numbers behind Chart.tsx: a scale with round steps, and which point a finger is on. */
export type Scale = { lo: number; hi: number; ticks: number[]; digits: number };

/** Steps of 1, 2, 2.5 or 5 (times ten) that cover the values in about three. */
export function scale(values: number[], fromZero = false): Scale {
  let lo = fromZero ? 0 : Math.min(...values);
  let hi = Math.max(...values, fromZero ? 1 : -Infinity);
  if (hi - lo < 1 && !fromZero) {
    // Hardly any change should look like it: room around the line, not a zoom into it.
    const room = Math.max(1, hi * 0.02);
    [lo, hi] = [lo - room, hi + room];
  }
  const raw = (hi - lo) / 3;
  const ten = 10 ** Math.floor(Math.log10(raw));
  const step = ten * ([1, 2, 2.5, 5].find((n) => n * ten >= raw) ?? 10);
  const digits = step % 1 ? ((step * 10) % 1 ? 2 : 1) : 0;
  const first = Math.floor(lo / step);
  const last = Math.ceil(hi / step);
  const ticks = Array.from({ length: last - first + 1 }, (_, i) =>
    Number(((first + i) * step).toFixed(2)),
  );
  return { lo: ticks[0], hi: ticks[ticks.length - 1], ticks, digits };
}

/** The point nearest to where the finger is; both from 0 to 1 across the chart. */
export function nearest(at: number[], x: number): number {
  let best = 0;
  at.forEach((p, i) => {
    if (Math.abs(p - x) < Math.abs(at[best] - x)) best = i;
  });
  return best;
}

/** The words under a chart: all of them, or every second, third... until none touch. The last
    one stays. `at` is where the middle of each goes. */
export function fitting<W extends { at: number; text: string }>(words: W[], wide: number): W[] {
  const half = (w: W) => w.text.length * 3.3 + 3;
  for (let step = 1; step < words.length; step++) {
    const some = words.filter((_, i) => (words.length - 1 - i) % step === 0);
    const room = some.every(
      (w, i) => !i || (w.at - some[i - 1].at) * wide >= half(w) + half(some[i - 1]),
    );
    if (room) return some;
  }
  return words.slice(-1);
}

/** Points that are evenly spaced. */
export const evenly = (n: number) =>
  Array.from({ length: n }, (_, i) => (n > 1 ? i / (n - 1) : 0.5));

const DAY = 24 * 3600 * 1000;
const time = (iso: string) => Date.parse(`${iso}T00:00:00Z`);

/** How far each day is along the last `days`, today being 1. */
export const along = (dates: string[], today: string, days: number) =>
  dates.map((d) => 1 - (time(today) - time(d)) / DAY / days);

/** The date some days before another. */
export const daysBefore = (iso: string, days: number) =>
  new Date(time(iso) - days * DAY).toISOString().slice(0, 10);
