/* Who's using the app: nobody yet, a guest, or a member. A guest's workouts and swaps move
   to the account when they sign in or join (the server does it: the guest's token goes
   along with the request). */
import { useQueryClient } from '@tanstack/react-query';
import { createContext, ReactNode, use, useCallback, useEffect, useMemo, useState } from 'react';

import { api, setToken, whenSignedOut } from './api';
import { Env, ENVS, Level, LEVELS, usePrefs } from './prefs';
import type { Name, Visit } from './signin';
import { loadToken, saveToken } from './storage';
import type { Me } from './types';

type Issued = { token: string | null; me: Me };

type Auth = {
  ready: boolean;
  signedIn: boolean;
  me: Me | null;
  guest: () => Promise<void>;
  /** `visit`: the Apple or Google account that waits for this password (lib/signin.ts). */
  login: (identity: string, password: string, visit?: Visit) => Promise<void>;
  /** Back from Apple or Google: signs in, makes the account, or connects the one signed in. */
  comeBack: (visit: Visit) => Promise<void>;
  disconnect: (name: Name) => Promise<void>;
  register: (username: string, email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  deleteAccount: (password: string) => Promise<void>;
};

const Context = createContext<Auth | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const queries = useQueryClient();
  const { set: setPrefs } = usePrefs();
  const [ready, setReady] = useState(false);
  const [token, keepToken] = useState<string | null>(null);
  const [me, setMe] = useState<Me | null>(null);

  const forget = useCallback(() => {
    setToken(null);
    keepToken(null);
    setMe(null);
    queries.clear();
    void saveToken(null);
  }, [queries]);

  const adopt = useCallback(
    async (issued: Issued) => {
      if (issued.token) {
        setToken(issued.token);
        await saveToken(issued.token);
        queries.clear(); // the last person's data isn't this one's
        keepToken(issued.token);
      }
      setMe(issued.me);
      const saved = issued.me.training_profile;
      const level = LEVELS.find(([k]) => k === saved?.level)?.[0] as Level | undefined;
      const env = ENVS.find(([k]) => k === saved?.env)?.[0] as Env | undefined;
      setPrefs({
        ...(level && { level, asked: true }),
        ...(env && { env }),
        ...(saved?.goal && { goal: saved.goal }),
      });
    },
    [queries, setPrefs],
  );

  useEffect(() => {
    whenSignedOut(forget);
    loadToken().then((saved) => {
      setToken(saved);
      keepToken(saved);
      setReady(true);
      if (saved) api<Me>('/me').then(setMe, () => {}); // offline: the token still stands
    });
  }, [forget]);

  const value = useMemo<Auth>(
    () => ({
      ready,
      signedIn: !!token,
      me,
      guest: async () => adopt(await api<Issued>('/auth/guest', { method: 'POST' })),
      login: async (identity, password, visit) =>
        adopt(
          await api<Issued>('/auth/login', {
            body: {
              identity,
              password,
              ...(visit && {
                [`${visit.with}_secret`]: visit.secret,
                [`${visit.with}_code`]: visit.code,
              }),
            },
          }),
        ),
      comeBack: async ({ with: name, secret, code }) =>
        adopt(await api<Issued>(`/auth/${name}/finish`, { body: { secret, code } })),
      disconnect: async (name) =>
        setMe(await api<Me>(`/me/${name}/disconnect`, { method: 'POST' })),
      register: async (username, email, password) =>
        adopt(await api<Issued>('/auth/register', { body: { username, email, password } })),
      logout: async () => {
        await api('/auth/logout', { method: 'POST' }).catch(() => {});
        forget();
      },
      deleteAccount: async (password) => {
        await api('/me/delete', { body: { password } });
        forget();
      },
    }),
    [ready, token, me, adopt, forget],
  );
  return <Context value={value}>{children}</Context>;
}

export function useAuth(): Auth {
  const value = use(Context);
  if (!value) throw new Error('useAuth needs AuthProvider');
  return value;
}
