import { useLocalSearchParams, usePreventRemove, useRouter } from 'expo-router';
import { useState } from 'react';
import { Pressable, useWindowDimensions, View, ViewStyle } from 'react-native';

import { DaySheet } from '@/components/DaySheet';
import { ExercisePicker } from '@/components/ExercisePicker';
import { MixPicker } from '@/components/MixPicker';
import { Heading } from '@/components/Rail';
import { Button, Card, Field, Page, Segmented, Sheet, T, Waiting } from '@/components/ui';
import { type Draft, picks, withDay } from '@/lib/draft';
import { useDeleteOwn, useOwnWeek, useSaveOwn } from '@/lib/own';
import { ENVS, LEVELS, usePrefs } from '@/lib/prefs';
import { Colors, radius, tint, useStyles, useTheme, wash } from '@/lib/theme';
import type { OwnView } from '@/lib/types';
import { buzz } from '@/lib/workout';

type Asking = 'name' | 'setup' | 'leave' | 'delete' | null;

/** Building a program, or (`of`) changing one: a goal, the weeks, and a workout for each day. */
export default function BuildProgram() {
  const { of } = useLocalSearchParams<{ of?: string }>();
  const { level, env, goal } = usePrefs();
  const router = useRouter();
  const { c } = useTheme();
  const { width } = useWindowDimensions();
  const [draft, setDraft] = useState<Draft>(() =>
    of ? { of } : { level, env, goal: goal === 'lose_fat' ? goal : undefined },
  );
  const [changed, setChanged] = useState(false);
  const { data, error, refetch, isPlaceholderData } = useOwnWeek(draft);
  const save = useSaveOwn();
  const remove = useDeleteOwn();
  const [at, setAt] = useState<number | null>(null);
  const [adding, setAdding] = useState<'exercises' | 'fresh' | 'mix' | null>(null);
  const [asking, setAsking] = useState<Asking>(null);
  const [leave, setLeave] = useState<(() => void) | null>(null);
  const [name, setName] = useState('');

  const allow = usePreventRemove(changed && !leave, ({ repeat }) => {
    setAsking('leave');
    setLeave(() => repeat);
  });
  const change = (next: Draft) => {
    setDraft(next);
    setChanged(true);
    save.reset();
  };
  const close = () => {
    setAsking(null);
    setLeave(null);
  };

  if (!data) {
    return (
      <Page>
        <Waiting error={error} retry={refetch} />
      </Page>
    );
  }

  const today = at === null ? undefined : data.days[at];
  const put = (token: string, stay?: boolean) => {
    if (at !== null) change(withDay(draft, at, token));
    if (!stay || !token) setAt(null);
  };
  const done = () =>
    save.mutate(draft, {
      onSuccess: ({ slug, first }) => {
        allow();
        if (of) return router.back();
        router.replace({ pathname: '/program/[slug]', params: { slug } });
        router.push({ pathname: '/program/[slug]/day', params: { slug, week: '1', ...first } });
      },
    });

  return (
    <>
      <Page
        top={
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}>
            <T kind="title" accessibilityRole="header" style={{ flex: 1 }}>
              {data.title}
            </T>
            <Pressable
              accessibilityRole="button"
              hitSlop={12}
              onPress={() => {
                setName(data.title);
                setAsking('name');
              }}
            >
              <T kind="label" style={{ textDecorationLine: 'underline' }}>
                Rename
              </T>
            </Pressable>
          </View>
        }
      >
        {data.from_week ? (
          <T kind="small" muted style={{ marginTop: -8 }}>
            You’re in week {data.from_week}. What you change here starts this week; the weeks behind
            you stay as they are.
          </T>
        ) : null}

        <Card style={{ gap: 9, padding: 12 }}>
          <Segmented
            label="Goal"
            fit={width < 360}
            options={data.goals.map((g): [string, string] => [g.key, g.label])}
            value={data.goal}
            onChange={(v) => change({ ...draft, goal: v })}
          />
          <Segmented
            label="How long"
            options={data.week_choices.map((n): [string, string] => [`${n}`, `${n} weeks`])}
            value={`${data.weeks}`}
            onChange={(v) => change({ ...draft, weeks: Number(v) })}
          />
          <View style={{ flexDirection: 'row', alignItems: 'center', paddingLeft: 8 }}>
            <T kind="label" muted style={{ flex: 1 }}>
              Planned for
            </T>
            <Button
              title={setupName(data)}
              label={`Change level and place: ${setupName(data)}`}
              kind="line"
              small
              opens
              onPress={() => setAsking('setup')}
            />
          </View>
        </Card>

        <Week data={data} faint={isPlaceholderData} onDay={setAt} />
        <Sets data={data} />

        {save.error ? (
          <T kind="small" color={c.danger}>
            {save.error.message}
          </T>
        ) : null}
        <Button
          title={of ? 'Save changes' : 'Start week 1'}
          busy={save.isPending}
          disabled={!data.count || isPlaceholderData}
          onPress={() => (of && !changed ? router.back() : done())}
        />
        {of ? (
          <Button
            title="Delete this program"
            icon="trash3"
            kind="quiet"
            onPress={() => setAsking('delete')}
          />
        ) : null}
      </Page>

      <DaySheet
        name={adding ? null : (today?.name ?? null)}
        day={today?.day ?? null}
        level={data.level}
        env={data.env}
        onClose={() => setAt(null)}
        onPick={put}
        onExercises={(fresh) => setAdding(fresh ? 'fresh' : 'exercises')}
        onMix={() => setAdding('mix')}
      />
      <ExercisePicker
        open={adding === 'exercises' || adding === 'fresh'}
        onClose={() => setAdding(null)}
        title={`Exercises for ${today?.name ?? ''}`}
        env={data.env}
        here={adding === 'fresh' ? [] : (today?.day?.items.map((x) => x.slug) ?? [])}
        onPick={(list) => {
          const day = adding === 'fresh' ? null : (today?.day ?? null);
          const had = day?.items.map((x) => x.slug) ?? [];
          put(picks(day, [...had, ...list.map((x) => x.slug)]));
          setAdding(null);
        }}
      />
      <MixPicker
        open={adding === 'mix'}
        onClose={() => setAdding(null)}
        day={today?.name ?? ''}
        level={data.level}
        env={data.env}
        onPick={(groups) => {
          put(`mix:${groups.join('.')}`);
          setAdding(null);
        }}
      />

      <Sheet open={asking === 'name'} onClose={close} title="Name">
        <Field
          label="Name"
          value={name}
          onChangeText={setName}
          maxLength={40}
          selectTextOnFocus
          autoFocus
          autoCapitalize="sentences"
        />
        <Button
          title="Done"
          onPress={() => {
            if (name.trim() && name.trim() !== data.title) change({ ...draft, title: name.trim() });
            close();
          }}
        />
      </Sheet>
      <Sheet open={asking === 'setup'} onClose={close} title="Level and place">
        <T kind="label">Where you train</T>
        <Segmented
          label="Where you train"
          options={ENVS as [string, string][]}
          value={data.env}
          onChange={(v) => change({ ...draft, env: v })}
        />
        <T kind="label">Your level</T>
        <Segmented
          label="Your level"
          options={LEVELS as [string, string][]}
          value={data.level}
          onChange={(v) => change({ ...draft, level: v })}
        />
        <Button title="Done" onPress={close} style={{ marginTop: 4 }} />
      </Sheet>
      <Sheet
        open={asking === 'leave' || asking === 'delete'}
        onClose={close}
        title={asking === 'delete' ? 'Delete this program?' : 'Leave without saving?'}
      >
        <T muted>
          {asking === 'delete'
            ? 'The days you ticked go with it. Your finished workouts stay.'
            : 'What you built here will be lost.'}
        </T>
        {remove.error ? (
          <T kind="small" color={c.danger}>
            {remove.error.message}
          </T>
        ) : null}
        {asking === 'delete' ? (
          <Button
            title="Delete"
            kind="danger"
            busy={remove.isPending}
            onPress={() =>
              remove.mutate(of ?? '', {
                onSuccess: () => {
                  allow();
                  router.dismissTo('/programs');
                },
              })
            }
          />
        ) : (
          <Button title="Leave" kind="danger" onPress={() => leave?.()} />
        )}
        <Button
          title={asking === 'delete' ? 'Keep it' : 'Keep building'}
          kind="line"
          onPress={close}
        />
      </Sheet>
    </>
  );
}

const setupName = ({ level, env }: OwnView) =>
  [LEVELS.find(([k]) => k === level)?.[1], ENVS.find(([k]) => k === env)?.[1]].join(' · ');

function Week(props: { data: OwnView; faint: boolean; onDay: (weekday: number) => void }) {
  const s = useStyles(make);
  const theme = useTheme();
  const { data, faint, onDay } = props;
  return (
    <View style={{ gap: 10 }}>
      <View style={{ flexDirection: 'row', alignItems: 'baseline' }}>
        <T kind="heading" accessibilityRole="header" style={{ flex: 1 }}>
          Your week
        </T>
        <T kind="small" muted>
          {data.count} {data.count === 1 ? 'day' : 'days'}
        </T>
      </View>
      <View style={{ gap: 8, opacity: faint ? 0.6 : 1 }}>
        {data.days.map(({ weekday, name, day }) => (
          <View key={weekday} style={s.row}>
            <T kind="label" muted style={{ width: 34 }}>
              {name.slice(0, 3)}
            </T>
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={
                day ? `${name}: ${day.name}, ${day.label}` : `${name}: rest. Add a workout`
              }
              onPress={() => {
                buzz('tick');
                onDay(weekday);
              }}
              style={({ pressed }) => [
                s.slot,
                day ? { backgroundColor: wash(day.color, theme) } : s.rest,
                pressed && { opacity: 0.7 },
              ]}
            >
              <T kind="strong" muted={!day} style={{ flex: 1 }} numberOfLines={2}>
                {day?.name ?? '+ Add'}
              </T>
              <T kind="small" muted>
                {day?.label ?? 'Rest'}
              </T>
            </Pressable>
          </View>
        ))}
      </View>
    </View>
  );
}

function Sets({ data }: { data: OwnView }) {
  const s = useStyles(make);
  const { dark } = useTheme();
  return (
    <Card style={{ gap: 10 }}>
      <Heading title="Sets a week" text="6 to 20 for each is good" />
      <View style={{ gap: 9 }}>
        {data.sets.map((a) => (
          <View key={a.label} accessible accessibilityLabel={`${a.label}: ${a.sets}`} style={s.row}>
            <T kind="label" style={{ width: 80 }}>
              {a.label}
            </T>
            <View style={s.track}>
              <View
                style={[s.bar, { width: `${a.percent}%`, backgroundColor: tint(a.color, dark) }]}
              />
            </View>
            <T kind="label" style={{ width: 24, textAlign: 'right' }}>
              {a.sets}
            </T>
          </View>
        ))}
      </View>
      <T kind="small" muted>
        {data.tip}
      </T>
    </Card>
  );
}

const make = (c: Colors) => ({
  row: { flexDirection: 'row', alignItems: 'center', gap: 10 } as ViewStyle,
  slot: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    minHeight: 50,
    paddingHorizontal: 14,
    paddingVertical: 6,
    borderRadius: radius.md,
  } as ViewStyle,
  rest: { borderWidth: 1.5, borderStyle: 'dashed', borderColor: c.borderStrong } as ViewStyle,
  track: {
    flex: 1,
    height: 8,
    borderRadius: 4,
    backgroundColor: c.inset,
    overflow: 'hidden',
  } as ViewStyle,
  bar: { height: 8, borderRadius: 4 } as ViewStyle,
});
