/* The one place that talks to qiltsim.com (/api/v1). Knows the token, turns every failure
   into an ApiError with words a person can read, and tells the app when a sign-in ended. */

export const SITE = process.env.EXPO_PUBLIC_API_URL ?? 'https://qiltsim.com';
const BASE = `${SITE}/api/v1`;
const TIMEOUT = 15000;

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public body?: unknown,
  ) {
    super(message);
  }
  /** No answer at all: no signal, or the server can't be reached. */
  get offline() {
    return this.status === 0;
  }
}

let token: string | null = null;
let onSignedOut: () => void = () => {};

export const setToken = (value: string | null) => {
  token = value;
};
export const whenSignedOut = (fn: () => void) => {
  onSignedOut = fn;
};

type Options = {
  method?: 'GET' | 'POST' | 'DELETE';
  body?: object;
  query?: Query;
  /** Don't say who's asking, also when someone is signed in. */
  anonymous?: boolean;
};
type Query = Record<string, string | number | string[] | undefined | null>;

export function queryString(query: Query = {}): string {
  const parts: string[] = [];
  for (const [key, value] of Object.entries(query)) {
    for (const v of Array.isArray(value) ? value : [value]) {
      if (v !== undefined && v !== null && v !== '') {
        parts.push(`${encodeURIComponent(key)}=${encodeURIComponent(String(v))}`);
      }
    }
  }
  return parts.length ? `?${parts.join('&')}` : '';
}

export async function api<T>(
  path: string,
  { method, body, query, anonymous }: Options = {},
): Promise<T> {
  const used = anonymous ? null : token;
  const abort = new AbortController();
  const timer = setTimeout(() => abort.abort(), TIMEOUT);
  let res: Response;
  let data: unknown = null;
  try {
    res = await fetch(BASE + path + queryString(query), {
      method: method ?? (body ? 'POST' : 'GET'),
      headers: {
        Accept: 'application/json',
        ...(body ? { 'Content-Type': 'application/json' } : {}),
        ...(used ? { Authorization: `Bearer ${used}` } : {}),
        'X-Device': 'Qiltsim app',
      },
      body: body ? JSON.stringify(body) : undefined,
      signal: abort.signal,
    });
    data = await res.json().catch(() => null);
  } catch {
    throw new ApiError(0, 'offline', "Can't reach Qiltsim. Check your connection and try again.");
  } finally {
    clearTimeout(timer);
  }
  if (res.ok) return data as T;
  const error = (data as { error?: { code?: string; message?: string } } | null)?.error;
  if (res.status === 401 && used && used === token && error?.code === 'unauthorized') onSignedOut();
  throw new ApiError(
    res.status,
    error?.code ?? 'server',
    error?.message ?? 'Something went wrong on our side. Try again in a minute.',
    data,
  );
}
