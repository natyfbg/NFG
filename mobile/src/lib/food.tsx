/* What was eaten and weighed, on this phone first: shown at once, sent in order, tried
   again when the signal is back (diary.ts). */
import AsyncStorage from '@react-native-async-storage/async-storage';
import { useQuery, useQueryClient } from '@tanstack/react-query';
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

import { api, ApiError } from './api';
import { useAuth } from './auth';
import {
  blankDay,
  dayNow,
  type DiaryOp,
  note,
  readDiary,
  request,
  told,
  withEntry,
  withoutEntry,
} from './diary';
import { localDay } from './outbox';
import { usePrefs } from './prefs';
import { useToday } from './today';
import type { FoodDay, FoodEntry } from './types';

const STORE = 'qiltsim.diary';
const RETRY = 8000;

type Value = {
  ops: DiaryOp[];
  /** The last try to send got no answer: what's waiting says so. */
  waiting: boolean;
  /** The last thing the server wouldn't take, in its words. */
  problem: string;
  add: (entry: FoodEntry) => void;
  take: (id: string) => void;
  weigh: (weight: string) => void;
  unweigh: (date: string) => void;
};

const Context = createContext<Value | null>(null);

export const newEntryId = () => `phone-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
const later = (e: unknown) =>
  e instanceof ApiError && (e.offline || e.status >= 500 || e.status === 429);

export function FoodProvider({ children }: { children: ReactNode }) {
  const queries = useQueryClient();
  const { ready, signedIn } = useAuth();
  const { units } = usePrefs();
  const [ops, setOps] = useState<DiaryOp[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [waiting, setWaiting] = useState(false);
  const [problem, setProblem] = useState('');
  const latest = useRef<DiaryOp[]>([]);
  const busy = useRef<string | undefined>(undefined);
  const sending = useRef<Promise<void> | null>(null);

  const keep = useCallback((next: DiaryOp[]) => {
    latest.current = next;
    setOps(next);
    AsyncStorage.setItem(STORE, JSON.stringify(next)).catch(() => {});
  }, []);

  useEffect(() => {
    AsyncStorage.getItem(STORE)
      .then((raw) => {
        // Something logged before this was read stays, after what was there.
        latest.current = [...readDiary(raw), ...latest.current];
        setOps(latest.current);
      })
      .catch(() => {})
      .finally(() => setLoaded(true));
  }, []);

  // Signed out: what's here belonged to that person.
  useEffect(() => {
    if (loaded && ready && !signedIn && latest.current.length) keep([]);
  }, [loaded, ready, signedIn, keep]);

  const flush = useCallback((): Promise<void> => {
    const run = async () => {
      let sent = false;
      let weighed = false;
      try {
        while (latest.current.length) {
          const op = latest.current[0];
          const [path, body] = request(op);
          const day = ['food', op.date];
          const patch = (change: (day: FoodDay) => FoodDay) =>
            queries.setQueryData<FoodDay>(day, (old) => old && change(old));
          busy.current = op.id;
          try {
            const got = await api<FoodEntry>(path, body ? { body } : { method: 'DELETE' });
            sent = true;
            weighed ||= op.action === 'weigh' || op.action === 'unweigh';
            if (op.action === 'add') patch((d) => withEntry(d, { ...got, client: op.id }));
            if (op.action === 'take') patch((d) => withoutEntry(d, op.entry));
            // The chart comes from the server: it has the new weight before ours goes.
            if (weighed) await queries.invalidateQueries({ queryKey: ['food', 'progress'] });
            keep(told(latest.current, op, got.id));
          } catch (e) {
            if (later(e) || (e as ApiError).status === 401) throw e;
            // Gone already, or refused for good: keeping it would block what's behind it.
            keep(told(latest.current, op));
            if (body) setProblem((e as Error).message);
          }
        }
        setWaiting(false);
      } catch (e) {
        if (later(e)) setWaiting(true);
      } finally {
        busy.current = undefined;
      }
      if (sent) void queries.invalidateQueries({ queryKey: ['food'] });
      if (weighed) void queries.invalidateQueries({ queryKey: ['targets'] }); // they follow it
    };
    sending.current ??= run().finally(() => {
      sending.current = null;
    });
    return sending.current;
  }, [keep, queries]);

  const pending = loaded && signedIn && ops.length > 0;
  useEffect(() => {
    if (!pending) return;
    void flush();
    const timer = setInterval(() => void flush(), RETRY);
    return () => clearInterval(timer);
  }, [pending, flush]);

  const value = useMemo<Value>(() => {
    const tell = (op: DiaryOp) => {
      setProblem('');
      keep(note(latest.current, op, busy.current));
      if (loaded) void flush();
    };
    const today = () => localDay(new Date());
    return {
      ops,
      waiting,
      problem,
      add: (entry) => tell({ id: entry.id, action: 'add', date: today(), entry }),
      take: (entry) => tell({ id: newEntryId(), action: 'take', date: today(), entry }),
      weigh: (weight) => tell({ id: newEntryId(), action: 'weigh', date: today(), weight, units }),
      unweigh: (date) => tell({ id: newEntryId(), action: 'unweigh', date }),
    };
  }, [ops, waiting, problem, units, loaded, keep, flush]);
  return <Context value={value}>{children}</Context>;
}

export function useDiary(): Value {
  const value = use(Context);
  if (!value) throw new Error('useDiary needs FoodProvider');
  return value;
}

/** Today's food and targets, as this phone knows them. */
export function useFoodDay() {
  const queries = useQueryClient();
  const { ops } = useDiary();
  const date = useToday();
  const query = useQuery({
    queryKey: ['food', date],
    queryFn: () => api<FoodDay>('/macros/today', { query: { date } }),
  });
  const { data, failureReason } = query;
  // The day this phone started without the server; it stays while asking again.
  const [alone, setAlone] = useState('');
  useEffect(() => {
    if (later(failureReason)) setAlone(date);
  }, [failureReason, date]);
  const day = useMemo(() => {
    if (data) return dayNow(data, ops);
    if (alone !== date) return undefined;
    // A new day and no signal: start it here, with the last targets this phone has seen.
    const known = queries
      .getQueriesData<FoodDay>({ queryKey: ['food'] })
      .map(([, d]) => d)
      .filter((d): d is FoodDay => !!d && 'entries' in d)
      .sort((a, b) => (a.date < b.date ? 1 : -1));
    return dayNow(blankDay(date, known[0]), ops);
  }, [data, alone, ops, queries, date]);
  return { day, error: query.error, refetch: query.refetch };
}
