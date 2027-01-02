/** The color of a workout's page: its day's ("Push", "Leg day"), else the muscle most of its
    exercises train, else none (gold). The website's rule: _day_color in backend/app.py and
    workout_color in training_routes.py. */
const DAYS: Record<string, string> = {
  push: '#D63A2F',
  pull: '#2F64A0',
  leg: '#2E8A5F',
  legs: '#2E8A5F',
  lower: '#2E8A5F',
  upper: '#6A44A8',
  core: '#C79A1E',
};

export function workoutColor(
  title: string,
  items: { group: { key: string | null; color?: string | null } | null }[],
): string | undefined {
  const word = /\b(push|pull|legs?|lower|upper|core)\b/i.exec(title)?.[1].toLowerCase();
  if (word && items.length > 1) return DAYS[word];
  const many = new Map<string, number>();
  let best = '';
  for (const { group } of items) {
    if (!group?.color) continue;
    many.set(group.color, (many.get(group.color) ?? 0) + 1);
  }
  for (const [color, n] of many) if (n > (many.get(best) ?? 0)) best = color;
  return best || undefined;
}
