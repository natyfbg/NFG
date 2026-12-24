import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Stack, useLocalSearchParams, useRouter } from 'expo-router';
import { useState } from 'react';
import { Pressable, ScrollView, View, ViewStyle } from 'react-native';

import { SplitFigure } from '@/components/BodyFigure';
import { ExerciseRow } from '@/components/ExerciseRow';
import { Icon } from '@/components/Icon';
import { SaveWorkout } from '@/components/SaveWorkout';
import { SetupButton } from '@/components/Setup';
import { StartWorkout } from '@/components/StartWorkout';
import { Button, Card, Chip, IconButton, Page, Sheet, T, Waiting } from '@/components/ui';
import { api, queryString } from '@/lib/api';
import { usePrefs } from '@/lib/prefs';
import { Colors, gutter, radius, useStyles, useTheme } from '@/lib/theme';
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
  const from: StartFrom = { from: 'session', p: focus, level, env, add: adds };
  /** The same for as long as the workout is: "Saved" is about this one. */
  const which = [focus, level, env, ...[...data.main, ...data.secondary].map((i) => i.slug)].join();
  const row = (item: SessionItem) => (
    <ExerciseRow
      key={item.slot + item.slug}
      item={item}
      color={data.split.color}
      extra={item.swapped_from ? 'your pick' : ''}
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
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}>
          <View style={{ flex: 1, gap: 4 }}>
            <T kind="title" accessibilityRole="header">
              {data.label}
            </T>
            <T muted>{data.covers}</T>
            <T kind="label" muted>
              {count} exercises · {data.minutes} min
            </T>
          </View>
          <SplitFigure split={data.split.key} color={data.split.color} size={104} />
        </View>

        <ScrollView
          horizontal
          showsHorizontalScrollIndicator={false}
          style={{ marginHorizontal: -gutter, flexGrow: 0 }}
          contentContainerStyle={{ gap: 8, paddingHorizontal: gutter }}
        >
          {data.focuses.map((f) => (
            <Chip
              key={f.key}
              label={f.label}
              on={f.key === focus}
              onPress={() => setFocus(f.key)}
            />
          ))}
        </ScrollView>

        <View style={{ flexDirection: 'row', gap: 8 }}>
          <SetupButton levelOnly={data.any_setting} />
          {data.swapped ? (
            <Button
              title={`Undo ${data.swapped} ${data.swapped === 1 ? 'swap' : 'swaps'}`}
              icon="arrow-counterclockwise"
              kind="quiet"
              small
              onPress={() => swap.mutate({ reset: true })}
            />
          ) : null}
        </View>

        {data.purpose.text ? (
          <T kind="small" muted>
            <T kind="label">{data.purpose.name}:</T> {data.purpose.text}
          </T>
        ) : null}

        {data.warmup.items.length ? (
          <Card style={{ paddingVertical: 4 }}>
            <Pressable
              accessibilityRole="button"
              accessibilityState={{ expanded: warmOpen }}
              onPress={() => setWarmOpen(!warmOpen)}
              style={s.fold}
            >
              <T kind="strong" style={{ flex: 1 }}>
                Warm up
              </T>
              <T kind="small" muted>
                {data.warmup.minutes} min
              </T>
              <Icon name={warmOpen ? 'dash-lg' : 'plus-lg'} size={14} color={c.muted} />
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
          <T kind="heading">Main lifts</T>
          {count ? (
            data.main.map(row)
          ) : (
            <T muted>Nothing for this level and setting yet. Try another one.</T>
          )}
        </View>

        {data.secondary.length ? (
          <View style={{ gap: 8 }}>
            <T kind="heading">Secondary lifts</T>
            <T kind="small" muted>
              Time left? Carry on with these, about {data.secondary_minutes} more minutes.
            </T>
            {data.secondary.map(row)}
          </View>
        ) : null}

        {data.adds.length ? (
          <View style={{ gap: 10 }}>
            <T kind="heading">Add to it</T>
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
              {data.adds.map((a) => (
                <Chip
                  key={a.key}
                  label={a.label}
                  on={adds.includes(a.key)}
                  onPress={() =>
                    setAdds((old) =>
                      old.includes(a.key) ? old.filter((x) => x !== a.key) : [...old, a.key],
                    )
                  }
                />
              ))}
            </View>
          </View>
        ) : null}
      </Page>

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
