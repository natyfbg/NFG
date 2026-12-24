/* Plays the exercises' moving pictures (tools/figures/move.py makes them). The website does
   the same in static/js/moving.js: change both. */
import type { Moving } from './types';

/** Seconds still at either end. */
const REST = 0.22;
/** Paint of a layer that only clears: the background, a little wider than its shapes. */
export const CLEAR = -1;

/** A moving picture made ready: every moment's points in one list, and what to draw. */
export type Film = {
  round: boolean;
  seconds: number;
  /** Where to stand still, 0 to 1. */
  still: number;
  /** All points at every moment. */
  frames: number[][];
  /** Where each shape's points start in them; one more for the end. */
  starts: number[];
  /** Paths to draw, the farthest first: a paint, and at every moment the shapes in it. */
  layers: { paint: number; shapes: number[][] }[];
};

/** How much of four moments in a row makes a spot between the middle two. */
export type Mix = { of: number[]; w: number[]; near: number };

export function develop(moving: Moving): Film {
  const count = moving.order.length;
  const starts = [0];
  for (const [first] of moving.points) starts.push(starts[starts.length - 1] + first.length);
  const frames = [moving.points.flatMap(([first]) => first)];
  for (let k = 1; k < count; k++) {
    const steps = moving.points.flatMap((p) => p[k] || p[0].map(() => 0));
    frames.push(frames[k - 1].map((v, i) => v + steps[i]));
  }
  return {
    round: moving.round,
    seconds: moving.seconds,
    still: moving.still / Math.max(1, count - 1),
    frames,
    starts,
    layers: stack(moving),
  };
}

type Step = { paint: number; shapes: number[] };

/** One moment's shapes, neighbours in the same paint together. */
function steps(moving: Moving, order: number[]): Step[] {
  const out: Step[] = [];
  const add = (paint: number, shape: number) => {
    const last = out[out.length - 1];
    if (last?.paint === paint) last.shapes.push(shape);
    else out.push({ paint, shapes: [shape] });
  };
  for (const n of order) {
    const shape = n < 0 ? -1 - n : n;
    const paint = moving.paint[shape];
    if (n < 0 || paint >= moving.body) add(CLEAR, shape); // equipment stands clear
    if (n >= 0) add(paint, shape);
  }
  return out;
}

/** The same paths for every moment, though the order may change on the way: what a moment
    doesn't have stays empty then. */
function stack(moving: Moving): Film['layers'] {
  const layers: Film['layers'] = [];
  let order: number[] = [];
  moving.order.forEach((o, k) => {
    order = o || order;
    const now = steps(moving, order);
    // The longest run of paints both have in common, from the end back.
    const same = Array.from({ length: layers.length + 1 }, () => Array(now.length + 1).fill(0));
    for (let a = layers.length - 1; a >= 0; a--) {
      for (let b = now.length - 1; b >= 0; b--) {
        same[a][b] =
          layers[a].paint === now[b].paint
            ? same[a + 1][b + 1] + 1
            : Math.max(same[a + 1][b], same[a][b + 1]);
      }
    }
    let [a, b] = [0, 0];
    const out: Film['layers'] = [];
    while (a < layers.length || b < now.length) {
      const [layer, step] = [layers[a], now[b]];
      if (layer && step && layer.paint === step.paint) {
        out.push({ ...layer, shapes: [...layer.shapes, step.shapes] });
        a++;
        b++;
      } else if (layer && (!step || same[a + 1][b] >= same[a][b + 1])) {
        out.push({ ...layer, shapes: [...layer.shapes, []] });
        a++;
      } else {
        out.push({ paint: step.paint, shapes: [...Array(k).fill([]), step.shapes] });
        b++;
      }
    }
    layers.splice(0, layers.length, ...out);
  });
  return layers;
}

/** How far along it is after `t` seconds: 0 at the first moment, 1 at the last. */
export function progress(round: boolean, seconds: number, t: number): number {
  'worklet';
  if (round) return (t / seconds) % 1;
  const way = seconds + REST;
  const at = t % (2 * way);
  const k = (1 - Math.cos(Math.PI * Math.min(1, (at % way) / seconds))) / 2;
  return at < way ? k : 1 - k;
}

export function mix(round: boolean, count: number, along: number): Mix {
  'worklet';
  const last = round ? count : count - 1;
  const x = along * last;
  const i = Math.min(Math.floor(x), last - 1);
  const u = x - i;
  const [u2, u3] = [u * u, u * u * u];
  const w = [
    (2 * u2 - u - u3) / 2,
    (3 * u3 - 5 * u2 + 2) / 2,
    (4 * u2 + u - 3 * u3) / 2,
    (u3 - u2) / 2,
  ];
  let of = [i - 1, i, i + 1, i + 2];
  if (round) {
    of = of.map((k) => (k + count) % count);
  } else {
    if (of[0] < 0) {
      of[0] = 0;
      w[1] += 2 * w[0];
      w[2] -= w[0];
      w[0] = 0;
    }
    if (of[3] > last) {
      of[3] = last;
      w[2] += 2 * w[3];
      w[1] -= w[3];
      w[3] = 0;
    }
  }
  return { of, w, near: Math.round(x) % count };
}

/** One layer's path at a spot of the movement. */
export function outline(frames: number[][], starts: number[], shapes: number[], m: Mix): string {
  'worklet';
  const [a, b, c, d] = m.of.map((k) => frames[k]);
  const [wa, wb, wc, wd] = m.w;
  const at = (i: number) => a[i] * wa + b[i] * wb + c[i] * wc + d[i] * wd;
  const half = (v: number) => Math.round(v * 2) / 2;
  let out = '';
  for (const shape of shapes) {
    const [from, to] = [starts[shape], starts[shape + 1]];
    if (to - from === 3) {
      const r = half(at(from + 2));
      out += `M${half(at(from) - r)} ${half(at(from + 1))}a${r} ${r} 0 1 0 ${2 * r} 0a${r} ${r} 0 1 0 ${-2 * r} 0z`;
      continue;
    }
    let [x, y] = [at(from), at(from + 1)];
    out += `M${half((at(to - 2) + x) / 2)} ${half((at(to - 1) + y) / 2)}`;
    for (let i = from; i < to; i += 2) {
      const next = i + 2 < to ? i + 2 : from;
      const [nx, ny] = [at(next), at(next + 1)];
      out += `Q${half(x)} ${half(y)} ${half((x + nx) / 2)} ${half((y + ny) / 2)}`;
      x = nx;
      y = ny;
    }
    out += 'z';
  }
  return out || 'M0 0';
}
