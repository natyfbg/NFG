import { useRouter } from 'expo-router';
import { ReactNode } from 'react';
import { Pressable, View, ViewStyle } from 'react-native';

import { Colors, radius, useStyles } from '@/lib/theme';
import type { PlanItem } from '@/lib/types';

import { Thumb } from './BodyFigure';
import { T } from './ui';

type Props = {
  item: Pick<PlanItem, 'slug' | 'name' | 'group' | 'works' | 'sets' | 'reps'> & { note?: string };
  /** For its drawing, when the exercise has no group of its own. */
  color: string;
  /** After the sets and reps. */
  extra?: string;
  /** A button at the end of the row. */
  children?: ReactNode;
};

/** An exercise in a workout that hasn't started: what it is, how much; tap for how to do it. */
export function ExerciseRow({ item, color, extra, children }: Props) {
  const s = useStyles(make);
  const router = useRouter();
  const amount = item.sets > 1 ? `${item.sets} × ${item.reps || 'reps'}` : item.reps || '1 set';
  return (
    <View style={s.row}>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={`${item.name}, how to do it`}
        disabled={!item.slug}
        onPress={() => router.push({ pathname: '/exercise/[slug]', params: { slug: item.slug } })}
        style={({ pressed }) => [s.main, pressed && { opacity: 0.7 }]}
      >
        <Thumb works={item.works} color={item.group?.color ?? color} />
        <View style={{ flex: 1, gap: 2 }}>
          <T kind="strong" numberOfLines={2}>
            {item.name}
          </T>
          <T kind="small" muted>
            {[amount, extra].filter(Boolean).join(' · ')}
          </T>
          {item.note ? (
            <T kind="small" muted numberOfLines={2}>
              {item.note}
            </T>
          ) : null}
        </View>
      </Pressable>
      {children}
    </View>
  );
}

const make = (c: Colors) => ({
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    paddingLeft: 10,
    paddingRight: 8,
    paddingVertical: 10,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: c.border,
    backgroundColor: c.surface,
  } as ViewStyle,
  main: { flex: 1, flexDirection: 'row', alignItems: 'center', gap: 12 } as ViewStyle,
});
