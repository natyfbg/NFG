import { screenOf } from '@/lib/links';

/** A link that opened the app. It must never fail: then the app opens on Home. */
export function redirectSystemPath({ path }: { path: string; initial: boolean }) {
  try {
    return screenOf(path);
  } catch {
    return '/';
  }
}
