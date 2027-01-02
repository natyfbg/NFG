/* My Workouts: what they built, and everything with a heart. */
import { useMutation } from '@tanstack/react-query';
import { useRouter } from 'expo-router';
import { useState } from 'react';
import { View } from 'react-native';

import { shortDate } from '@/lib/dates';
import { emptyWorkout, localDay } from '@/lib/outbox';
import { usePrefs } from '@/lib/prefs';
import { useRecipes, useSaved } from '@/lib/saved';
import { useTheme } from '@/lib/theme';
import { favorites, GROUPS, type Group, ownThings, type Thing } from '@/lib/things';
import type { HeartedWorkout } from '@/lib/types';
import { useWorkout } from '@/lib/workout';

import { BuildSheet } from './BuildSheet';
import { Rows } from './ExerciseRow';
import { Heart } from './Heart';
import { usePrograms } from './ProgramCard';
import { Row } from './Rail';
import { ThingRow } from './Thing';
import { Button, Chip, Empty, Page, T, Waiting } from './ui';

/** Everything with a heart, the newest first. Recipes are only fetched when one has one. */
export function useFavorites() {
  const { level, env } = usePrefs();
  const { data, error, refetch } = useSaved();
  const programs = usePrograms().data?.items ?? [];
  const recipes = useRecipes(!!data?.recipes?.length).data?.items ?? [];
  const things = data ? favorites(data, programs, recipes, { level, env }) : [];
  return { things, data, error, refetch };
}

/** How many at the top can be started without signal. */
const AHEAD = 6;

export function FavoritesTab() {
  const { things, data, error, refetch } = useFavorites();
  const router = useRouter();
  const [picked, setPicked] = useState<Group | ''>('');
  // A heart that's taken away here stays in its place, to tap again, until the page is left.
  const [seen, setSeen] = useState<Thing[]>([]);
  const [hearts, setHearts] = useState<HeartedWorkout[]>([]);
  const fresh = things.filter((t) => !seen.some((x) => x.key === t.key));
  if (fresh.length) {
    setSeen(seen.length ? [...fresh, ...seen] : things);
    setHearts([...(data?.hearts ?? []), ...hearts]);
  }
  if (!data) {
    return (
      <Page inside>
        <Waiting error={error} retry={refetch} />
      </Page>
    );
  }
  if (!seen.length) {
    return (
      <Page inside>
        <Empty
          title="Nothing here yet"
          text="Tap the heart on a workout, a program, an exercise or a recipe and it waits for you here."
        >
          <Button title="Find a workout" small onPress={() => router.dismissTo('/')} />
        </Empty>
      </Page>
    );
  }
  const shelves = GROUPS.map(([key, label]) => ({
    ...{ key, label },
    rows: seen.filter((t) => t.group === key),
  })).filter((s) => s.rows.length);
  const heart = (t: Thing) => {
    const [kind, slug] = [t.key.slice(0, t.key.indexOf(':')), t.key.slice(t.key.indexOf(':') + 1)];
    if (t.exercise) return <Heart exercise={t.exercise} />;
    if (kind === 'program') return <Heart program={slug} />;
    if (kind === 'recipe') return <Heart recipe={slug} />;
    const workout = hearts.find((w) => w.kind === kind && w.slug === slug);
    return workout ? <Heart workout={workout} /> : null;
  };
  return (
    <Page inside>
      {shelves.length > 1 ? (
        <Row>
          {[{ key: '' as const, label: 'All', rows: seen }, ...shelves].map((s) => (
            <Chip
              key={s.key}
              label={`${s.label}  ${s.rows.length}`}
              on={picked === s.key}
              onPress={() => setPicked(s.key)}
            />
          ))}
        </Row>
      ) : null}
      {shelves
        .filter((s) => !picked || s.key === picked)
        .map((s) => (
          <View key={s.key} style={{ gap: 10 }}>
            <T kind="heading" accessibilityRole="header">
              {s.label}
            </T>
            <Rows>
              {s.rows.map((t, i) => (
                <ThingRow key={t.key} of={t} first={!i} ahead={i < AHEAD}>
                  {heart(t)}
                </ThingRow>
              ))}
            </Rows>
          </View>
        ))}
    </Page>
  );
}

export function OwnTab() {
  const { c } = useTheme();
  const router = useRouter();
  const { units } = usePrefs();
  const { data, error, refetch } = useSaved();
  const own = ownThings(data, usePrograms().data?.items ?? []);
  const { workout, start } = useWorkout();
  const [building, setBuilding] = useState(false);
  const blank = useMutation({
    mutationFn: () => start({ from: 'empty' }, emptyWorkout(units)),
    onSuccess: () => router.push('/train'),
  });
  if (!data) {
    return (
      <Page inside>
        <Waiting error={error} retry={refetch} />
      </Page>
    );
  }
  const done = (t: Thing) => {
    const day = t.last && shortDate(localDay(new Date(t.last)));
    return day ? { ...t, text: `${t.text} · last done ${day.replace('Today', 'today')}` } : t;
  };
  return (
    <>
      <Page inside>
        {GROUPS.slice(0, 2).map(([key, label]) => {
          const rows = own.filter((t) => t.group === key);
          return rows.length ? (
            <View key={key} style={{ gap: 10 }}>
              <T kind="heading" accessibilityRole="header">
                {label}
              </T>
              <Rows>
                {rows.map((t, i) => (
                  <ThingRow key={t.key} of={done(t)} first={!i} ahead={i < AHEAD} />
                ))}
              </Rows>
            </View>
          ) : null;
        })}
        {own.length ? null : (
          <View style={{ gap: 4, paddingVertical: 8 }}>
            <T kind="heading">Made by you</T>
            <T muted>
              Workouts and programs you build live here, ready to start. Tap Build, or “Save a copy”
              under a workout you like.
            </T>
          </View>
        )}
        <View style={{ flexDirection: 'row', gap: 8 }}>
          <Button
            title="Build"
            icon="plus-lg"
            kind="line"
            style={{ flex: 1 }}
            onPress={() => setBuilding(true)}
          />
          {workout ? null : (
            <Button
              title="Empty workout"
              icon="play-fill"
              kind="line"
              style={{ flex: 1.3 }}
              busy={blank.isPending}
              onPress={() => blank.mutate()}
            />
          )}
        </View>
        {blank.error ? (
          <T kind="small" color={c.danger}>
            {blank.error.message}
          </T>
        ) : null}
      </Page>
      <BuildSheet open={building} onClose={() => setBuilding(false)} />
    </>
  );
}
