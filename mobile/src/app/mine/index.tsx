import { useMutation } from '@tanstack/react-query';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { ReactNode, useState } from 'react';
import { Pressable, View, ViewStyle } from 'react-native';

import { Thumb } from '@/components/BodyFigure';
import { Icon } from '@/components/Icon';
import { usePrograms } from '@/components/ProgramCard';
import { isOlder, TrainedTab, useTrained } from '@/components/Trained';
import { Button, Page, Segmented, T, Title, Waiting } from '@/components/ui';
import { api } from '@/lib/api';
import { shortDate } from '@/lib/dates';
import { emptyWorkout, localDay } from '@/lib/outbox';
import { usePrefs } from '@/lib/prefs';
import { useSaved } from '@/lib/saved';
import { Colors, gutter, radius, useStyles, useTheme } from '@/lib/theme';
import type { SavedWorkout, Works } from '@/lib/types';
import { useWorkout } from '@/lib/workout';

type Tab = 'progress' | 'workouts' | 'saved';
const TABS: [Tab, string][] = [
  ['progress', 'Progress'],
  ['workouts', 'Workouts'],
  ['saved', 'Saved'],
];

/** My workouts, like on the website: how it's going, their own to start, and what has a
    heart. */
export default function Mine() {
  const { c } = useTheme();
  const { tab: asked } = useLocalSearchParams<{ tab?: Tab }>();
  const [picked, setTab] = useState(TABS.find(([key]) => key === asked)?.[0]);
  const { data, error, isFetching } = useTrained();
  const { unsent } = useWorkout();
  // Nothing finished yet: it opens on what they can start. Settled once, so the page doesn't
  // change under a finger when newer numbers come in.
  if (!picked && (data?.total || (!isFetching && (data || isOlder(error))))) {
    setTab(data?.total || unsent.length ? 'progress' : 'workouts');
  }
  const tab = picked ?? 'progress';
  return (
    <View style={{ flex: 1, backgroundColor: c.bg }}>
      <View style={{ paddingHorizontal: gutter, paddingTop: 14, gap: 12 }}>
        <Title>My workouts</Title>
        <Segmented label="My workouts" options={TABS} value={tab} onChange={setTab} />
      </View>
      {tab === 'progress' ? <TrainedTab /> : null}
      {tab === 'workouts' ? <Workouts /> : null}
      {tab === 'saved' ? <Hearts /> : null}
    </View>
  );
}

/** What a workout trains, for its drawing. */
const worksOf = (w: SavedWorkout): Works => {
  const all = (role: keyof Works) => [...new Set(w.items.flatMap((i) => i.works[role]))];
  return { primary: all('primary'), secondary: all('secondary') };
};

function Workouts() {
  const { c } = useTheme();
  const router = useRouter();
  const { units } = usePrefs();
  const { data, error, refetch } = useSaved();
  const { workout, start } = useWorkout();
  const blank = useMutation({
    mutationFn: () => start({ from: 'empty' }, emptyWorkout(units)),
    onSuccess: () => router.push('/train'),
  });
  if (!data) {
    return (
      <Page>
        <Waiting error={error} retry={refetch} />
      </Page>
    );
  }
  return (
    <Page>
      {data.workouts.length ? (
        <View style={{ gap: 8 }}>
          {data.workouts.map((w) => (
            <Row
              key={w.id}
              title={w.title}
              text={[
                `${w.items.length} ${w.items.length === 1 ? 'exercise' : 'exercises'}`,
                w.minutes ? `${w.minutes} min` : '',
                w.last_done ? `done ${shortDate(localDay(new Date(w.last_done)))}` : '',
              ]}
              picture={
                <Thumb works={worksOf(w)} color={w.items[0]?.group?.color ?? c.muted} size={52} />
              }
              onPress={() => router.push({ pathname: '/mine/[id]', params: { id: w.id } })}
            />
          ))}
        </View>
      ) : (
        <View style={{ gap: 4, paddingVertical: 8 }}>
          <T kind="heading">Workouts you make your own</T>
          <T muted>
            Tap Save on a session, a program day or the Muscle Mixer, or build one from scratch. It
            waits here, ready to start.
          </T>
        </View>
      )}
      <View style={{ gap: 8 }}>
        <Button
          title="New workout"
          icon="plus-lg"
          kind="line"
          onPress={() => router.push({ pathname: '/mine/[id]', params: { id: 'new' } })}
        />
        {workout ? null : (
          <Button
            title="Start an empty workout"
            icon="play-fill"
            kind="line"
            busy={blank.isPending}
            onPress={() => blank.mutate()}
          />
        )}
        {blank.error ? (
          <T kind="small" color={c.danger}>
            {blank.error.message}
          </T>
        ) : null}
      </View>
    </Page>
  );
}

function Hearts() {
  const { c } = useTheme();
  const router = useRouter();
  const { data, error, refetch } = useSaved();
  const all = usePrograms().data?.items;
  if (!data) {
    return (
      <Page>
        <Waiting error={error} retry={refetch} />
      </Page>
    );
  }
  const programs = data.programs.flatMap((slug) => all?.find((p) => p.slug === slug) ?? []);
  return (
    <Page>
      {data.programs.length + data.exercises.length ? null : (
        <View style={{ gap: 4, paddingVertical: 8 }}>
          <T kind="heading">Nothing saved yet</T>
          <T muted>Tap the heart on an exercise or a program and it shows up here.</T>
        </View>
      )}
      {programs.length ? (
        <View style={{ gap: 8 }}>
          <T kind="heading">Programs</T>
          {programs.map((p) => (
            <Row
              key={p.slug}
              title={p.title}
              text={[p.goal, p.weeks ? `${p.weeks} weeks` : '']}
              onPress={() => router.push({ pathname: '/program/[slug]', params: { slug: p.slug } })}
            />
          ))}
        </View>
      ) : null}
      {data.exercises.length ? (
        <View style={{ gap: 8 }}>
          <T kind="heading">Exercises</T>
          {data.exercises.map((x) => (
            <Row
              key={x.slug}
              title={x.name}
              text={[x.group?.label ?? '', x.equipment]}
              picture={<Thumb works={x.works} color={x.group?.color ?? c.muted} size={52} />}
              onPress={() =>
                router.push({ pathname: '/exercise/[slug]', params: { slug: x.slug } })
              }
            />
          ))}
        </View>
      ) : null}
    </Page>
  );
}

function Row(props: { title: string; text: string[]; picture?: ReactNode; onPress: () => void }) {
  const s = useStyles(make);
  const { c } = useTheme();
  return (
    <Pressable
      accessibilityRole="button"
      onPress={props.onPress}
      style={({ pressed }) => [s.row, pressed && { opacity: 0.7 }]}
    >
      {props.picture}
      <View style={{ flex: 1, gap: 2 }}>
        <T kind="strong" numberOfLines={2}>
          {props.title}
        </T>
        <T kind="small" muted>
          {props.text.filter(Boolean).join(' · ')}
        </T>
      </View>
      <Icon name="chevron-right" size={14} color={c.muted} />
    </Pressable>
  );
}

const make = (c: Colors) => ({
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    minHeight: 72,
    padding: 10,
    paddingRight: 14,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: c.border,
    backgroundColor: c.surface,
  } as ViewStyle,
});
