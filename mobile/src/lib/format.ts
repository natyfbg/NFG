/** 2400 -> "2,400" */
export const thousands = (n: number) => String(Math.round(n)).replace(/\B(?=(\d{3})+$)/g, ',');

/** 90 -> "90 s", 120 -> "2 min", 150 -> "2½ min" */
export const restText = (seconds: number) => {
  if (seconds < 120 || seconds % 30) return `${seconds} s`;
  return `${Math.floor(seconds / 60)}${seconds % 60 ? '½' : ''} min`;
};
