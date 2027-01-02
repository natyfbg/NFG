/* A link to the website that was opened in the app: which screen it is (backend/app_links.py says
   which links come here). Anything else is left as it came: the app's own addresses, and the
   ones Google and Apple send people back to. */
const q = (params: Record<string, string | null | undefined>) =>
  Object.entries(params)
    .filter(([, v]) => v)
    .map(([k, v]) => `${k}=${encodeURIComponent(v!)}`)
    .join('&');

export function screenOf(link: string): string {
  const found = /^(?:https?:\/\/(?:www\.)?qiltsim\.com)?(\/[^?#]*)(?:\?([^#]*))?/i.exec(link);
  if (!found) return link;
  const [kind, slug, ...rest] = found[1].split('/').filter(Boolean);
  const given = new Map(
    (found[2] ?? '').split('&').map((pair): [string, string] => {
      const [k, v = ''] = pair.split('=');
      return [k, decodeURIComponent(v.replace(/\+/g, ' '))];
    }),
  );
  if (!slug) return link;
  if (kind === 'session') {
    const [level, env] = rest;
    return level && env ? `/session/${slug}?${q({ level, env })}` : link;
  }
  if (kind === 'workouts') return `/exercise/${slug}`;
  if (kind === 'recipes') return `/recipe/${slug}`;
  if (kind === 'programs') {
    const ask = (week: string, day?: string, level?: string, env?: string) =>
      `/program/${slug}/day?${q({ week, day, level, env })}`;
    if (rest[0] === 'week' && given.get('day'))
      return ask(rest[1], given.get('day'), given.get('level'), given.get('env'));
    // Without a week: the one that's theirs now.
    return rest.length === 3 ? ask('0', rest[2], rest[0], rest[1]) : `/program/${slug}`;
  }
  return link;
}
