/* The numbers behind the moving figure (backend/formfigures.py: figure_data). */

/** A shape between two drawn poses: `parts` is its path without the numbers, `frames` the
    numbers at every pose, `at` where we are (2.5: halfway from the third to the fourth). */
export function pose(parts: string[], frames: number[][], at: number): string {
  'worklet';
  const from = Math.max(0, Math.min(frames.length - 2, Math.floor(at)));
  const k = Math.max(0, Math.min(1, at - from));
  let out = parts[0];
  for (let i = 0; i < frames[0].length; i++) {
    const a = frames[from][i];
    const v = a + (frames[from + 1][i] - a) * k;
    out += Math.round(v * 10) / 10 + parts[i + 1];
  }
  return out;
}
