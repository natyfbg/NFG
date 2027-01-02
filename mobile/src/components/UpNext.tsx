import { useRouter } from 'expo-router';
import { Pressable, useWindowDimensions, View, ViewStyle } from 'react-native';

import { UpNext as Next, weekOf } from '@/lib/next';
import { blend, topColor, useTheme } from '@/lib/theme';

import { SplitFigure } from './BodyFigure';
import { Icon } from './Icon';
import { useStart } from './StartWorkout';
import { Button, T } from './ui';

/** First on Home for someone who trains here: what's next, Start, and the week. It has no card:
    Home's colored top is about it. */
export function UpNext({ next, days, today }: { next: Next; days: string[]; today: string }) {
  const theme = useTheme();
  const { c } = theme;
  const router = useRouter();
  const narrow = useWindowDimensions().width < 360;
  const { here, busy, error, press, ask } = useStart(next);
  const { from } = next;
  const see = () => {
    if (from.from === 'program')
      router.push({
        pathname: '/program/[slug]/day',
        params: {
          slug: from.hub,
          week: String(from.week),
          day: from.day,
          level: from.level,
          env: from.env,
        },
      });
    else if (from.from === 'session')
      router.push({ pathname: '/session/[key]', params: { key: from.p } });
  };
  const week = weekOf(days, today);
  const line = blend(c.text, topColor(next.color, theme), theme.dark ? 0.2 : 0.16);
  const trained = week.filter((d) => d.done).map((d) => d.name);
  return (
    <View>
      <View style={s.figure} pointerEvents="none">
        <SplitFigure split={next.split} color={next.color} size={narrow ? 104 : 132} />
      </View>
      <Pressable
        accessibilityRole="button"
        onPress={see}
        style={({ pressed }) => [
          s.main,
          { paddingRight: narrow ? 98 : 130 },
          pressed && { opacity: 0.7 },
        ]}
      >
        <T kind="label" muted style={{ fontSize: 14 }}>
          {next.above}
        </T>
        <T kind="title">{next.title}</T>
        <T kind="small" muted style={{ marginTop: 2 }}>
          {next.meta}
          {next.why ? `\n${next.why}` : ''}
        </T>
      </Pressable>
      <View style={s.go}>
        <Button
          title={here ? 'Resume' : 'Start'}
          icon="play-fill"
          busy={busy}
          onPress={press}
          style={{ minWidth: 116 }}
        />
        <Button
          title={from.from === 'program' ? 'See the day' : 'See it first'}
          kind="quiet"
          onPress={see}
          style={{ paddingHorizontal: 10 }}
        />
      </View>
      {error ? (
        <T kind="small" color={c.danger} style={{ paddingBottom: 12 }}>
          {error.message}
        </T>
      ) : null}
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={`Your progress. This week: ${trained.join(', ') || 'no workout yet'}`}
        onPress={() => router.push({ pathname: '/mine', params: { tab: 'progress' } })}
        style={({ pressed }) => [s.week, { borderColor: line }, pressed && { opacity: 0.7 }]}
      >
        {week.map((d) => (
          <View key={d.name} style={s.day}>
            <T kind="label" muted={!d.today} style={{ fontSize: 12, lineHeight: 15 }}>
              {d.letter}
            </T>
            <View style={[s.mark, d.done && d.today && { borderColor: c.text }]}>
              <View
                style={[
                  s.dot,
                  { borderColor: d.today ? c.text : line, borderWidth: d.today ? 2 : 1.5 },
                  d.done && { backgroundColor: c.gold, borderWidth: 0 },
                ]}
              >
                {d.done ? <Icon name="check-lg" size={13} color={c.onGold} /> : null}
              </View>
            </View>
          </View>
        ))}
      </Pressable>
      {ask}
    </View>
  );
}

const s = {
  figure: { position: 'absolute', right: -6, top: 0 } as ViewStyle,
  main: { alignItems: 'flex-start' } as ViewStyle,
  go: { flexDirection: 'row', flexWrap: 'wrap', gap: 6, paddingVertical: 14 } as ViewStyle,
  week: { flexDirection: 'row', paddingTop: 11, borderTopWidth: 1 } as ViewStyle,
  day: { flex: 1, alignItems: 'center', gap: 3 } as ViewStyle,
  // Room for the ring around a day that's both done and today.
  mark: {
    width: 32,
    height: 32,
    alignItems: 'center',
    justifyContent: 'center',
    borderRadius: 16,
    borderWidth: 2,
    borderColor: 'transparent',
  } as ViewStyle,
  dot: {
    width: 26,
    height: 26,
    alignItems: 'center',
    justifyContent: 'center',
    borderRadius: 13,
  } as ViewStyle,
};
