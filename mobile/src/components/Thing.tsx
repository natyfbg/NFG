/* A favorite, or something they built: as a row with its picture, or as a card on a line that
   slides. */
import { useRouter } from 'expo-router';
import { ReactNode } from 'react';
import { Alert, Pressable, View, ViewStyle } from 'react-native';

import { Colors, radius, useStyles, useTheme, wash } from '@/lib/theme';
import type { Thing } from '@/lib/things';
import type { ProgramCard } from '@/lib/types';

import { SplitFigure } from './BodyFigure';
import { ExercisePicture } from './ExerciseCard';
import { Icon } from './Icon';
import { Drawn } from './Poster';
import { useStart } from './StartWorkout';
import { T } from './ui';
import { WeekStrip } from './WeekStrip';

const Weeks = (props: {
  days: NonNullable<ProgramCard['week']>;
  width: number;
  small?: boolean;
}) => (
  <View style={{ width: props.width, gap: props.small ? 4 : 5 }}>
    {[0, 1, 2].map((n) => (
      <WeekStrip key={n} days={props.days} height={props.small ? 7 : 9} gap={props.small ? 2 : 3} />
    ))}
  </View>
);

function Picture({ of, width, height }: { of: Thing; width: number; height: number }) {
  if (of.exercise && width === height) {
    return <ExercisePicture square x={of.exercise} width={width} />;
  }
  if (of.week) return <Weeks small days={of.week} width={42} />;
  if (of.number !== undefined) {
    const big = width > 80;
    return (
      <View style={{ alignItems: 'center' }}>
        <T
          kind="big"
          style={big ? { fontSize: 36, lineHeight: 38 } : { fontSize: 19, lineHeight: 20 }}
        >
          {of.number}
        </T>
        <T
          kind="label"
          maxFontSizeMultiplier={1}
          style={{ fontSize: big ? 12 : 9, lineHeight: big ? 15 : 11 }}
        >
          g protein
        </T>
      </View>
    );
  }
  const path = of.picture || of.exercise?.art;
  if (path) return <Drawn path={path} width={width} height={height} />;
  const size = Math.round(Math.min(width, height) * 0.92);
  return (
    <View style={{ marginBottom: size - height }}>
      <SplitFigure split={of.drawing || 'full-body'} color={of.color} size={size} />
    </View>
  );
}

/** One line of a list: its picture, its name; at the right Start, and what comes after. */
export function ThingRow(props: {
  of: Thing;
  first?: boolean;
  /** Fetch the workout now, so Start works without signal. */
  ahead?: boolean;
  children?: ReactNode;
}) {
  const { of, first, ahead, children } = props;
  const s = useStyles(make);
  const theme = useTheme();
  const router = useRouter();
  return (
    <View style={[s.row, first && { borderTopWidth: 0 }]}>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={`${of.title}, ${of.text}`}
        onPress={() => router.push(of.to)}
        style={({ pressed }) => [s.main, pressed && { opacity: 0.7 }]}
      >
        <View style={[s.picture, { backgroundColor: wash(of.color || theme.c.gold, theme) }]}>
          <Picture of={of} width={58} height={58} />
        </View>
        <View style={{ flex: 1, gap: 2 }}>
          <T kind="strong" numberOfLines={2}>
            {of.title}
          </T>
          <T kind="small" muted numberOfLines={2}>
            {of.text}
          </T>
        </View>
      </Pressable>
      {of.start ? <Go start={of.start} title={of.title} ahead={ahead} /> : null}
      {children ??
        (of.start ? null : <Icon name="chevron-right" size={14} color={theme.c.muted} />)}
    </View>
  );
}

/** Start, as the round button of a row. */
function Go(props: { start: NonNullable<Thing['start']>; title: string; ahead?: boolean }) {
  const s = useStyles(make);
  const { c } = useTheme();
  const { start, title, ahead = false } = props;
  const { here, busy, press, ask } = useStart({
    ...start,
    ahead,
    onError: (error) => Alert.alert('That didn’t start', error.message),
  });
  return (
    <>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={`${here ? 'Resume' : 'Start'} ${title}`}
        disabled={busy}
        hitSlop={4}
        onPress={press}
        style={({ pressed }) => [s.go, (pressed || busy) && { opacity: 0.6 }]}
      >
        <Icon name="play-fill" size={21} color={c.onGold} />
      </Pressable>
      {ask}
    </>
  );
}

/** On Home's line of favorites. */
export function ThingCard({ of }: { of: Thing }) {
  const s = useStyles(make);
  const theme = useTheme();
  const router = useRouter();
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={`${of.title}, ${of.text}`}
      onPress={() => router.push(of.to)}
      style={({ pressed }) => [{ width: 138 }, pressed && { opacity: 0.8 }]}
    >
      <View style={[s.tile, { backgroundColor: wash(of.color || theme.c.gold, theme) }]}>
        <Picture of={of} width={126} height={118} />
      </View>
      <T kind="strong" numberOfLines={2}>
        {of.title}
      </T>
      <T kind="small" muted numberOfLines={2}>
        {of.text}
      </T>
    </Pressable>
  );
}

/** Train → Your Own: a workout's first exercise, or a program's weeks. */
export function OwnTile({ of }: { of: Thing }) {
  const s = useStyles(make);
  const theme = useTheme();
  const router = useRouter();
  const about = of.week && !of.going ? `Program · ${of.text}` : of.text;
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={`${of.title}, ${about}`}
      onPress={() => router.push(of.to)}
      style={({ pressed }) => [
        s.own,
        { backgroundColor: wash(of.color || theme.c.gold, theme) },
        pressed && { opacity: 0.85 },
      ]}
    >
      {of.week ? (
        <View style={{ marginBottom: 'auto', paddingTop: 4 }}>
          <Weeks days={of.week} width={118} />
        </View>
      ) : of.picture ? (
        <Drawn path={of.picture} width={92} height={92} style={s.corner} />
      ) : null}
      <T kind="big" numberOfLines={2} style={{ fontSize: 18, lineHeight: 20 }}>
        {of.title}
      </T>
      <T kind="label" muted numberOfLines={1} style={{ fontSize: 12.5, paddingTop: 2 }}>
        {about}
      </T>
    </Pressable>
  );
}

const make = (c: Colors) => ({
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    paddingRight: 10,
    borderTopWidth: 1,
    borderTopColor: c.border,
  } as ViewStyle,
  main: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    paddingVertical: 9,
    paddingLeft: 10,
  } as ViewStyle,
  picture: {
    width: 58,
    height: 58,
    alignItems: 'center',
    justifyContent: 'center',
    borderRadius: radius.sm,
    overflow: 'hidden',
  } as ViewStyle,
  go: {
    width: 42,
    height: 42,
    borderRadius: 21,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: c.gold,
  } as ViewStyle,
  tile: {
    height: 128,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: 8,
    borderRadius: 20,
    overflow: 'hidden',
  } as ViewStyle,
  own: {
    width: 172,
    height: 152,
    justifyContent: 'flex-end',
    padding: 13,
    borderRadius: 20,
    overflow: 'hidden',
  } as ViewStyle,
  corner: { position: 'absolute', top: 4, right: 4 } as ViewStyle,
});
