import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Stack, useLocalSearchParams, useRouter } from 'expo-router';
import { useState } from 'react';
import { Pressable, View, ViewStyle } from 'react-native';

import { ExerciseRow, Rows } from '@/components/ExerciseRow';
import { Icon } from '@/components/Icon';
import { SaveWorkout } from '@/components/SaveWorkout';
import { SetupButton } from '@/components/Setup';
import { StartWorkout } from '@/components/StartWorkout';
import { Button, Card, Chip, Count, IconButton, Page, Sheet, T, Waiting } from '@/components/ui';
import { api, queryString } from '@/lib/api';
import { usePrefs } from '@/lib/prefs';
import { Colors, radius, useStyles, useTheme } from '@/lib/theme';
import type { Session, SessionItem, StartFrom, SwapOption } from '@/lib/types';

const TIERS: [SwapOption['tier'], string][] = [
  ['original', 'From the plan'],
  ['swaps', 'Good swaps'],
  ['easier', 'Easier'],
  ['harder', 'Harder'],
  ['more', 'Also trains this'],
];

export default function SessionScreen() {
  const s = useStyles(make);
  const { c } = useTheme();
  const router = useRouter();
  const queries = useQueryClient();
  const params = useLocalSearchParams<{ key: string }>();
  const { level, env } = usePrefs();
  const [focus, setFocus] = useState(params.key);
  const [adds, setAdds] = useState<string[]>([]);
  const [swapping, setSwapping] = useState<SessionItem | null>(null);
  const [warmOpen, setWarmOpen] = useState(false);
  const [picking, setPicking] = useState(false);

  const path = `/sessions/${focus}`;
  const key = ['session', focus, level, env, adds];
  const { data, error, refetch, isPlaceholderData } = useQuery({
    queryKey: key,
    queryFn: () => api<Session>(path, { query: { level, env, add: adds } }),
    placeholderData: keepPreviousData,
  });

  const swap = useMutation({
    mutationFn: (body: { slot: string; pick: string } | { reset: true }) =>
      api<Session>(path + '/swap' + queryString({ add: adds }), {
        body: { level, env, add: adds, ...body },
      }),
    onSuccess: (next) => {
      queries.setQueryData(key, next);
      void queries.invalidateQueries({ queryKey: ['session', focus], refetchType: 'none' });
      void queries.invalidateQueries({ queryKey: ['preview'] });
      setSwapping(null);
    },
  });
  if (!data) {
    return (
      <Page>
        <Waiting error={error} retry={refetch} />
      </Page>
    );
  }

  const count = data.main.length;
  const stretch = data.split.key === 'stretch';
  const several = data.focuses.length > 1;
  // About the title's own width, so the button only moves to a second line for long names.
  const room = data.label.length * 13 + 26;
  const from: StartFrom = { from: 'session', p: focus, level, env, add: adds };
  /** The same for as long as the workout is: "Saved" is about this one. */
  const which = [focus, level, env, ...[...data.main, ...data.secondary].map((i) => i.slug)].join();
  const row = (before: number) => (item: SessionItem, i: number) => (
    <ExerciseRow
      key={item.slot + item.slug}
      item={item}
      n={before + i + 1}
      first={!i}
      color={data.split.color}
      extra={item.swapped_from ? `rest ${item.rest} · your pick` : undefined}
    >
      {item.options.length ? (
        <IconButton
          icon="arrow-left-right"
          label={`Swap ${item.name}`}
          color={item.swapped_from ? c.goldText : c.muted}
          bg={item.swapped_from ? c.goldSoft : undefined}
          onPress={() => setSwapping(item)}
        />
      ) : null}
    </ExerciseRow>
  );

  return (
    <>
      <Stack.Screen
        options={{
          title: data.split.label,
          headerRight: () => (count ? <SaveWorkout key={which} from={from} /> : null),
        }}
      />
      <Page
        footer={
          <StartWorkout
            from={from}
            trainKey={data.train_key}
            disabled={!count || isPlaceholderData}
          />
        }
      >
        {/* What it is and for whom, each a button: the exercises are what the page is for. */}
        <View style={s.top}>
          <View style={[s.mark, { backgroundColor: data.split.color }]} />
          <Pressable
            accessibilityRole={several ? 'button' : 'header'}
            accessibilityLabel={several ? `Change the focus: ${data.label}` : data.label}
            disabled={!several}
            hitSlop={8}
            onPress={() => setPicking(true)}
            style={({ pressed }) => [s.name, { flexBasis: room }, pressed && { opacity: 0.7 }]}
          >
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
              <T kind="title" style={{ fontSize: 25, lineHeight: 30, flexShrink: 1 }}>
                {data.label}
              </T>
              {several ? <Icon name="chevron-down" size={15} color={c.muted} /> : null}
            </View>
            <T kind="small" muted>
              {data.covers}
            </T>
          </Pressable>
          <SetupButton levelOnly={data.any_setting} />
        </View>
        {data.swapped ? (
          <Button
            title={`Undo ${data.swapped} ${data.swapped === 1 ? 'swap' : 'swaps'}`}
            icon="arrow-counterclockwise"
            kind="quiet"
            small
            style={{ alignSelf: 'flex-start' }}
            onPress={() => swap.mutate({ reset: true })}
          />
        ) : null}

        {data.warmup.items.length ? (
          <Card style={{ paddingVertical: 4 }}>
            <Pressable
              accessibilityRole="button"
              accessibilityState={{ expanded: warmOpen }}
              onPress={() => setWarmOpen(!warmOpen)}
              style={s.fold}
            >
              <Icon name="stopwatch" size={16} color={c.muted} />
              <T kind="label">Warm-up · {data.warmup.minutes} min</T>
              <T kind="small" muted numberOfLines={1} style={{ flex: 1 }}>
                {warmOpen ? '' : data.warmup.items.map((w) => w.name).join(' · ')}
              </T>
              <Icon name={warmOpen ? 'dash-lg' : 'chevron-down'} size={13} color={c.muted} />
            </Pressable>
            {warmOpen
              ? data.warmup.items.map((w) => (
                  <Pressable
                    key={w.slug}
                    accessibilityRole="button"
                    onPress={() =>
                      router.push({ pathname: '/exercise/[slug]', params: { slug: w.slug } })
                    }
                    style={s.warm}
                  >
                    <T kind="small" style={{ flex: 1 }}>
                      {w.name}
                    </T>
                    <T kind="small" muted>
                      {w.reps}
                    </T>
                  </Pressable>
                ))
              : null}
          </Card>
        ) : null}

        <View style={{ opacity: isPlaceholderData ? 0.5 : 1, gap: 8 }}>
          <View style={s.head}>
            <T kind="heading">{stretch ? 'Stretches' : 'Main lifts'}</T>
            <Count n={count} />
            <T kind="label" muted style={{ marginLeft: 'auto' }}>
              about {data.minutes} min{data.warmup.items.length ? ' with warm-up' : ''}
            </T>
          </View>
          {count ? (
            <>
              <Rows>{data.main.map(row(0))}</Rows>
              <T kind="note" muted>
                {stretch
                  ? 'Stretching one side at a time? Do one hold on each side.'
                  : 'Top reps on every set? Add a little weight next time, or take a harder swap.'}
              </T>
            </>
          ) : (
            <T muted>Nothing for this level and setting yet. Try another one.</T>
          )}
        </View>

        {data.secondary.length ? (
          <View style={{ gap: 8 }}>
            <View style={s.head}>
              <T kind="heading">Secondary lifts</T>
              <Count n={data.secondary.length} />
              <T kind="label" muted style={{ marginLeft: 'auto' }}>
                optional · {data.secondary_minutes} min more
              </T>
            </View>
            <Rows>{data.secondary.map(row(count))}</Rows>
          </View>
        ) : null}

        {data.adds.length ? (
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
            {data.adds.map((a) => (
              <Chip
                key={a.key}
                lead={adds.includes(a.key) ? 'check-lg' : 'plus-lg'}
                label={a.label}
                hint={`Add ${a.label}`}
                on={adds.includes(a.key)}
                onPress={() =>
                  setAdds((old) =>
                    old.includes(a.key) ? old.filter((x) => x !== a.key) : [...old, a.key],
                  )
                }
              />
            ))}
          </View>
        ) : null}
      </Page>
      <Sheet open={picking} onClose={() => setPicking(false)} title={data.split.label}>
        <View style={{ gap: 4 }}>
          {data.focuses.map((f) => (
            <Pressable
              key={f.key}
              accessibilityRole="radio"
              accessibilityState={{ checked: f.key === focus }}
              onPress={() => {
                setFocus(f.key);
                setPicking(false);
              }}
              style={({ pressed }) => [
                s.option,
                f.key === focus && { backgroundColor: c.inset },
                pressed && { opacity: 0.7 },
              ]}
            >
              <T kind="strong" style={{ flex: 1 }}>
                {f.label}
              </T>
              {f.key === focus ? <Icon name="check-lg" size={17} color={c.text} /> : null}
            </Pressable>
          ))}
        </View>
      </Sheet>

      <Sheet
        open={!!swapping}
        onClose={() => setSwapping(null)}
        title={swapping ? `Swap ${swapping.name}` : ''}
      >
        {swap.error ? (
          <T kind="small" color={c.danger}>
            {swap.error.message}
          </T>
        ) : null}
        <T kind="small" muted>
          Your pick is saved for next time.
        </T>
        {TIERS.map(([tier, title]) => {
          const list = swapping?.options.filter((o) => o.tier === tier) ?? [];
          return list.length ? (
            <View key={tier} style={{ gap: 6 }}>
              <T kind="label" muted>
                {title}
              </T>
              {list.map((o) => (
                <Pressable
                  key={o.slug}
                  accessibilityRole="button"
                  accessibilityState={{ disabled: o.used || swap.isPending }}
                  disabled={o.used || swap.isPending}
                  onPress={() => swapping && swap.mutate({ slot: swapping.slot, pick: o.slug })}
                  style={({ pressed }) => [s.option, (pressed || o.used) && { opacity: 0.5 }]}
                >
                  <T kind="strong" style={{ flex: 1 }}>
                    {o.name}
                  </T>
                  <T kind="small" muted>
                    {o.used ? 'In this session' : o.tag}
                  </T>
                </Pressable>
              ))}
            </View>
          ) : null;
        })}
      </Sheet>
    </>
  );
}

const make = (c: Colors) => ({
  top: { flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap', gap: 10 } as ViewStyle,
  name: { flexGrow: 1, flexShrink: 1 } as ViewStyle,
  mark: { width: 5, alignSelf: 'stretch', borderRadius: 3 } as ViewStyle,
  head: { flexDirection: 'row', alignItems: 'center', gap: 8 } as ViewStyle,
  fold: { flexDirection: 'row', alignItems: 'center', gap: 12, minHeight: 48 } as ViewStyle,
  warm: {
    flexDirection: 'row',
    alignItems: 'center',
    minHeight: 44,
    borderTopWidth: 1,
    borderTopColor: c.border,
  } as ViewStyle,
  option: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    minHeight: 52,
    paddingHorizontal: 14,
    paddingVertical: 8,
    borderRadius: radius.sm,
    borderWidth: 1,
    borderColor: c.border,
  } as ViewStyle,
});
