/* The big colored cards: a program with its week, one of the coach's workouts. */
import { Image } from 'expo-image';
import { useRouter } from 'expo-router';
import { Pressable, useWindowDimensions, View, ViewStyle } from 'react-native';

import { SITE } from '@/lib/api';
import { Colors, useStyles, useTheme, wash } from '@/lib/theme';
import type { CoachCard as Coached, ProgramCard } from '@/lib/types';

import { Icon } from './Icon';
import { T } from './ui';
import { WeekStrip } from './WeekStrip';

/** Someone doing the exercise, on the card's own color. */
export function Drawn(props: { path: string; width: number; height: number; style?: ViewStyle }) {
  const { dark } = useTheme();
  const { path, width, height, style } = props;
  // The flat figures from before follow the theme; the sketches have their own colors.
  const flat = dark && path.includes('.svg');
  return (
    <View pointerEvents="none" style={[style, flat && { filter: 'brightness(1.28)' }]}>
      <Image
        source={SITE + path}
        contentFit="contain"
        cachePolicy="memory-disk"
        style={{ width, height }}
      />
    </View>
  );
}

export function Pill({ label, gold }: { label: string; gold?: boolean }) {
  const { c } = useTheme();
  const s = useStyles(make);
  return (
    <View style={[s.pill, gold && { backgroundColor: c.gold }]}>
      <T kind="label" color={gold ? c.onGold : c.text} style={{ fontSize: 12.5 }}>
        {label}
      </T>
    </View>
  );
}

/** A program: how long, what for, the days it trains, what kind it is and the facts; how far
    along for someone in it.
    `row`: on a line that slides. */
export function ProgramPoster({ p, row }: { p: ProgramCard; row?: boolean }) {
  const s = useStyles(make);
  const theme = useTheme();
  const router = useRouter();
  const wide = Math.min(useWindowDimensions().width * 0.84, 320);
  const { progress } = p;
  const facts = p.facts ?? [p.session_minutes ? `About ${p.session_minutes} min` : ''];
  const { tags = [], week = [] } = p;
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={[
        p.title,
        p.weeks ? `${p.weeks} weeks` : '',
        progress ? progress.status : p.goal,
        ...tags,
        ...facts,
      ]
        .filter(Boolean)
        .join(', ')}
      onPress={() => router.push({ pathname: '/program/[slug]', params: { slug: p.slug } })}
      style={({ pressed }) => [
        s.poster,
        { backgroundColor: wash(p.accent || theme.c.gold, theme) },
        row ? { width: wide } : { flexGrow: 1 },
        pressed && { opacity: 0.85 },
      ]}
    >
      {p.picture ? <Drawn path={p.picture} width={128} height={148} style={s.corner} /> : null}
      <View style={{ paddingRight: p.picture ? 118 : 0, alignItems: 'flex-start' }}>
        <View style={s.pills}>
          {p.weeks ? <Pill label={`${p.weeks} weeks`} /> : null}
          {row && p.for_you ? <Pill gold label="For your goal" /> : null}
        </View>
        <T kind="big" style={{ fontSize: 24, lineHeight: 26 }}>
          {p.title}
        </T>
        <T kind="label" muted style={{ paddingTop: 5 }}>
          {progress ? (progress.finished ? 'Finished' : progress.status) : p.goal}
        </T>
      </View>
      <View style={{ gap: 10 }}>
        {week.length && !progress ? <WeekStrip days={week} /> : null}
        {tags.length && !progress ? (
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
            {tags.map((tag, i) => (
              <View key={tag} style={[s.kind, !i && { backgroundColor: theme.c.ink }]}>
                <T
                  kind="label"
                  color={i ? theme.c.text : theme.c.onInk}
                  style={{ fontSize: 12.5, lineHeight: 16 }}
                >
                  {tag}
                </T>
              </View>
            ))}
          </View>
        ) : null}
        {progress ? (
          <View style={s.bar}>
            <View style={[s.fill, { width: `${progress.percent}%` }]} />
          </View>
        ) : null}
        {progress ? (
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}>
            <T kind="label">{progress.finished ? 'Review plan' : 'Continue'}</T>
            <Icon name="arrow-right" size={13} color={theme.c.text} />
          </View>
        ) : (
          <T kind="label">{facts.filter(Boolean).join(' · ')}</T>
        )}
      </View>
    </Pressable>
  );
}

/** One of the coach's workouts. `short`: two beside each other. */
export function CoachPoster(props: { w: Coached; width: number; short?: boolean }) {
  const { w, width, short } = props;
  const s = useStyles(make);
  const theme = useTheme();
  const router = useRouter();
  const size = `${w.count} ${w.count === 1 ? 'exercise' : 'exercises'}`;
  const about = [
    w.new || short ? w.day : '',
    short ? '' : size,
    w.minutes ? `${w.minutes} min` : '',
  ];
  const tall = short ? 250 : 292;
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={`${w.title}: ${w.day}, ${size}, about ${w.minutes} minutes`}
      onPress={() => router.push({ pathname: '/coach/[slug]', params: { slug: w.slug } })}
      style={({ pressed }) => [
        s.workout,
        { width, height: tall, backgroundColor: wash(w.color, theme) },
        pressed && { opacity: 0.85 },
      ]}
    >
      <Pill label={w.new ? 'New' : w.day} gold={w.new} />
      <View style={{ flex: 1, alignSelf: 'stretch', alignItems: 'center', marginTop: -20 }}>
        {w.picture ? <Drawn path={w.picture} width={width - 34} height={tall - 104} /> : null}
      </View>
      <T kind="big" numberOfLines={2} style={short ? small : big}>
        {w.title}
      </T>
      <T kind="label" muted style={{ paddingTop: 4 }}>
        {about.filter(Boolean).join(' · ')}
      </T>
    </Pressable>
  );
}

const big = { fontSize: 23, lineHeight: 26 };
const small = { fontSize: 19, lineHeight: 22 };

const make = (c: Colors) => ({
  poster: {
    minHeight: 226,
    justifyContent: 'space-between',
    gap: 14,
    padding: 16,
    borderRadius: 22,
    overflow: 'hidden',
  } as ViewStyle,
  workout: { padding: 15, borderRadius: 22, overflow: 'hidden' } as ViewStyle,
  corner: { position: 'absolute', right: 6, top: 6 } as ViewStyle,
  pills: { flexDirection: 'row', flexWrap: 'wrap', gap: 6, paddingBottom: 9 } as ViewStyle,
  pill: {
    alignSelf: 'flex-start',
    justifyContent: 'center',
    minHeight: 26,
    paddingHorizontal: 11,
    borderRadius: 99,
    backgroundColor: c.surface,
  } as ViewStyle,
  kind: {
    paddingHorizontal: 11,
    paddingVertical: 5,
    borderRadius: 99,
    backgroundColor: `${c.surface}c8`,
  } as ViewStyle,
  bar: {
    height: 6,
    borderRadius: 3,
    backgroundColor: `${c.text}24`,
    overflow: 'hidden',
  } as ViewStyle,
  fill: { height: 6, borderRadius: 3, backgroundColor: c.text } as ViewStyle,
});
