import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useKeepAwake } from 'expo-keep-awake';
import { Href, useRouter } from 'expo-router';
import { useCallback, useEffect, useRef, useState } from 'react';
import {
  Pressable,
  ScrollView,
  ScrollViewInstance,
  TextInput,
  TextStyle,
  useWindowDimensions,
  View,
  ViewStyle,
} from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { Thumb } from '@/components/BodyFigure';
import { ExercisePicker } from '@/components/ExercisePicker';
import { Icon } from '@/components/Icon';
import { RestAlertOffer } from '@/components/RestAlerts';
import { TogetherHead } from '@/components/Together';
import { Head } from '@/components/Top';
import { Button, Card, Footer, KeyboardRoom, Page, Sheet, T, Waiting } from '@/components/ui';
import { workoutColor } from '@/lib/daycolor';
import { restText } from '@/lib/format';
import { clock, MAX_EXERCISES, nextItem, swapFor } from '@/lib/outbox';
import { joined, matesOf, turn } from '@/lib/together';
import { usePrefs } from '@/lib/prefs';
import { exerciseQuery, useCatalog } from '@/lib/saved';
import {
  fieldLabel,
  FIELDS,
  placeholder,
  rowId,
  shown,
  sourcePath,
  toLog,
  Typed,
} from '@/lib/sets';
import { blend, Colors, font, gutter, radius, useStyles, useTheme } from '@/lib/theme';
import type { Field, SwapChoice, WorkoutItem } from '@/lib/types';
import { buzz, Rest, useWorkout } from '@/lib/workout';

const GAP = 10;
const after = (item: WorkoutItem) => (item.rest_seconds ? restText(item.rest_seconds) : '');

export default function Train() {
  useKeepAwake();
  const s = useStyles(make);
  const { c } = useTheme();
  const edge = useSafeAreaInsets();
  const { width } = useWindowDimensions();
  const router = useRouter();
  const live = useWorkout();
  const { workout } = live;
  const [picked, setPicked] = useState<number | null>(null);
  const [typed, setTyped] = useState<Typed>({});
  const [missing, setMissing] = useState('');
  const [ending, setEnding] = useState(false);
  const [warmOpen, setWarmOpen] = useState(false);
  const [swapping, setSwapping] = useState<WorkoutItem | null>(null);
  /** The whole library is open: for more exercises, or for one in place of `item`. */
  const [picking, setPicking] = useState<{ item?: WorkoutItem } | null>(null);
  const { level } = usePrefs();
  useCatalog(); // on the phone before the signal goes
  // The page of the exercise they're on is one tap away: fetched ahead, so it opens at once.
  const now = workout?.items[picked ?? Math.max(0, nextItem(workout))]?.slug;
  const queries = useQueryClient();
  useEffect(() => {
    if (now) void queries.prefetchQuery(exerciseQuery(now));
  }, [now, queries]);
  const scroller = useRef<ScrollViewInstance>(null);
  const first = useRef(0);
  const heights = useRef<number[]>([]);

  const leave = useCallback(() => {
    if (router.canGoBack()) router.back();
    else router.replace('/');
  }, [router]);

  const finish = useMutation({
    mutationFn: live.finish,
    onSuccess: (done) => {
      setEnding(false);
      if (!done) return leave();
      buzz('done');
      router.replace({ pathname: '/workout/[id]', params: { id: done.id, fresh: '1' } });
    },
  });
  const discard = useMutation({
    mutationFn: live.discard,
    onSuccess: () => {
      setEnding(false);
      leave();
    },
  });
  const rows = useMutation({
    mutationFn: (v: { item: WorkoutItem; action: 'add' | 'remove' }) =>
      live.changeRows(v.item, v.action),
  });

  if (!workout) {
    return (
      <Page>
        {live.loading || finish.isSuccess || discard.isSuccess ? (
          <Waiting />
        ) : (
          <View style={{ gap: 16, paddingTop: 40 }}>
            <T kind="heading">No workout in progress</T>
            <Button title="Pick a session" onPress={() => router.replace('/')} />
          </View>
        )}
      </Page>
    );
  }

  const open = picked ?? Math.max(0, nextItem(workout));
  const { done, total } = workout.progress;
  const complete = done === total && total > 0;
  const from = sourcePath(workout.source);
  /** Where a session's ones for when there's time left begin. A program's are all part of the
      day. */
  const extras =
    workout.source?.kind === 'session'
      ? workout.items.findIndex((i) => /optional|secondary/.test(i.role))
      : -1;

  const show = (index: number) => {
    setPicked(index);
    setTimeout(() => {
      const above = heights.current
        .slice(0, index)
        .reduce((sum, h, j) => sum + h + (joined(workout.items, j + 1) ? 0 : GAP), 0);
      scroller.current?.scrollTo({ y: first.current + above - GAP });
    }, 80); // once the one that was open has folded
  };

  /** Its page, over the workout: back (or a swipe) is right here again. */
  const look = (item: WorkoutItem) =>
    router.push({ pathname: '/exercise/[slug]', params: { slug: item.slug } });

  const tick = (item: WorkoutItem, index: number, row: number) => {
    const id = rowId(item, row);
    if (item.rows[row].done) {
      // Undo keeps the numbers in the boxes, ready to correct.
      const back = Object.fromEntries(
        FIELDS[item.kind].map((f) => [f, shown(item, row, f, typed)]),
      );
      setTyped((old) => ({ ...old, [id]: back }));
      return live.undo(item, row);
    }
    const ready = toLog(item, row, typed);
    if ('missing' in ready) return setMissing(`${id}:${ready.missing}`);
    setMissing('');
    live.log(item, row, ready.values);
    // `workout` is still from before this set. In a superset or circuit the next one's turn
    // comes after every set.
    const mate = turn(workout.items, index, 1);
    if (mate >= 0) {
      if (mate !== index) show(mate);
    } else if (item.done + 1 >= item.rows.length) {
      const next = nextItem(workout, index);
      if (next >= 0 && next !== index) show(next);
    }
  };

  const here = new Set(workout.items.map((i) => i.slug));
  const choices = (item: WorkoutItem | null) => item?.swaps?.filter((x) => !here.has(x.slug)) ?? [];
  const swap = (item: WorkoutItem, pick: SwapChoice, from?: string) => {
    const at = workout.items.findIndex((i) => i.key === item.key);
    live.swap(item, pick, from);
    setSwapping(null);
    setPicked(item.done ? at + 1 : at); // sets already done stay above, with the old one
  };

  const type = (item: WorkoutItem, row: number, field: Field, value: string) => {
    const id = rowId(item, row);
    setMissing('');
    setTyped((old) => ({ ...old, [id]: { ...old[id], [field]: value.replace(/[^\d.,]/g, '') } }));
  };

  return (
    <KeyboardRoom>
      <Head color={workoutColor(workout.title, workout.items)} style={{ gap: 8 }}>
        <View style={s.head}>
          <Pressable
            style={{ flex: 1 }}
            disabled={!from}
            accessibilityRole={from ? 'link' : 'header'}
            accessibilityLabel={from ? `${workout.title}, open its page` : workout.title}
            onPress={() => from && router.dismissTo(from as Href)}
          >
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}>
              <T kind="big" numberOfLines={1} style={{ flexShrink: 1 }}>
                {workout.title}
              </T>
              {from ? <Icon name="chevron-right" size={11} color={c.muted} /> : null}
            </View>
            <Elapsed since={workout.started_at} done={done} total={total} />
          </Pressable>
          <Button title="Finish" kind="ink" small onPress={() => setEnding(true)} />
        </View>
        <View style={s.track}>
          <View style={[s.bar, { width: `${total ? (done / total) * 100 : 0}%` }]} />
        </View>
        {live.waiting || workout.id.startsWith('phone-') ? (
          <View style={s.offline}>
            <Icon name="wifi-off" size={15} color={c.muted} />
            <T kind="small" muted style={{ flex: 1 }}>
              {live.waiting
                ? `${live.waiting === 1 ? '1 set' : `${live.waiting} sets`} saved on this phone, sending when there’s signal.`
                : 'Started with no signal. It’s saved on this phone and joins your history later.'}
            </T>
          </View>
        ) : null}
      </Head>

      <ScrollView
        ref={scroller}
        keyboardShouldPersistTaps="handled"
        contentContainerStyle={{ padding: gutter, paddingTop: 16, gap: GAP, paddingBottom: 32 }}
      >
        {workout.source.warmup?.length ? (
          <Card style={{ paddingVertical: 2 }}>
            <Pressable
              accessibilityRole="button"
              accessibilityState={{ expanded: warmOpen }}
              onPress={() => setWarmOpen(!warmOpen)}
              style={s.fold}
            >
              <Icon name="stopwatch" size={16} color={c.muted} />
              <T kind="label">Warm up first</T>
              <T kind="small" muted numberOfLines={1} style={{ flex: 1 }}>
                {warmOpen ? '' : workout.source.warmup.map((w) => w.name).join(' · ')}
              </T>
              <Icon name={warmOpen ? 'dash-lg' : 'chevron-down'} size={13} color={c.muted} />
            </Pressable>
            {warmOpen
              ? workout.source.warmup.map((w) => (
                  <View key={w.slug} style={[s.fold, s.warm]}>
                    <T kind="small" style={{ flex: 1 }}>
                      {w.name}
                    </T>
                    <T kind="small" muted>
                      {w.reps}
                    </T>
                  </View>
                ))
              : null}
          </Card>
        ) : null}

        {workout.items.map((item, i) => {
          const on = i === open;
          const all = item.done === item.rows.length;
          const fields = FIELDS[item.kind];
          const mates = matesOf(workout.items, i);
          const [up, down] = [joined(workout.items, i), joined(workout.items, i + 1)];
          return (
            <View
              key={item.key}
              style={up ? { marginTop: -GAP } : undefined}
              onLayout={(e) => {
                heights.current[i] = e.nativeEvent.layout.height;
                if (i === 0) first.current = e.nativeEvent.layout.y;
              }}
            >
              {/* Inside, so the sum of the heights above still says where an exercise is. */}
              {i === extras ? (
                <View style={s.extras}>
                  <T kind="heading">Secondary</T>
                  <T kind="small" muted style={{ flex: 1 }}>
                    Optional: keep going, or finish here
                  </T>
                </View>
              ) : null}
              {mates.length && !up ? (
                <TogetherHead
                  count={mates.length}
                  rounds={Math.max(...mates.map((m) => m.rows.length))}
                  rest={after(mates[mates.length - 1])}
                />
              ) : null}
              <View
                style={[
                  s.item,
                  on && { borderColor: c.borderStrong },
                  up && { borderTopWidth: 0, borderTopLeftRadius: 0, borderTopRightRadius: 0 },
                  down && { borderBottomLeftRadius: 0, borderBottomRightRadius: 0 },
                ]}
              >
                <View style={[s.edge, { backgroundColor: item.group?.color ?? '#6D4C9F' }]} />
                {/* The picture is always the way to the exercise's page, and so is the name
                    once the card is open; a closed card opens. */}
                <Pressable
                  accessibilityRole={on ? 'link' : 'button'}
                  accessibilityState={{ expanded: on }}
                  accessibilityLabel={`${item.name}, ${item.done} of ${item.rows.length} sets done${on ? ', see how to do it' : ''}`}
                  onPress={() => (on ? look(item) : show(i))}
                  style={({ pressed }) => [s.itemHead, pressed && { opacity: 0.7 }]}
                >
                  <Pressable
                    accessibilityRole="link"
                    accessibilityLabel={`How to do ${item.name}`}
                    hitSlop={8}
                    onPress={() => look(item)}
                    style={({ pressed }) => pressed && { opacity: 0.6 }}
                  >
                    <Thumb works={item.works} color={item.group?.color ?? c.muted} size={52} />
                    <View style={[s.place, all && { backgroundColor: c.success }]}>
                      {all ? (
                        <Icon name="check-lg" size={11} color={c.surface} />
                      ) : (
                        <T kind="note" color="#ffffff">
                          {i + 1}
                        </T>
                      )}
                    </View>
                  </Pressable>
                  <View style={{ flex: 1 }}>
                    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}>
                      <T
                        kind="strong"
                        numberOfLines={2}
                        muted={all && !on}
                        style={{ flexShrink: 1 }}
                      >
                        {item.name}
                      </T>
                      {on ? <Icon name="chevron-right" size={11} color={c.muted} /> : null}
                    </View>
                    <T kind="small" muted>
                      {item.target.sets} × {item.target.reps}
                      {item.rest_seconds && !mates.length
                        ? `   rest ${restText(item.rest_seconds)}`
                        : ''}
                    </T>
                  </View>
                  <T kind="label" color={all ? c.success : c.muted}>
                    {item.done}/{item.rows.length}
                  </T>
                </Pressable>

                {on ? (
                  <View style={{ gap: 8, paddingTop: 12 }}>
                    {item.last_time ? (
                      <T kind="small" muted>
                        Last time: {item.last_time}
                      </T>
                    ) : null}
                    {item.today ? <T kind="label">{item.today}</T> : null}
                    {item.note ? (
                      <T kind="small" muted>
                        {item.note}
                      </T>
                    ) : null}
                    {item.rows.map((row, n) => {
                      return (
                        <View key={n} style={s.set}>
                          <T kind="label" muted style={{ width: 22 }}>
                            {n + 1}
                          </T>
                          {fields.map((f) => (
                            <View
                              key={f}
                              style={[
                                s.box,
                                row.done && {
                                  backgroundColor: c.successSoft,
                                  borderColor: 'transparent',
                                },
                                missing === `${rowId(item, n)}:${f}` && { borderColor: c.danger },
                              ]}
                            >
                              <TextInput
                                accessibilityLabel={`Set ${n + 1}, ${fieldLabel(f, workout.unit)}`}
                                editable={!row.done}
                                keyboardType="decimal-pad"
                                inputMode="decimal"
                                inputAccessoryViewButtonLabel="Done"
                                selectTextOnFocus
                                maxLength={6}
                                value={shown(item, n, f, typed)}
                                placeholder={placeholder(item, n, f, typed)}
                                placeholderTextColor={c.muted}
                                onChangeText={(v) => type(item, n, f, v)}
                                style={s.number}
                              />
                              {/* On the narrowest phones a range needs the whole box. */}
                              {width < 360 && f !== 'weight' ? null : (
                                <T kind="label" muted>
                                  {fieldLabel(f, workout.unit)}
                                </T>
                              )}
                            </View>
                          ))}
                          <Pressable
                            accessibilityRole="checkbox"
                            accessibilityState={{ checked: row.done }}
                            accessibilityLabel={`Set ${n + 1} done`}
                            onPress={() => tick(item, i, n)}
                            hitSlop={4}
                            style={({ pressed }) => [
                              s.tick,
                              row.done && { backgroundColor: c.success, borderColor: c.success },
                              pressed && { opacity: 0.7 },
                            ]}
                          >
                            <Icon
                              name="check-lg"
                              size={20}
                              color={row.done ? c.surface : c.borderStrong}
                            />
                          </Pressable>
                        </View>
                      );
                    })}
                    <View style={s.tools}>
                      <Button
                        title="Set"
                        label="Add a set"
                        icon="plus-lg"
                        kind="quiet"
                        small
                        style={s.tool}
                        disabled={rows.isPending}
                        onPress={() => rows.mutate({ item, action: 'add' })}
                      />
                      {item.rows.length > 1 && !item.rows[item.rows.length - 1].done ? (
                        <Button
                          title="Set"
                          label="Remove a set"
                          icon="dash-lg"
                          kind="quiet"
                          small
                          style={s.tool}
                          disabled={rows.isPending}
                          onPress={() => rows.mutate({ item, action: 'remove' })}
                        />
                      ) : null}
                      {!all ? (
                        <Button
                          title="Swap"
                          icon="arrow-left-right"
                          kind="quiet"
                          small
                          style={s.tool}
                          onPress={() => setSwapping(item)}
                        />
                      ) : null}
                      <View style={{ flex: 1 }} />
                      <Button
                        title="How to"
                        kind="quiet"
                        small
                        style={s.tool}
                        onPress={() => look(item)}
                      />
                    </View>
                    {rows.error ? (
                      <T kind="small" color={c.danger}>
                        {rows.error.message}
                      </T>
                    ) : null}
                  </View>
                ) : null}
              </View>
            </View>
          );
        })}
        {workout.items.length ? null : (
          <T muted style={{ paddingVertical: 8 }}>
            Add the exercises you’re doing today. Sets can be added or taken away as you go.
          </T>
        )}
        {workout.items.length < MAX_EXERCISES ? (
          <Button
            title={workout.items.length ? 'Add exercise' : 'Add exercises'}
            icon="plus-lg"
            kind={workout.items.length ? 'line' : 'gold'}
            onPress={() => setPicking({})}
          />
        ) : null}
        {done && !complete ? (
          <Button
            title="Finish workout"
            icon="check-lg"
            style={{ marginTop: 6 }}
            onPress={() => setEnding(true)}
          />
        ) : null}
      </ScrollView>

      {live.rest ? (
        <RestBar key={live.rest.endsAt} rest={live.rest} onChange={live.setRest} />
      ) : complete ? (
        <Footer>
          {finish.error ? (
            <T kind="small" color={c.danger}>
              {finish.error.message}
            </T>
          ) : null}
          <Button
            title="Finish workout"
            icon="check-lg"
            busy={finish.isPending}
            onPress={() => finish.mutate()}
          />
        </Footer>
      ) : null}

      <Sheet
        open={!!swapping}
        onClose={() => setSwapping(null)}
        title={swapping ? `Swap ${swapping.name}` : ''}
      >
        <T kind="small" muted>
          {swapping?.done
            ? 'The sets you’ve done stay. The rest go to the one you pick, just for this workout.'
            : choices(swapping).length
              ? 'These train the same muscles. Just for this workout.'
              : 'Just for this workout.'}
        </T>
        <View style={{ flexDirection: 'row', gap: 8 }}>
          <Button
            title="All exercises"
            icon="search"
            kind="line"
            small
            onPress={() => {
              const item = swapping ?? undefined;
              setSwapping(null);
              setPicking({ item });
            }}
          />
          {swapping && !swapping.done ? (
            <Button
              title="Take it out"
              label={`Take ${swapping.name} out of this workout`}
              icon="trash3"
              kind="line"
              small
              onPress={() => {
                live.remove(swapping);
                setSwapping(null);
                setPicked(null);
              }}
            />
          ) : null}
        </View>
        <View style={{ gap: 6 }}>
          {choices(swapping).map((o) => (
            <Pressable
              key={o.slug}
              accessibilityRole="button"
              accessibilityLabel={`Swap to ${o.name}`}
              onPress={() => swapping && swap(swapping, o)}
              style={({ pressed }) => [s.option, pressed && { opacity: 0.5 }]}
            >
              <Thumb works={o.works} color={o.group?.color ?? c.muted} size={44} />
              <View style={{ flex: 1 }}>
                <T kind="strong" numberOfLines={2}>
                  {o.name}
                </T>
                {o.equipment ? (
                  <T kind="small" muted>
                    {o.equipment}
                  </T>
                ) : null}
              </View>
            </Pressable>
          ))}
        </View>
      </Sheet>

      <ExercisePicker
        open={!!picking}
        onClose={() => setPicking(null)}
        title={picking?.item ? `Swap ${picking.item.name}` : 'Add exercises'}
        here={workout.items.map((i) => i.slug)}
        env={workout.source.env}
        single={!!picking?.item}
        onPick={(picks) => {
          if (picking?.item) swap(picking.item, swapFor(picking.item, picks[0]), level);
          else {
            live.add(picks, level);
            if (complete) setPicked(null); // straight to the first new one
          }
          setPicking(null);
        }}
      />

      <Sheet open={ending} onClose={() => setEnding(false)} title="Finish this workout?">
        <T muted>
          {done
            ? `${done} of ${total} sets done. What you logged is saved to your history.`
            : 'Nothing logged yet, so there’s nothing to save.'}
        </T>
        {finish.error || discard.error ? (
          <T kind="small" color={c.danger}>
            {(finish.error ?? discard.error)?.message}
          </T>
        ) : null}
        {done ? (
          <Button
            title="Finish and save"
            busy={finish.isPending}
            disabled={discard.isPending}
            onPress={() => finish.mutate()}
          />
        ) : null}
        <Button title="Keep going" kind="line" onPress={() => setEnding(false)} />
        <Button
          title="Throw it away"
          kind="danger"
          busy={discard.isPending}
          disabled={finish.isPending}
          onPress={() => discard.mutate()}
        />
      </Sheet>
    </KeyboardRoom>
  );
}

/** Counts once a second; kept apart so only this line redraws. */
function useNow(): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 500);
    return () => clearInterval(timer);
  }, []);
  return now;
}

function Elapsed({ since, done, total }: { since: string; done: number; total: number }) {
  const now = useNow();
  return (
    <T kind="small" muted style={{ fontVariant: ['tabular-nums'] }}>
      {clock((now - Date.parse(since)) / 1000)} · {done} of {total} sets
    </T>
  );
}

function RestBar({ rest, onChange }: { rest: Rest; onChange: (rest: Rest | null) => void }) {
  const s = useStyles(make);
  const { c } = useTheme();
  const now = useNow();
  const left = (rest.endsAt - now) / 1000;
  const over = left <= 0;
  useEffect(() => {
    if (!over) return;
    buzz('done');
    const timer = setTimeout(() => onChange(null), 4000);
    return () => clearTimeout(timer);
  }, [over, onChange]);
  return (
    <Footer>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}>
        <View style={{ flex: 1 }} accessibilityLiveRegion="polite">
          <T kind="label" muted>
            {over ? 'Rest done' : 'Rest'}
          </T>
          <T
            kind="big"
            color={over ? c.goldText : c.text}
            style={{ fontVariant: ['tabular-nums'] }}
          >
            {over ? 'Next set' : clock(Math.ceil(left))}
          </T>
        </View>
        {over ? null : (
          <Button
            title="+15 s"
            kind="line"
            small
            onPress={() => onChange({ endsAt: rest.endsAt + 15000, total: rest.total + 15 })}
          />
        )}
        <Button title={over ? 'OK' : 'Skip'} small onPress={() => onChange(null)} />
      </View>
      <View style={[s.track, { marginHorizontal: 0, backgroundColor: c.inset }]}>
        <View style={[s.bar, { width: `${Math.max(0, Math.min(1, left / rest.total)) * 100}%` }]} />
      </View>
      <RestAlertOffer rest={rest} />
    </Footer>
  );
}

const make = (c: Colors) => ({
  head: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  } as ViewStyle,
  track: {
    height: 6,
    borderRadius: 3,
    overflow: 'hidden',
    backgroundColor: blend(c.text, c.bg, 0.16),
  } as ViewStyle,
  bar: { height: 6, borderRadius: 3, backgroundColor: c.gold } as ViewStyle,
  offline: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    paddingTop: 2,
  } as ViewStyle,
  fold: { flexDirection: 'row', alignItems: 'center', gap: 12, minHeight: 46 } as ViewStyle,
  warm: { borderTopWidth: 1, borderTopColor: c.border } as ViewStyle,
  item: {
    padding: 12,
    paddingLeft: 14,
    overflow: 'hidden',
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: c.border,
    backgroundColor: c.surface,
  } as ViewStyle,
  edge: { position: 'absolute', left: 0, top: 0, bottom: 0, width: 4 } as ViewStyle,
  place: {
    position: 'absolute',
    left: 3,
    bottom: 3,
    minWidth: 19,
    height: 19,
    borderRadius: 10,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: 'rgba(20,20,19,.72)',
  } as ViewStyle,
  extras: {
    flexDirection: 'row',
    alignItems: 'baseline',
    gap: 10,
    paddingTop: 10,
    paddingBottom: 10,
  } as ViewStyle,
  itemHead: { flexDirection: 'row', alignItems: 'center', gap: 12 } as ViewStyle,
  tools: { flexDirection: 'row', marginHorizontal: -8 } as ViewStyle,
  tool: { paddingHorizontal: 9 } as ViewStyle,
  option: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    padding: 8,
    paddingRight: 14,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: c.border,
  } as ViewStyle,
  set: { flexDirection: 'row', alignItems: 'center', gap: 8 } as ViewStyle,
  box: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    minHeight: 50,
    paddingRight: 12,
    borderRadius: radius.sm,
    borderWidth: 1,
    borderColor: c.borderStrong,
    backgroundColor: c.bg,
  } as ViewStyle,
  number: {
    flex: 1,
    minWidth: 0,
    minHeight: 48,
    paddingLeft: 14,
    color: c.text,
    fontFamily: font.bold,
    fontSize: 18,
  } as TextStyle,
  tick: {
    width: 50,
    height: 50,
    borderRadius: radius.sm,
    borderWidth: 1.5,
    borderColor: c.borderStrong,
    alignItems: 'center',
    justifyContent: 'center',
  } as ViewStyle,
});
