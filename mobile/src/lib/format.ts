/** 2400 -> "2,400" */
export const thousands = (n: number) => String(Math.round(n)).replace(/\B(?=(\d{3})+$)/g, ',');

/** What they burn, and what the weekly check changed about it. */
export function maintenance({ tdee, adjusted }: { tdee: number; adjusted?: number }) {
  const off = adjusted
    ? `, ${Math.abs(adjusted)} ${adjusted > 0 ? 'more' : 'less'} than the formula says, going by your weight`
    : '';
  return `Maintenance is about ${thousands(tdee)} kcal a day${off}.`;
}

/** 90 -> "90 s", 120 -> "2 min", 150 -> "2½ min" */
/** "90s", the way some plans were typed, reads "90 s" everywhere. */
export const spaced = (rest: string) => rest.replace(/(\d)s\b/g, '$1 s');

export const restText = (seconds: number) => {
  if (seconds < 120 || seconds % 30) return `${seconds} s`;
  return `${Math.floor(seconds / 60)}${seconds % 60 ? '½' : ''} min`;
};
