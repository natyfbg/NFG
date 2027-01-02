import { useRouter } from 'expo-router';
import { ReactNode } from 'react';
import { Pressable, View, ViewStyle } from 'react-native';

import { GROUPS } from '@/art/mixer';
import { spaced } from '@/lib/format';
import { Colors, legible, on, radius, tint, useStyles, useTheme } from '@/lib/theme';
import type { PlanItem } from '@/lib/types';

import { Thumb } from './BodyFigure';
import { ExercisePicture } from './ExerciseCard';
import { T } from './ui';

type Props = {
  /** One with no `slug` has no page to open. */
  item: Pick<PlanItem, 'slug' | 'name' | 'group' | 'works' | 'reps'> & {
    sets: number | string;
    rest?: string;
    art?: string;
    note?: string;
  };
  /** Its place in the workout (none: it isn't in it), and whether it's the first of its list. */
  n?: number;
  first?: boolean;
  /** The workout's own: for the number, and the drawing of one with no group. */
  color: string;
  /** After the sets and reps, instead of the rest. */
  extra?: string;
  /** Muscle groups it was picked for: the main ones, and the ones it also works. */
  hits?: { main: string[]; also: string[] };
  /** A button at the end of the row. */
  children?: ReactNode;
};

/** A workout that hasn't started, as the website lists it: one card, a line per exercise. */
export function Rows({ children }: { children: ReactNode }) {
  const s = useStyles(make);
  return <View style={s.rows}>{children}</View>;
}

/** An exercise in it: what it is, how much; tap for how to do it. */
export function ExerciseRow({ item, n, first, color, extra, hits, children }: Props) {
  const s = useStyles(make);
  const theme = useTheme();
  const router = useRouter();
  const amount =
    Number(item.sets) !== 1 ? `${item.sets} × ${item.reps || 'reps'}` : item.reps || '1 set';
  return (
    <View style={s.row}>
      {first ? null : <View style={s.line} />}
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={`${item.name}, how to do it`}
        disabled={!item.slug}
        onPress={() => router.push({ pathname: '/exercise/[slug]', params: { slug: item.slug } })}
        style={({ pressed }) => [s.main, pressed && { opacity: 0.7 }]}
      >
        <T
          kind="strong"
          color={color.startsWith('#') ? legible(color, theme) : undefined}
          style={{ width: 22, textAlign: 'center' }}
        >
          {n ?? '·'}
        </T>
        <ItemPicture item={item} color={color} size={52} />
        <View style={{ flex: 1, gap: 2 }}>
          <T kind="strong" numberOfLines={2}>
            {item.name}
          </T>
          <T kind="small" muted>
            <T kind="label">{amount}</T>
            {(extra ?? (item.rest ? `rest ${spaced(item.rest)}` : '')) && '   '}
            {extra ?? (item.rest ? `rest ${spaced(item.rest)}` : '')}
          </T>
          {item.note ? (
            <T kind="note" muted numberOfLines={3}>
              {item.note}
            </T>
          ) : null}
          {hits ? (
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 5, paddingTop: 3 }}>
              {[...hits.main, ...hits.also].map((key, i) => (
                <Hit key={key} group={key} main={i < hits.main.length} />
              ))}
            </View>
          ) : null}
        </View>
      </Pressable>
      {children}
    </View>
  );
}

/** Someone doing it where the server sends that (a saved workout, the coach's), else its
    muscles. */
export function ItemPicture(props: {
  item: Pick<PlanItem, 'slug' | 'name' | 'group' | 'works'> & { art?: string };
  color: string;
  size: number;
}) {
  const { item, color, size } = props;
  if (item.art) return <ExercisePicture square x={{ ...item, equipment: '' }} width={size} />;
  return <Thumb works={item.works} color={item.group?.color ?? color} size={size} />;
}

/** A picked muscle this one trains: filled when it's what it's for. */
function Hit({ group, main }: { group: string; main: boolean }) {
  const { c, dark } = useTheme();
  const found = GROUPS.find((g) => g.key === group);
  if (!found) return null;
  return (
    <View
      style={{
        ...{ paddingHorizontal: 9, paddingVertical: 2, borderRadius: radius.pill },
        borderWidth: 1,
        borderColor: main ? found.color : tint(found.color, dark),
        backgroundColor: main ? found.color : 'transparent',
      }}
    >
      <T kind="note" color={main ? on(found.color) : c.text}>
        {found.label}
      </T>
    </View>
  );
}

const make = (c: Colors) => ({
  rows: {
    borderRadius: radius.lg,
    borderWidth: 1,
    borderColor: c.border,
    backgroundColor: c.surface,
    overflow: 'hidden',
  } as ViewStyle,
  row: { flexDirection: 'row', alignItems: 'center', gap: 4, paddingRight: 8 } as ViewStyle,
  // Under the names, clear of the pictures.
  line: {
    position: 'absolute',
    top: 0,
    left: 104,
    right: 0,
    height: 1,
    backgroundColor: c.border,
  } as ViewStyle,
  main: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    paddingLeft: 8,
    paddingVertical: 10,
  } as ViewStyle,
});
