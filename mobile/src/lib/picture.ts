import type { Exercise } from './types';

/** Where someone doing an exercise is drawn. The server picks the set (backend/pictures.py):
    the sketches have their own colours, the flat figures from before follow the theme. */
export function pictureOf(x: Pick<Exercise, 'slug' | 'art'>, big?: string) {
  // An older server, or a list the phone saved from one, only had the flat ones.
  const path = big || x.art || `/static/img/body/m/${x.slug}.svg`;
  return { path, sketch: path.includes('/img/body/s/') };
}
