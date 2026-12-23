/* The workout in progress. The server keeps it (so the website shows the same one); this
   phone keeps the ticks that haven't been sent yet and puts them on top (outbox.ts). */
import AsyncStorage from '@react-native-async-storage/async-storage';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import * as Haptics from 'expo-haptics';
import {
  createContext,
  ReactNode,
  use,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from 'react';
import { AppState, Platform } from 'react-native';

import { api, ApiError } from './api';
import { useAuth } from './auth';
import { applyPending, enqueue, SetOp, withRow } from './outbox';
import { usePrefs } from './prefs';
import type { FinishedWorkout, Numbers, Row, Workout, WorkoutItem } from './types';

const STORE = 'qiltsim.outbox';
const RETRY = 8000;

export type Rest = { endsAt: number; total: number };
type StartFrom = { p: string; level: string; env: string; add?: string[] };

type Value = {
  workout: Workout | null;
  loading: boolean;
  /** Sets that couldn't be sent and wait on this phone (0 while sending goes fine). */
  waiting: number;
  rest: Rest | null;
  setRest: (rest: Rest | null) => void;
  start: (from: StartFrom, replace?: boolean) => Promise<'started' | 'conflict'>;
  log: (item: WorkoutItem, row: number, values: Partial<Numbers>) => void;
  undo: (item: WorkoutItem, row: number) => void;
  changeRows: (item: WorkoutItem, action: 'add' | 'remove') => Promise<void>;
  finish: () => Promise<FinishedWorkout | null>;
  discard: () => Promise<void>;
};

const Context = createContext<Value | null>(null);

export const buzz = (kind: 'tick' | 'done') => {
  if (Platform.OS === 'web') return;
  const go =
    kind === 'tick'
      ? Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light)
      : Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success);
  go.catch(() => {});
};

/** The date where the phone is: a late-night workout belongs to that day. */
const today = () => {
  const d = new Date();
  const two = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())}`;
};

let count = 0;
const newId = () => `${Date.now()}-${++count}`;

export function WorkoutProvider({ children }: { children: ReactNode }) {
  const queries = useQueryClient();
  const { signedIn } = useAuth();
  const { units } = usePrefs();
  const [ops, setOps] = useState<SetOp[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [stopped, setStopped] = useState(false);
  const [rest, setRest] = useState<Rest | null>(null);
  const latest = useRef<SetOp[]>([]);
  const sending = useRef<Promise<void> | null>(null);

  const key = useMemo(() => ['workout', units], [units]);
  const query = useQuery({
    queryKey: key,
    enabled: signedIn && loaded,
    queryFn: async () =>
      (await api<{ workout: Workout | null }>('/workout', { query: { units } })).workout,
  });

  const keep = useCallback((next: SetOp[]) => {
    latest.current = next;
    setOps(next);
    AsyncStorage.setItem(STORE, JSON.stringify(next)).catch(() => {});
  }, []);

  useEffect(() => {
    AsyncStorage.getItem(STORE)
      .then((raw) => {
        const saved = raw ? (JSON.parse(raw) as SetOp[]) : [];
        latest.current = saved;
        setOps(saved);
      })
      .catch(() => {})
      .finally(() => setLoaded(true));
  }, []);

  /** Send what's waiting, oldest first, until it's empty or the connection gives out. */
  const flush = useCallback((): Promise<void> => {
    const run = async () => {
      while (latest.current.length) {
        const op = latest.current[0];
        try {
          const sent = await api<{ row: Row }>('/workout/sets', {
            body: { ...op.values, ...op, values: undefined, id: undefined },
          });
          queries.setQueryData<Workout | null>(['workout', op.units], (w) =>
            w && w.id === op.wid ? withRow(w, op.key, op.row, (r) => ({ ...r, ...sent.row })) : w,
          );
        } catch (e) {
          const error = e as ApiError;
          if (error.status === 401) return;
          if (error.offline || error.status >= 500 || error.status === 429) {
            setStopped(true);
            return;
          }
          // The server no longer has that workout or set: take its word for it.
          void queries.invalidateQueries({ queryKey: ['workout'] });
        }
        keep(latest.current.filter((o) => o.id !== op.id));
      }
      setStopped(false);
    };
    sending.current ??= run().finally(() => {
      sending.current = null;
    });
    return sending.current;
  }, [keep, queries]);

  // Signed out: the ticks belonged to that person.
  useEffect(() => {
    if (loaded && !signedIn && latest.current.length) keep([]);
  }, [loaded, signedIn, keep]);

  const stuck = signedIn && ops.length > 0;
  useEffect(() => {
    if (!stuck) return;
    void flush();
    const timer = setInterval(() => void flush(), RETRY);
    return () => clearInterval(timer);
  }, [stuck, flush]);

  useEffect(() => {
    const sub = AppState.addEventListener('change', (state) => {
      if (state !== 'active' || !signedIn) return;
      void flush();
      void queries.invalidateQueries({ queryKey: ['workout'] });
    });
    return () => sub.remove();
  }, [flush, queries, signedIn]);

  const workout = useMemo(() => applyPending(query.data ?? null, ops), [query.data, ops]);

  const add = useCallback(
    (item: WorkoutItem, row: number, action: SetOp['action'], values: Partial<Numbers>) => {
      if (!workout) return;
      const op: SetOp = {
        id: newId(),
        wid: workout.id,
        key: item.key,
        row,
        action,
        values,
        units,
        done_at: new Date().toISOString(),
      };
      keep(enqueue(latest.current, op));
      void flush();
    },
    [workout, units, keep, flush],
  );

  const allSent = useCallback(async () => {
    await flush();
    if (latest.current.length) {
      throw new ApiError(
        0,
        'offline',
        "No connection. Your sets are safe on this phone; try again when you're back online.",
      );
    }
  }, [flush]);

  const value = useMemo<Value>(
    () => ({
      workout,
      loading: query.isLoading || !loaded,
      waiting: stopped ? ops.length : 0,
      rest,
      setRest,
      start: async (from, replace) => {
        try {
          const made = await api<{ workout: Workout }>('/workout/start', {
            body: { from: 'session', ...from, replace, units, date: today() },
          });
          if (replace) keep([]);
          queries.setQueryData(key, made.workout);
          setRest(null);
          return 'started';
        } catch (e) {
          if ((e as ApiError).code !== 'workout_in_progress') throw e;
          queries.setQueryData(key, ((e as ApiError).body as { workout: Workout }).workout);
          return 'conflict';
        }
      },
      log: (item, row, values) => {
        add(item, row, 'log', values);
        buzz('tick');
        const left = workout ? workout.progress.total - workout.progress.done - 1 : 0;
        const wait = item.rest_seconds;
        setRest(wait && left > 0 ? { endsAt: Date.now() + wait * 1000, total: wait } : null);
      },
      undo: (item, row) => {
        add(item, row, 'undo', {});
        setRest(null);
      },
      changeRows: async (item, action) => {
        await allSent();
        const got = await api<{ workout: Workout }>('/workout/rows', {
          body: { wid: workout?.id, key: item.key, action, units },
        });
        queries.setQueryData(key, got.workout);
      },
      finish: async () => {
        await allSent();
        const got = await api<{ workout?: FinishedWorkout }>('/workout/finish', {
          body: { wid: workout?.id, units },
        });
        setRest(null);
        queries.setQueryData(key, null);
        void queries.invalidateQueries({ queryKey: ['history'] });
        void queries.invalidateQueries({ queryKey: ['exercise-history'] });
        if (!got.workout) return null;
        queries.setQueryData(['history', got.workout.id, units], got.workout);
        return got.workout;
      },
      discard: async () => {
        await api('/workout/discard', { body: { wid: workout?.id } });
        keep([]);
        setRest(null);
        queries.setQueryData(key, null);
      },
    }),
    [
      workout,
      query.isLoading,
      loaded,
      ops.length,
      stopped,
      rest,
      units,
      key,
      add,
      allSent,
      keep,
      queries,
    ],
  );
  return <Context value={value}>{children}</Context>;
}

export function useWorkout(): Value {
  const value = use(Context);
  if (!value) throw new Error('useWorkout needs WorkoutProvider');
  return value;
}
