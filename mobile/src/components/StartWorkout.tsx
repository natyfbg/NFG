import { useMutation, useQuery } from '@tanstack/react-query';
import { useRouter } from 'expo-router';
import { ReactNode, useState } from 'react';
import { View } from 'react-native';

import { api } from '@/lib/api';
import { exerciseWorkout, localDay } from '@/lib/outbox';
import { usePrefs } from '@/lib/prefs';
import { useCatalog } from '@/lib/saved';
import { useTheme } from '@/lib/theme';
import type { StartFrom, Workout } from '@/lib/types';
import { useWorkout } from '@/lib/workout';

import { SaveWorkout } from './SaveWorkout';
import { Button, Footer, Sheet, T } from './ui';

type Props = {
  from: StartFrom;
  /** The key a workout started from here has: the same one in progress means "Resume". */
  trainKey: string;
  /** The button's words, when it isn't a whole session. */
  title?: string;
  disabled?: boolean;
  /** What it would start, above the button: "6 exercises · 38 min". */
  note?: string;
  /** False while the choice is still changing: don't fetch the workout ahead yet. */
  ahead?: boolean;
  /** With Save beside it: a copy goes to My Workouts. */
  save?: boolean;
  /** What's beside it instead: the heart and Share. */
  beside?: ReactNode;
  children?: ReactNode;
};

/** What pressing Start does, for any button: go back to the workout if it's this one that's in
    progress, ask when it's another, else start. The workout is fetched ahead, so Start works in
    a gym basement: what has been on the screen with signal can start without. */
export function useStart(
  what: Pick<Props, 'from' | 'trainKey' | 'disabled' | 'ahead'> & {
    onError?: (error: Error) => void;
  },
) {
  const { from, trainKey, disabled, ahead = true } = what;
  const router = useRouter();
  const { units } = usePrefs();
  const { workout, start } = useWorkout();
  const [conflict, setConflict] = useState(false);
  const preview = useQuery({
    queryKey: ['preview', from, units],
    enabled: !disabled && ahead,
    staleTime: 5 * 60 * 1000,
    queryFn: async () =>
      (
        await api<{ workout: Workout }>('/workout/start', {
          body: { ...from, preview: true, units, date: localDay(new Date()) },
        })
      ).workout,
  });
  // A single exercise isn't fetched ahead: the list of exercises on the phone has all it takes.
  const known = useCatalog(false).data?.items;
  const kept = () => {
    const pick = from.from === 'exercise' && known?.find((x) => x.slug === from.slug);
    return pick ? exerciseWorkout(pick, units) : undefined;
  };
  const begin = useMutation({
    mutationFn: (replace: boolean) => start(from, preview.data ?? kept(), replace),
    onSuccess: (how) => {
      setConflict(how === 'conflict');
      if (how === 'started') router.push('/train');
    },
    onError: what.onError,
  });
  const here = !!workout && workout.source.key === trainKey;
  return {
    here,
    busy: begin.isPending,
    error: begin.error,
    press: () => (here ? router.push('/train') : begin.mutate(false)),
    /** The question when another workout is going; put it anywhere on the screen. */
    ask: (
      <Sheet open={conflict} onClose={() => setConflict(false)} title="You have a workout going">
        <T muted>
          {workout?.title}: {workout?.progress.done} of {workout?.progress.total} sets done.
          {workout?.progress.done
            ? ' Starting this one finishes it; what you logged is saved.'
            : ' Nothing is logged in it yet, so starting this one removes it.'}
        </T>
        <Button
          title="Go back to it"
          onPress={() => {
            setConflict(false);
            router.push('/train');
          }}
        />
        <Button
          title="Start this one instead"
          kind="line"
          busy={begin.isPending}
          onPress={() => begin.mutate(true)}
        />
      </Sheet>
    ),
  };
}

/** The bar with "Start workout" under a page. */
export function StartWorkout(props: Props) {
  const { from, title = 'Start workout', disabled, note, children } = props;
  const { c } = useTheme();
  const { here, busy, error, press, ask } = useStart(props);
  return (
    <>
      <Footer>
        {error ? (
          <T kind="small" color={c.danger}>
            {error.message}
          </T>
        ) : null}
        {note ? (
          <T kind="label" muted style={{ textAlign: 'center' }}>
            {note}
          </T>
        ) : null}
        <View style={{ flexDirection: 'row', gap: 8 }}>
          <Button
            title={here ? 'Resume workout' : title}
            icon="play-fill"
            busy={busy}
            disabled={disabled}
            onPress={press}
            style={{ flex: 1 }}
          />
          {props.beside}
          {props.save ? <SaveWorkout key={JSON.stringify(from)} from={from} /> : null}
        </View>
        {children}
      </Footer>
      {ask}
    </>
  );
}
