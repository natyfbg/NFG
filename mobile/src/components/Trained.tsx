import { useQuery } from '@tanstack/react-query';
import { useRouter } from 'expo-router';
import { memo, useState } from 'react';
import { Pressable, useWindowDimensions, View, ViewStyle } from 'react-native';
import Svg, { Path } from 'react-native-svg';

import { api, ApiError } from '@/lib/api';
import { monthOf } from '@/lib/calendar';
import { month as monthName, shortDate } from '@/lib/dates';
import { levelShapes, WHOLE } from '@/lib/figure';
import { usePrefs } from '@/lib/prefs';
import { Colors, radius, SETS, useStyles, useTheme } from '@/lib/theme';
import { useToday } from '@/lib/today';
import type { Best, MuscleSets, Trained } from '@/lib/types';
import { useWorkout } from '@/lib/workout';

import { ExercisePicture } from './ExerciseCard';
import { HistoryRow, useHistory } from './HistoryList';
import { Icon } from './Icon';
import { Heading } from './Rail';
import { Button, Card, Empty, IconButton, Page, Segmented, T, Waiting } from './ui';

const BESTS = 3;

/** The days trained, sets per muscle and personal bests. */
export function useTrained() {
  const { units } = usePrefs();
  const date = useToday();
  return useQuery({
    // Under 'history', so a finished or deleted workout changes it too. Not by date: with no
    // signal in the morning, yesterday's is better than none.
    queryKey: ['history', 'trained', units],
    queryFn: () => api<Trained>('/progress', { query: { units, date } }),
  });
}

export const isOlder = (error: unknown) => error instanceof ApiError && error.status === 404;

/** My workouts → Progress, like on the website. */
export function TrainedTab() {
  const router = useRouter();
  const { data, error, refetch } = useTrained();
  const { unsent } = useWorkout();
  const past = useHistory();
  const nothing = data ? !data.total && !unsent.length : false;
  if (nothing) {
    return (
      <Page inside>
        <Empty
          title="Your progress shows up here"
          text="Finish a workout and this page fills up: the days you trained, the muscles you worked and your personal bests."
        >
          <Button title="Pick a session" small onPress={() => router.navigate('/')} />
        </Empty>
      </Page>
    );
  }
  // A workout finished with no signal counts on the calendar before the server has it.
  const days = { ...data?.days };
  for (const u of unsent) days[u.date] ||= u.client_id;
  // A server from before this page knows the workouts, not the rest.
  const older = isOlder(error);
  return (
    <Page inside>
      {data ? (
        <>
          <Calendar days={days} weeks={data.weeks_in_a_row} />
          <Muscles muscles={data.muscles} />
          <Bests bests={data.bests} />
        </>
      ) : older ? (
        <T muted>The rest of this page comes with the next update of qiltsim.com.</T>
      ) : (
        <Waiting error={error} retry={refetch} />
      )}
      {past.entries.length ? (
        <View style={{ gap: 8, paddingTop: 6 }}>
          <Heading
            title="Finished workouts"
            more={past.entries.length > 3 ? 'All' : undefined}
            onMore={() => router.push('/mine/history')}
          />
          {past.entries.slice(0, 3).map((x) => (
            <HistoryRow key={x.id} item={x} waiting={past.waiting.includes(x)} />
          ))}
        </View>
      ) : null}
    </Page>
  );
}

function Calendar({ days, weeks }: { days: Record<string, string>; weeks: number }) {
  const s = useStyles(make);
  const { c } = useTheme();
  const router = useRouter();
  const today = useToday();
  const [key, setKey] = useState('');
  const m = monthOf(days, today, key || today.slice(0, 7));
  const name = monthName(`${m.key}-01`);
  return (
    <Card style={{ gap: 12 }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 4 }}>
        <View style={{ flex: 1 }}>
          <T kind="heading" accessibilityRole="header">
            {m.key.startsWith(today.slice(0, 4)) ? name.split(' ')[0] : name}
          </T>
          <T kind="small" muted>
            {`${m.count} workout ${m.count === 1 ? 'day' : 'days'}${weeks > 1 ? ` · ${weeks} weeks in a row` : ''}`}
          </T>
        </View>
        {(['before', 'after'] as const).map((way) => (
          <IconButton
            key={way}
            icon={way === 'before' ? 'chevron-left' : 'chevron-right'}
            size={15}
            color={m[way] ? c.text : c.borderStrong}
            label={way === 'before' ? 'The month before' : 'The month after'}
            disabled={!m[way]}
            onPress={() => setKey(m[way])}
          />
        ))}
      </View>
      <View style={{ gap: 5 }}>
        <View style={s.week}>
          {'MTWTFSS'.split('').map((d, i) => (
            <T key={i} kind="note" muted style={s.weekday}>
              {d}
            </T>
          ))}
        </View>
        {m.weeks.map((week, i) => (
          <View key={i} style={s.week}>
            {week.map((d, j) => (
              <View key={j} style={s.slot}>
                {d ? (
                  <Pressable
                    accessibilityRole={d.id ? 'button' : 'text'}
                    accessibilityLabel={`${shortDate(d.date)}${d.id ? ', trained' : ''}`}
                    disabled={!d.id}
                    onPress={() => router.push({ pathname: '/workout/[id]', params: { id: d.id } })}
                    style={[s.ring, d.today && { borderColor: c.text }]}
                  >
                    <View style={[s.day, !!d.id && { backgroundColor: c.gold }]}>
                      <T kind="label" color={d.id ? c.onGold : d.ahead ? c.borderStrong : c.muted}>
                        {d.n}
                      </T>
                    </View>
                  </Pressable>
                ) : null}
              </View>
            ))}
          </View>
        ))}
      </View>
    </Card>
  );
}

type Span = 'week' | 'month';

function Muscles({ muscles }: { muscles: Trained['muscles'] }) {
  const s = useStyles(make);
  const { c, dark } = useTheme();
  const router = useRouter();
  const [span, setSpan] = useState<Span>('week');
  const small = useWindowDimensions().width < 350;
  const sets = muscles[span];
  const most = Math.max(1, ...sets.areas.map((a) => a.sets));
  const when = span === 'week' ? '7 days' : '4 weeks';
  const colors = [c.body, ...SETS[dark ? 'dark' : 'light']];
  const words = ['None', '1–5', '6–10', span === 'week' ? '11+ sets' : '11+ sets a week'];
  return (
    <Card style={{ gap: 14 }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}>
        <T kind="heading" accessibilityRole="header" style={{ flex: 1 }}>
          Muscles
        </T>
        <View style={{ width: small ? 150 : 170 }}>
          <Segmented<Span>
            label="How far back"
            options={[
              ['week', '7 days'],
              ['month', '4 weeks'],
            ]}
            value={span}
            onChange={setSpan}
          />
        </View>
      </View>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: small ? 8 : 14 }}>
        <View
          accessible
          accessibilityLabel="Your muscles, coloured by how much you trained them"
          style={{ flexDirection: 'row', gap: 4 }}
        >
          <LevelBody side="mf" levels={sets.levels} width={small ? 68 : 84} />
          <LevelBody side="mb" levels={sets.levels} width={small ? 68 : 84} />
        </View>
        {sets.areas.length ? (
          <View style={{ flex: 1, gap: 9 }}>
            {sets.areas.map((a) => (
              <View
                key={a.label}
                accessible
                accessibilityLabel={`${a.label}: ${a.sets} sets${span === 'month' ? ' a week' : ''}`}
                style={{ gap: 3 }}
              >
                <View style={{ flexDirection: 'row' }}>
                  <T kind="note" style={{ flex: 1 }}>
                    {a.label}
                  </T>
                  <T kind="label">{a.sets}</T>
                </View>
                <View style={s.track}>
                  <View style={[s.bar, { width: `${(100 * a.sets) / most}%` }]} />
                </View>
              </View>
            ))}
          </View>
        ) : (
          <T kind="small" muted style={{ flex: 1 }}>
            No sets logged in the last {when}.
          </T>
        )}
      </View>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', columnGap: 14, rowGap: 4 }}>
        {words.map((word, i) => (
          <View key={i} style={{ flexDirection: 'row', alignItems: 'center', gap: 5 }}>
            <View style={{ width: 10, height: 10, borderRadius: 3, backgroundColor: colors[i] }} />
            <T kind="note" muted>
              {word}
            </T>
          </View>
        ))}
      </View>
      {sets.areas.length ? (
        <Missing
          sets={sets}
          when={when}
          onBuild={(g) => router.push({ pathname: '/mix', params: { g } })}
        />
      ) : null}
      <T kind="note" muted>
        A set counts in full for the muscles an exercise works, and half for the ones that help.
      </T>
    </Card>
  );
}

function Missing(props: { sets: MuscleSets; when: string; onBuild: (groups: string) => void }) {
  const s = useStyles(make);
  const { c } = useTheme();
  const { missing } = props.sets;
  if (!missing.length) {
    return (
      <View style={s.tip}>
        <T kind="small">
          <T kind="label">Nothing left out.</T> Every muscle group got some work.
        </T>
      </View>
    );
  }
  const names = missing.map((m) => m.label.toLowerCase()).join(', ');
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={`Not trained in ${props.when}: ${names}. Build a workout`}
      onPress={() =>
        props.onBuild(
          missing
            .slice(0, 3)
            .map((m) => m.key)
            .join(','),
        )
      }
      style={({ pressed }) => [s.tip, pressed && { opacity: 0.7 }]}
    >
      <T kind="small">
        <T kind="label">Not trained in {props.when}:</T> {names}.
      </T>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 5 }}>
        <T kind="label" color={c.goldText}>
          Build a workout
        </T>
        <Icon name="arrow-right" size={12} color={c.goldText} />
      </View>
    </Pressable>
  );
}

/** One side of the body, every muscle as strong as it was trained. */
const LevelBody = memo(function LevelBody(props: {
  side: 'mf' | 'mb';
  levels: Record<string, number>;
  width: number;
}) {
  const { c, dark } = useTheme();
  const shape = levelShapes(props.side, props.levels);
  const fills = [c.body, ...SETS[dark ? 'dark' : 'light']];
  return (
    <Svg width={props.width} height={Math.round(props.width * 1.96)} viewBox={WHOLE[props.side]}>
      <Path d={shape.rest} fill={c.inset} />
      {shape.levels.map((d, i) =>
        d ? <Path key={i} d={d} fill={fills[i]} stroke={c.surface} strokeWidth={3} /> : null,
      )}
    </Svg>
  );
});

function Bests({ bests }: { bests: Best[] }) {
  const [all, setAll] = useState(false);
  const shown = all ? bests : bests.slice(0, BESTS);
  return (
    <Card style={{ gap: 4 }}>
      <T kind="heading" accessibilityRole="header">
        Personal bests
      </T>
      {bests.length ? (
        shown.map((b, i) => <BestRow key={b.slug} best={b} first={!i} />)
      ) : (
        <T kind="small" muted style={{ paddingTop: 4 }}>
          Do an exercise again and beat last time: more weight, more reps or a longer hold. It shows
          up here.
        </T>
      )}
      {bests.length > shown.length ? (
        <Button title={`Show all ${bests.length}`} kind="quiet" onPress={() => setAll(true)} />
      ) : null}
    </Card>
  );
}

function BestRow({ best, first }: { best: Best; first: boolean }) {
  const s = useStyles(make);
  const { c } = useTheme();
  const router = useRouter();
  const today = useToday();
  const x = best.exercise;
  return (
    <Pressable
      accessibilityRole="button"
      disabled={!x}
      onPress={() => router.push({ pathname: '/exercise/[slug]', params: { slug: best.slug } })}
      style={({ pressed }) => [s.best, first && { borderTopWidth: 0 }, pressed && { opacity: 0.7 }]}
    >
      <View style={s.picture}>{x ? <ExercisePicture x={x} width={52} square /> : null}</View>
      <View style={{ flex: 1, gap: 2 }}>
        <T kind="strong" numberOfLines={3}>
          {x?.name ?? best.name}
        </T>
        <T kind="note" muted>
          {best.label} · {best.date === today ? 'Today' : shortDate(best.date)}
        </T>
      </View>
      <View style={{ alignItems: 'flex-end', gap: 2 }}>
        <T kind="strong">{best.text}</T>
        {best.gain ? (
          <T kind="label" color={c.success}>
            ▲ {best.gain}
          </T>
        ) : null}
      </View>
    </Pressable>
  );
}

const make = (c: Colors) => ({
  week: { flexDirection: 'row' } as ViewStyle,
  weekday: { flex: 1, textAlign: 'center' } as const,
  slot: { flex: 1, alignItems: 'center' } as ViewStyle,
  ring: { padding: 2, borderWidth: 2, borderColor: 'transparent', borderRadius: 21 } as ViewStyle,
  day: {
    width: 33,
    height: 33,
    borderRadius: 17,
    alignItems: 'center',
    justifyContent: 'center',
  } as ViewStyle,
  track: {
    height: 6,
    borderRadius: 3,
    backgroundColor: c.inset,
    overflow: 'hidden',
  } as ViewStyle,
  bar: { height: 6, borderRadius: 3, backgroundColor: c.gold } as ViewStyle,
  tip: {
    gap: 4,
    paddingHorizontal: 12,
    paddingVertical: 10,
    borderRadius: radius.sm,
    backgroundColor: c.inset,
  } as ViewStyle,
  best: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    paddingVertical: 9,
    borderTopWidth: 1,
    borderTopColor: c.border,
  } as ViewStyle,
  picture: {
    width: 52,
    height: 52,
    borderRadius: radius.sm,
    backgroundColor: c.inset,
    overflow: 'hidden',
  } as ViewStyle,
});
