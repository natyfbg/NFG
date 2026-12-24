import { useRouter } from 'expo-router';
import { useState } from 'react';
import { Pressable, View, ViewStyle } from 'react-native';

import type { IconName } from '@/art/icons';
import { usePrefs } from '@/lib/prefs';
import { useCatalog, useSaved, useSaveWorkout } from '@/lib/saved';
import { Colors, radius, useStyles, useTheme } from '@/lib/theme';
import { useWorkout } from '@/lib/workout';

import { Icon } from './Icon';
import { Button, Sheet, T } from './ui';

/** "Add to workout" on an exercise's page: the one in progress, one of theirs, or a new one. */
export function AddToWorkout({ slug, name }: { slug: string; name: string }) {
  const s = useStyles(make);
  const { c } = useTheme();
  const router = useRouter();
  const { level } = usePrefs();
  const live = useWorkout();
  const { data } = useSaved();
  const save = useSaveWorkout();
  const [open, setOpen] = useState(false);
  const [added, setAdded] = useState<string[]>([]);
  const entry = useCatalog(open).data?.items.find((x) => x.slug === slug);
  if (!data) return null;

  const row = (id: string, title: string, text: string, icon: IconName, go: () => void) => {
    const done = added.includes(id);
    return (
      <Pressable
        key={id}
        accessibilityRole="button"
        disabled={done || save.isPending}
        onPress={go}
        style={({ pressed }) => [s.row, pressed && { opacity: 0.6 }]}
      >
        <View style={[s.icon, done && { backgroundColor: c.successSoft }]}>
          <Icon name={done ? 'check-lg' : icon} size={17} color={done ? c.success : c.text} />
        </View>
        <View style={{ flex: 1 }}>
          <T kind="strong" numberOfLines={2}>
            {title}
          </T>
          <T kind="small" muted>
            {done ? 'Added' : text}
          </T>
        </View>
      </Pressable>
    );
  };

  const { workout } = live;
  return (
    <>
      <Button
        title="Add to workout"
        icon="plus-lg"
        kind="line"
        small
        style={{ alignSelf: 'flex-start' }}
        onPress={() => {
          setAdded([]);
          setOpen(true);
        }}
      />
      <Sheet open={open} onClose={() => setOpen(false)} title={`Add ${name}`}>
        {save.error ? (
          <T kind="small" color={c.danger}>
            {save.error.message}
          </T>
        ) : null}
        <View style={{ gap: 6 }}>
          {workout && entry
            ? row('now', workout.title, 'The workout you’re doing', 'play-fill', () => {
                live.add([entry], level);
                setAdded((old) => [...old, 'now']);
              })
            : null}
          {data.workouts.map((w) =>
            row(
              w.id,
              w.title,
              `${w.items.length} ${w.items.length === 1 ? 'exercise' : 'exercises'}`,
              'journal-check',
              () =>
                save.mutate(
                  { id: w.id, add: [slug] },
                  { onSuccess: () => setAdded((old) => [...old, w.id]) },
                ),
            ),
          )}
          {row('new', 'New workout', 'Start one of your own with this', 'plus-lg', () =>
            save.mutate(
              { items: [{ slug }] },
              {
                onSuccess: (made) => {
                  setOpen(false);
                  router.push({ pathname: '/mine/[id]', params: { id: made.id, edit: '1' } });
                },
              },
            ),
          )}
        </View>
      </Sheet>
    </>
  );
}

const make = (c: Colors) => ({
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    padding: 10,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: c.border,
  } as ViewStyle,
  icon: {
    width: 40,
    height: 40,
    borderRadius: 20,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: c.inset,
  } as ViewStyle,
});
