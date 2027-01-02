import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useState } from 'react';
import { Alert, Pressable, View, ViewStyle } from 'react-native';

import { ExerciseRow, Rows } from '@/components/ExerciseRow';
import { Icon } from '@/components/Icon';
import { Heart } from '@/components/Heart';
import { MakeOwn } from '@/components/MakeOwn';
import { SetupButton } from '@/components/Setup';
import { ShareButton } from '@/components/ShareButton';
import { Hold, Sortable } from '@/components/Sortable';
import { StartWorkout } from '@/components/StartWorkout';
import { Button, Card, Chip, Count, IconButton, Page, Sheet, T, Waiting } from '@/components/ui';
import { api, queryString } from '@/lib/api';
import { usePrefs } from '@/lib/prefs';
import { Colors, radius, useStyles, useTheme } from '@/lib/theme';
import { exercises } from '@/lib/things';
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
  const params = useLocalSearchParams<{ key: string; level?: string; env?: string }>();
  const prefs = usePrefs();
  // A link somebody sent shows their workout, until the level or the place is changed here.
  const [sent, setSent] = useState(
    params.level && params.env ? { level: params.level, env: params.env } : undefined,
  );
  const { level, env } = sent ?? prefs;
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
  /** Dragged, or moved one place: shown at once, and kept for next time like a swap. */
  const order = useMutation({
    mutationFn: (next: Session) =>
      api<Session>(path + '/swap' + queryString({ add: adds }), {
        body: {
          ...{ level, env, add: adds },
          order: [...next.main, ...next.secondary].map((i) => i.slot),
        },
      }),
    onMutate: (next) => {
      const before = queries.getQueryData<Session>(key);
      queries.setQueryData(key, next);
      return before;
    },
    onSuccess: (next) => {
      queries.setQueryData(key, next);
      void queries.invalidateQueries({ queryKey: ['preview'] });
    },
    onError: (failed, _, before) => {
      queries.setQueryData(key, before);
      Alert.alert('That didn’t save', failed.message);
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
  const room = data.label.length * 15 + 26;
  const from: StartFrom = { from: 'session', p: focus, level, env, add: adds };
  /** The same for as long as the workout is: "Saved" is about this one. */
  const which = [focus, level, env, ...[...data.main, ...data.secondary].map((i) => i.slug)].join();
  const sorted = (part: 'main' | 'secondary', slots: string[]) =>
    order.mutate({
      ...data,
      [part]: slots.map((slot) => data[part].find((i) => i.slot === slot)!),
    });
  const list = (part: 'main' | 'secondary', before: number) => (
    <Rows>
      <Sortable ids={data[part].map((i) => i.slot)} onSort={(slots) => sorted(part, slots)}>
        {(slot, i, place) => {
          const item = data[part].find((x) => x.slot === slot)!;
          return (
            <ExerciseRow
              item={item}
              n={before + place + 1}
              first={!i}
              color={data.split.color}
              extra={item.swapped_from ? `rest ${item.rest} · your pick` : undefined}
            >
              <Hold>
                <IconButton
                  icon="arrow-left-right"
                  label={`Swap or move ${item.name}`}
                  color={item.swapped_from ? c.goldText : c.muted}
                  bg={item.swapped_from ? c.goldSoft : undefined}
                  onPress={() => setSwapping(item)}
                />
              </Hold>
            </ExerciseRow>
          );
        }}
      </Sortable>
    </Rows>
  );
  /** One place up or down, for who can't drag. */
  const step = (by: 1 | -1) => {
    const part = swapping && data.main.some((i) => i.slot === swapping.slot) ? 'main' : 'secondary';
    const slots = data[part].map((i) => i.slot);
    const at = slots.indexOf(swapping?.slot ?? '');
    if (at < 0 || !slots[at + by]) return undefined;
    return () => {
      [slots[at], slots[at + by]] = [slots[at + by], slots[at]];
      setSwapping(null);
      sorted(part, slots);
    };
  };

  return (
    <>
      <Page
        footer={
          <StartWorkout
            from={from}
            trainKey={data.train_key}
            beside={
              <>
                <Heart
                  round
                  workout={{
                    ...{ kind: 'session', slug: focus, title: data.label, picture: '' },
                    text: `${exercises(count)} · ${data.minutes} min`,
                    ...{ color: data.split.color, drawing: data.split.key },
                    ...{ train_key: data.train_key, start: from },
                  }}
                />
                <ShareButton round path={`/session/${focus}/${data.level}/${data.env}`} />
              </>
            }
            disabled={!count || isPlaceholderData}
          />
        }
        color={data.split.color}
        top={
          // What it is and for whom, each a button: the exercises are what the page is for.
          <View style={s.top}>
            <Pressable
              accessibilityRole={several ? 'button' : 'header'}
              accessibilityLabel={several ? `Change the focus: ${data.label}` : data.label}
              disabled={!several}
              hitSlop={8}
              onPress={() => setPicking(true)}
              style={({ pressed }) => [s.name, { flexBasis: room }, pressed && { opacity: 0.7 }]}
            >
              <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
                <T kind="title" style={{ fontSize: 30, lineHeight: 33, flexShrink: 1 }}>
                  {data.label}
                </T>
                {several ? <Icon name="chevron-down" size={15} color={c.muted} /> : null}
              </View>
              <T kind="small" muted>
                {data.covers}
              </T>
            </Pressable>
            <SetupButton
              levelOnly={data.any_setting}
              sent={sent}
              onDone={() => setSent(undefined)}
            />
          </View>
        }
      >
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
              {list('main', 0)}
              <T kind="note" muted>
                Tap the arrows to swap, hold them to move it up or down.{' '}
                {stretch
                  ? 'Stretching one side at a time? Do one hold on each side.'
                  : 'Top reps on every set? Add a little weight next time.'}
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
            {list('secondary', count)}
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

        {data.swapped || data.moved ? (
          <Button
            title={
              data.swapped
                ? `Undo ${data.swapped} ${data.swapped === 1 ? 'swap' : 'swaps'}${data.moved ? ' and your order' : ''}`
                : 'Undo your order'
            }
            icon="arrow-counterclockwise"
            kind="quiet"
            small
            style={{ alignSelf: 'flex-start' }}
            onPress={() => swap.mutate({ reset: true })}
          />
        ) : null}
        {count ? <MakeOwn from={from} id={which} /> : null}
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
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
          <T kind="small" muted style={{ flex: 1 }}>
            Your pick is saved for next time.
          </T>
          {([-1, 1] as const).map((by) => {
            const press = step(by);
            return (
              <View key={by} style={{ opacity: press ? 1 : 0.3 }}>
                <IconButton
                  icon={by < 0 ? 'chevron-up' : 'chevron-down'}
                  label={`Move ${swapping?.name ?? ''} ${by < 0 ? 'up' : 'down'}`}
                  disabled={!press}
                  bg={c.inset}
                  onPress={() => press?.()}
                />
              </View>
            );
          })}
        </View>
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
