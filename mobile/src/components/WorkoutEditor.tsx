import { usePreventRemove, useRouter } from 'expo-router';
import { useState } from 'react';
import { Pressable, View, ViewStyle } from 'react-native';

import { useNewName } from '@/lib/coach';
import { spaced } from '@/lib/format';
import { MAX_EXERCISES } from '@/lib/outbox';
import { useDeleteWorkout, useSaved, useSaveWorkout } from '@/lib/saved';
import { Colors, radius, useStyles, useTheme } from '@/lib/theme';
import type { SavedItem, SavedWorkout } from '@/lib/types';

import { ExercisePicker } from './ExercisePicker';
import { ItemPicture } from './ExerciseRow';
import { Hold, Sortable } from './Sortable';
import { Button, Chip, Field, Footer, IconButton, Page, Sheet, T, Title } from './ui';

const MOST_SETS = 12;
let fresh = 0;

/** Building a workout: its name, what's in it and in which order, and how much of each.
    Nothing changes until Save. */
export function WorkoutEditor(props: { workout?: SavedWorkout; onDone: (id: string) => void }) {
  const { workout, onDone } = props;
  const s = useStyles(make);
  const { c } = useTheme();
  const router = useRouter();
  const rests = useSaved().data?.rest_options ?? [];
  const save = useSaveWorkout();
  const remove = useDeleteWorkout();
  const surprise = useNewName();
  // Null until it's changed here: what isn't touched follows the server's copy.
  const [name, setName] = useState<string | null>(null);
  const [list, setList] = useState<SavedItem[] | null>(null);
  const title = name ?? workout?.title ?? '';
  const items = list ?? workout?.items ?? [];
  const setItems = (next: (old: SavedItem[]) => SavedItem[]) =>
    setList((old) => next(old ?? workout?.items ?? []));
  const [picking, setPicking] = useState(false);
  const [open, setOpen] = useState<string | null>(null);
  const [asking, setAsking] = useState<'leave' | 'delete' | null>(null);
  const [leave, setLeave] = useState<(() => void) | null>(null);

  const changed = name !== null || list !== null;
  const allow = usePreventRemove(changed && !leave, ({ repeat }) => {
    setAsking('leave');
    setLeave(() => repeat);
  });

  const item = items.find((x) => x.key === open);
  const change = (key: string, next: Partial<SavedItem>) =>
    setItems((old) => old.map((x) => (x.key === key ? { ...x, ...next } : x)));
  const move = (index: number, step: number) =>
    setItems((old) => {
      const next = [...old];
      [next[index], next[index + step]] = [next[index + step], next[index]];
      return next;
    });

  const done = () =>
    save.mutate(
      {
        id: workout?.id,
        title,
        items: items.map(({ key, slug, sets, reps, rest }) => ({ key, slug, sets, reps, rest })),
      },
      {
        onSuccess: (made) => {
          allow();
          onDone(made.id);
        },
      },
    );

  return (
    <>
      <Page
        footer={
          <Footer>
            {save.error ? (
              <T kind="small" color={c.danger}>
                {save.error.message}
              </T>
            ) : null}
            <Button
              title="Save"
              busy={save.isPending}
              disabled={!changed && !workout}
              onPress={() => (changed ? done() : onDone(workout?.id ?? ''))}
            />
          </Footer>
        }
        top={<Title>{workout ? 'Edit workout' : 'New workout'}</Title>}
      >
        <View style={{ gap: 8 }}>
          <Field
            label="Name"
            value={title}
            onChangeText={setName}
            maxLength={60}
            placeholder="Leg day"
            selectTextOnFocus={title === 'New workout'}
            autoCapitalize="sentences"
            error={surprise.error?.message}
          />
          <View style={{ alignSelf: 'flex-start' }}>
            <Button
              title="Surprise me"
              label="Surprise me with a name"
              icon="shuffle"
              kind="line"
              small
              busy={surprise.isPending}
              onPress={() =>
                surprise.mutate(undefined, { onSuccess: (made) => setName(made.name) })
              }
            />
          </View>
        </View>
        {items.length ? (
          <View style={{ gap: 8 }}>
            <Sortable
              ids={items.map((x) => x.key)}
              gap={8}
              onSort={(keys) =>
                setItems((old) => keys.map((key) => old.find((x) => x.key === key)!))
              }
            >
              {(key, i) => {
                const x = items[i];
                return (
                  <View key={key} style={s.row}>
                    <Hold style={{ flex: 1 }}>
                      <Pressable
                        accessibilityRole="button"
                        accessibilityLabel={`${x.name}: sets, reps and rest`}
                        onPress={() => setOpen(x.key)}
                        style={({ pressed }) => [s.main, pressed && { opacity: 0.7 }]}
                      >
                        <ItemPicture item={x} color={c.muted} size={52} />
                        <View style={{ flex: 1, gap: 2 }}>
                          <T kind="strong" numberOfLines={2}>
                            {x.name}
                          </T>
                          <T kind="small" muted>
                            {[
                              x.reps ? `${x.sets} × ${x.reps}` : `${x.sets} sets`,
                              x.rest ? `rest ${spaced(x.rest)}` : '',
                            ]
                              .filter(Boolean)
                              .join(' · ')}
                          </T>
                        </View>
                      </Pressable>
                    </Hold>
                    <View>
                      <View style={{ transform: [{ rotate: '180deg' }], opacity: i ? 1 : 0.25 }}>
                        <IconButton
                          icon="chevron-down"
                          label={`Move ${x.name} up`}
                          size={16}
                          color={c.muted}
                          onPress={() => i && move(i, -1)}
                        />
                      </View>
                      <View style={{ opacity: i < items.length - 1 ? 1 : 0.25 }}>
                        <IconButton
                          icon="chevron-down"
                          label={`Move ${x.name} down`}
                          size={16}
                          color={c.muted}
                          onPress={() => i < items.length - 1 && move(i, 1)}
                        />
                      </View>
                    </View>
                  </View>
                );
              }}
            </Sortable>
            <T kind="small" muted>
              Tap an exercise to change its sets, reps and rest, or take it out. Hold it to move it
              up or down.
            </T>
          </View>
        ) : null}
        {items.length < MAX_EXERCISES ? (
          <Button
            title="Add exercises"
            icon="plus-lg"
            kind="line"
            onPress={() => setPicking(true)}
          />
        ) : null}
        {workout ? (
          <Button
            title="Delete this workout"
            icon="trash3"
            kind="quiet"
            onPress={() => setAsking('delete')}
          />
        ) : null}
      </Page>

      <ExercisePicker
        open={picking}
        onClose={() => setPicking(false)}
        title="Add exercises"
        here={items.map((x) => x.slug)}
        onPick={(picks) => {
          const more = picks.map(({ slug, name, group, kind, works, sets, reps, rest }) => ({
            key: `new${++fresh}`,
            ...{ slug, name, group, kind, works, sets, reps, rest },
          }));
          setItems((old) => [...old, ...more].slice(0, MAX_EXERCISES));
          setPicking(false);
        }}
      />

      <Sheet open={!!item} onClose={() => setOpen(null)} title={item?.name ?? ''}>
        {item ? (
          <View style={{ gap: 16 }}>
            <View style={{ flexDirection: 'row', alignItems: 'center' }}>
              <T kind="label" style={{ flex: 1 }}>
                Sets
              </T>
              <Step
                value={item.sets}
                onChange={(sets) => change(item.key, { sets })}
                most={MOST_SETS}
              />
            </View>
            <Field
              label={item.kind === 'seconds' || item.kind === 'minutes' ? 'Time' : 'Reps'}
              value={item.reps}
              onChangeText={(reps) => change(item.key, { reps })}
              maxLength={24}
              placeholder={item.kind === 'seconds' ? '30–45 s' : '8–12'}
            />
            <View style={{ gap: 8 }}>
              <T kind="label">Rest between sets</T>
              <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
                {[...new Set([...rests, item.rest])].map((r) => (
                  <Chip
                    key={r}
                    label={r || 'None'}
                    on={r === item.rest}
                    onPress={() => change(item.key, { rest: r })}
                  />
                ))}
              </View>
            </View>
            <View style={{ gap: 8, paddingTop: 4 }}>
              <Button title="Done" onPress={() => setOpen(null)} />
              <Button
                title="Take it out of this workout"
                kind="quiet"
                onPress={() => {
                  setItems((old) => old.filter((x) => x.key !== item.key));
                  setOpen(null);
                }}
              />
            </View>
          </View>
        ) : null}
      </Sheet>

      <Sheet
        open={!!asking}
        onClose={() => {
          setAsking(null);
          setLeave(null);
        }}
        title={asking === 'delete' ? 'Delete this workout?' : 'Leave without saving?'}
      >
        <T muted>
          {asking === 'delete'
            ? 'Your history keeps the times you did it.'
            : 'The changes you made here will be lost.'}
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
              workout &&
              remove.mutate(workout.id, {
                onSuccess: () => {
                  allow();
                  router.dismissTo('/mine');
                },
              })
            }
          />
        ) : (
          <Button title="Leave" kind="danger" onPress={() => leave?.()} />
        )}
        <Button
          title={asking === 'delete' ? 'Keep it' : 'Keep editing'}
          kind="line"
          onPress={() => {
            setAsking(null);
            setLeave(null);
          }}
        />
      </Sheet>
    </>
  );
}

function Step(props: { value: number; most: number; onChange: (value: number) => void }) {
  const s = useStyles(make);
  const { value, most, onChange } = props;
  return (
    <View style={s.step}>
      <IconButton
        icon="dash-lg"
        label="One set fewer"
        size={15}
        onPress={() => onChange(Math.max(1, value - 1))}
      />
      <T
        kind="heading"
        accessibilityLiveRegion="polite"
        style={{ minWidth: 34, textAlign: 'center' }}
      >
        {value}
      </T>
      <IconButton
        icon="plus-lg"
        label="One more set"
        size={15}
        onPress={() => onChange(Math.min(most, value + 1))}
      />
    </View>
  );
}

const make = (c: Colors) => ({
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    paddingLeft: 10,
    paddingRight: 4,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: c.border,
    backgroundColor: c.surface,
  } as ViewStyle,
  main: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    paddingVertical: 12,
  } as ViewStyle,
  step: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 2,
    padding: 3,
    borderRadius: radius.sm,
    borderWidth: 1,
    borderColor: c.borderStrong,
  } as ViewStyle,
});
