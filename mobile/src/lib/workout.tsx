/* The workout in progress. The server keeps it when it can (so the website shows the same
   one); this phone keeps what hasn't been sent yet, and whole workouts done with no signal
   (outbox.ts). Nothing a person logs waits for the network. */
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

import { planRestAlert } from './alerts';
import { api, ApiError } from './api';
import { useAuth } from './auth';
import {
  Box,
  current,
  EMPTY,
  endOp,
  enqueue,
  heard,
  importBody,
  isEnd,
  isSet,
  itemRequest,
  lastSet,
  localDay,
  NewExercise,
  Op,
  over,
  patchRow,
  readBox,
  rescue,
  SetOp,
  summary,
  Upload,
  withAdded,
  withoutItem,
  withRow,
  withRows,
  withSwap,
} from './outbox';
import { usePrefs } from './prefs';
import type {
  FinishedWorkout,
  Numbers,
  Row,
  StartFrom,
  SwapChoice,
  Workout,
  WorkoutItem,
} from './types';

const STORE = 'qiltsim.outbox';
const RETRY = 8000;

export type Rest = { endsAt: number; total: number };

type Value = {
  workout: Workout | null;
  loading: boolean;
  /** Sets kept on this phone because they couldn't be sent (0 while sending goes fine). */
  waiting: number;
  /** Finished workouts the server doesn't have yet. */
  unsent: Upload[];
  rest: Rest | null;
  setRest: (rest: Rest | null) => void;
  /** `preview` is the workout as it would start: with it, no signal is needed. */
  start: (
    from: StartFrom,
    preview: Workout | undefined,
    replace?: boolean,
  ) => Promise<'started' | 'conflict'>;
  log: (item: WorkoutItem, row: number, values: Partial<Numbers>) => void;
  undo: (item: WorkoutItem, row: number) => void;
  changeRows: (item: WorkoutItem, action: 'add' | 'remove') => Promise<void>;
  /** Another exercise in its place, now and with no signal needed. */
  swap: (item: WorkoutItem, pick: SwapChoice, level?: string) => void;
  /** More exercises at the end, and one taken out (not one with a set done). */
  add: (picks: NewExercise[], level: string) => void;
  remove: (item: WorkoutItem) => void;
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

/** This phone's name for an exercise that joins the workout. */
const newKey = () => `p${Date.now().toString(36)}${Math.random().toString(36).slice(2, 8)}`;
const newId = () => `phone-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
const isoNow = () => new Date().toISOString();
/** Try again later: no signal, or the server is having a moment. */
const later = (e: unknown) =>
  e instanceof ApiError && (e.offline || e.status >= 500 || e.status === 429);

export function WorkoutProvider({ children }: { children: ReactNode }) {
  const queries = useQueryClient();
  const { ready, signedIn } = useAuth();
  const { units, restAlerts } = usePrefs();
  const [box, setBox] = useState<Box>(EMPTY);
  const [loaded, setLoaded] = useState(false);
  const [stopped, setStopped] = useState(false);
  const [rest, setRestState] = useState<Rest | null>(null);
  const latest = useRef<Box>(EMPTY);
  const sending = useRef<Promise<void> | null>(null);
  /** What the server answered for a workout that was sent whole. */
  const answers = useRef(new Map<string, FinishedWorkout>());

  const setRest = useCallback(
    (next: Rest | null) => {
      setRestState(next);
      void planRestAlert(restAlerts && next ? next.endsAt : null);
    },
    [restAlerts],
  );

  const keep = useCallback((change: (box: Box) => Box) => {
    const next = change(latest.current);
    latest.current = next;
    setBox(next);
    AsyncStorage.setItem(STORE, JSON.stringify(next)).catch(() => {});
  }, []);

  useEffect(() => {
    AsyncStorage.getItem(STORE)
      .then((raw) => {
        latest.current = readBox(raw);
        setBox(latest.current);
      })
      .catch(() => {})
      .finally(() => setLoaded(true));
  }, []);

  const historyChanged = useCallback(() => {
    void queries.invalidateQueries({ queryKey: ['history'] });
    void queries.invalidateQueries({ queryKey: ['sessions'] }); // Home: what's next
    void queries.invalidateQueries({ queryKey: ['exercise-history'] });
    void queries.invalidateQueries({ queryKey: ['preview'] }); // last time's numbers
    void queries.invalidateQueries({ queryKey: ['programs'] });
    void queries.invalidateQueries({ queryKey: ['program'] });
    void queries.invalidateQueries({ queryKey: ['saved'] }); // last done, logged recently
  }, [queries]);

  /** Send what's waiting, oldest first, until it's empty or the connection gives out. */
  const flush = useCallback((): Promise<void> => {
    const sendOps = async () => {
      while (latest.current.ops.length) {
        const op = latest.current.ops[0];
        const drop = (b: Box) => ({ ...b, ops: b.ops.filter((o) => o.id !== op.id) });
        try {
          if (isEnd(op)) {
            const got = await api<{ workout?: FinishedWorkout }>(`/workout/${op.action}`, {
              body: { wid: op.wid, finished_at: op.at, units },
            });
            if (got.workout) answers.current.set(op.wid, got.workout);
            keep((b) => over(drop(b), op.wid));
            historyChanged();
            continue;
          }
          if (!isSet(op)) {
            const [path, body] = itemRequest(op, units);
            const got = await api<{ workout: Workout }>(path, { body });
            keep((b) => heard(drop(b), got.workout, localDay(new Date())));
            continue;
          }
          const sent = await api<{ row: Row }>('/workout/sets', {
            body: { ...op.values, ...op, values: undefined, id: undefined },
          });
          const { base } = latest.current;
          if (base?.workout.id !== op.wid) keep(drop);
          else {
            const workout = withRow(base.workout, op.key, op.row, (r) => ({
              ...r,
              ...sent.row,
              suggested: r.suggested,
            }));
            keep((b) => ({ ...drop(b), base: { ...base, workout } }));
          }
        } catch (e) {
          if (later(e) || (e as ApiError).status === 401) throw e;
          if ((e as ApiError).code === 'workout_ended') {
            // The server closed it hours ago: what's on the phone goes as a whole.
            keep((b) => over(rescue(b, op.wid, isoNow()), op.wid));
          } else keep(drop); // that set or exercise is gone: take the server's word for it
          void queries.invalidateQueries({ queryKey: ['workout'] });
        }
      }
    };
    const sendUploads = async () => {
      while (latest.current.uploads.length) {
        const up = latest.current.uploads[0];
        const drop = (b: Box) => ({
          ...b,
          uploads: b.uploads.filter((u) => u.client_id !== up.client_id),
        });
        try {
          const got = await api<{ workout?: FinishedWorkout }>('/workouts/import', {
            body: importBody(up),
          });
          if (got.workout) answers.current.set(up.client_id, got.workout);
          keep(drop);
          historyChanged();
        } catch (e) {
          if (later(e) || (e as ApiError).status === 401) throw e;
          keep(drop); // refused for good: keeping it would block everything behind it
        }
      }
    };
    const run = async () => {
      try {
        while (latest.current.ops.length + latest.current.uploads.length) {
          await sendOps();
          await sendUploads();
        }
        setStopped(false);
      } catch (e) {
        if (later(e)) setStopped(true);
      }
    };
    sending.current ??= run().finally(() => {
      sending.current = null;
    });
    return sending.current;
  }, [keep, queries, units, historyChanged]);

  const query = useQuery({
    queryKey: ['workout', units],
    enabled: signedIn && loaded,
    staleTime: 0,
    queryFn: async () => {
      // Our news first: asking makes the server close a workout left alone for hours.
      if (latest.current.ops.length) await flush();
      const got = await api<{ workout: Workout | null }>('/workout', { query: { units } });
      keep((b) => heard(b, got.workout, localDay(new Date())));
      return true;
    },
  });

  // Signed out: what's here belonged to that person.
  useEffect(() => {
    // (`ready`: at start-up nobody is signed in until the token has been read.)
    if (loaded && ready && !signedIn && latest.current !== EMPTY) {
      keep(() => EMPTY);
      setRest(null);
    }
  }, [loaded, ready, signedIn, keep, setRest]);

  const pending = signedIn && box.ops.length + box.uploads.length > 0;
  useEffect(() => {
    if (!pending) return;
    void flush();
    const timer = setInterval(() => void flush(), RETRY);
    return () => clearInterval(timer);
  }, [pending, flush]);

  useEffect(() => {
    const sub = AppState.addEventListener('change', (state) => {
      if (state !== 'active' || !signedIn) return;
      void queries.invalidateQueries({ queryKey: ['workout'] });
    });
    return () => sub.remove();
  }, [queries, signedIn]);

  const workout = useMemo(() => current(box), [box]);

  const change = useCallback(
    (item: WorkoutItem, row: number, action: SetOp['action'], values: Partial<Numbers>) => {
      if (!workout) return;
      const op = { action, values, done_at: isoNow() };
      if (latest.current.local) {
        keep((b) => ({
          ...b,
          local: b.local && {
            ...b.local,
            workout: withRow(b.local.workout, item.key, row, (r) => patchRow(r, op)),
          },
        }));
        return;
      }
      keep((b) => ({
        ...b,
        ops: enqueue(b.ops, { ...op, id: newId(), wid: workout.id, key: item.key, row, units }),
      }));
      void flush();
    },
    [workout, units, keep, flush],
  );

  const close = useCallback(
    (how: 'finish' | 'discard', at: string): Upload | null => {
      const mine = latest.current.local;
      if (mine) {
        const up: Upload = {
          client_id: mine.workout.id,
          start: mine.start,
          workout: mine.workout,
          finished_at: at,
          date: mine.date,
        };
        const send = how === 'finish' && mine.workout.progress.done > 0;
        keep((b) => ({ ...b, local: null, uploads: send ? [...b.uploads, up] : b.uploads }));
        return send ? up : null;
      }
      if (workout) {
        keep((b) => ({
          ...b,
          ops: endOp(b.ops, { id: newId(), wid: workout.id, action: how, at }),
        }));
      }
      return null;
    },
    [workout, keep],
  );

  /** A change to which exercises there are: shown now, sent when it can be. */
  const alter = useCallback(
    (now: (w: Workout) => Workout, ops: (wid: string) => Op[]) => {
      if (!workout) return;
      keep((b) =>
        b.local
          ? { ...b, local: { ...b.local, workout: now(b.local.workout) } }
          : { ...b, ops: [...b.ops, ...ops(workout.id)] },
      );
      buzz('tick');
      void flush();
    },
    [workout, keep, flush],
  );

  const value = useMemo<Value>(
    () => ({
      workout,
      loading: (query.isLoading && !workout) || !loaded,
      waiting: stopped ? box.ops.filter(isSet).length : 0,
      unsent: box.uploads,
      rest,
      setRest,
      start: async (from, preview, replace) => {
        if (workout) {
          if (preview && workout.source.key === preview.source.key) return 'started';
          if (!replace) return 'conflict';
          // The one left behind is kept if a set was logged.
          close(workout.progress.done ? 'finish' : 'discard', lastSet(workout) ?? isoNow());
        }
        await flush();
        try {
          if (latest.current.ops.length) throw new ApiError(0, 'offline', '');
          const made = await api<{ workout: Workout }>('/workout/start', {
            body: { ...from, replace, units, date: localDay(new Date()) },
          });
          keep((b) => ({
            ...b,
            base: { workout: made.workout, start: from, date: localDay(new Date()) },
          }));
        } catch (e) {
          if ((e as ApiError).code === 'workout_in_progress') {
            const other = ((e as ApiError).body as { workout: Workout }).workout;
            keep((b) => heard(b, other, localDay(new Date())));
            return 'conflict';
          }
          if (!later(e)) throw e;
          if (!preview) {
            throw new ApiError(
              0,
              'offline',
              'No connection, and this one hasn’t been opened on this phone yet. Open it once with signal and it starts without it from then on.',
            );
          }
          keep((b) => ({
            ...b,
            local: {
              workout: { ...preview, id: newId(), started_at: isoNow() },
              start: from,
              date: localDay(new Date()),
            },
          }));
        }
        setRest(null);
        return 'started';
      },
      log: (item, row, values) => {
        change(item, row, 'log', values);
        buzz('tick');
        const left = workout ? workout.progress.total - workout.progress.done - 1 : 0;
        const wait = item.rest_seconds;
        setRest(wait && left > 0 ? { endsAt: Date.now() + wait * 1000, total: wait } : null);
      },
      undo: (item, row) => {
        change(item, row, 'undo', {});
        setRest(null);
      },
      changeRows: async (item, action) => {
        if (latest.current.local) {
          keep((b) => ({
            ...b,
            local: b.local && { ...b.local, workout: withRows(b.local.workout, item.key, action) },
          }));
          return;
        }
        await flush();
        const got = await api<{ workout: Workout }>('/workout/rows', {
          body: { wid: workout?.id, key: item.key, action, units },
        });
        keep((b) => heard(b, got.workout, localDay(new Date())));
      },
      swap: ({ key }, pick, level) => {
        const new_key = newKey();
        alter(
          (w) => withSwap(w, key, pick, new_key),
          (wid) => [{ id: newId(), wid, key, action: 'swap', pick, new_key, level }],
        );
      },
      add: (picks, level) => {
        const all = picks.map((pick) => ({ pick, key: newKey() }));
        alter(
          (w) => all.reduce((out, { pick, key }) => withAdded(out, pick, key), w),
          (wid) =>
            all.map(({ pick, key }) => ({ id: newId(), wid, key, action: 'add', pick, level })),
        );
      },
      remove: ({ key }) =>
        alter(
          (w) => withoutItem(w, key),
          (wid) => [{ id: newId(), wid, key, action: 'remove' }],
        ),
      finish: async () => {
        setRest(null);
        if (!workout) return null;
        const at = isoNow();
        close('finish', at);
        if (!workout.progress.done) {
          void flush();
          return null;
        }
        await flush();
        // With signal, the server's own summary (personal bests); without, ours for now.
        const done = answers.current.get(workout.id) ?? summary(workout, workout.id, at);
        queries.setQueryData(['history', done.id, units], done);
        return done;
      },
      discard: async () => {
        setRest(null);
        close('discard', isoNow());
        void flush();
      },
    }),
    [
      workout,
      query.isLoading,
      loaded,
      box,
      stopped,
      rest,
      units,
      change,
      alter,
      close,
      flush,
      keep,
      queries,
      setRest,
    ],
  );
  return <Context value={value}>{children}</Context>;
}

export function useWorkout(): Value {
  const value = use(Context);
  if (!value) throw new Error('useWorkout needs WorkoutProvider');
  return value;
}
