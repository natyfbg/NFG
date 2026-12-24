import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useState } from 'react';
import { View, ViewStyle } from 'react-native';

import { BarChart, Legend, LineChart } from '@/components/Chart';
import {
  Button,
  Card,
  Empty,
  Field,
  IconButton,
  Page,
  Segmented,
  T,
  Waiting,
} from '@/components/ui';
import { api } from '@/lib/api';
import { along, daysBefore } from '@/lib/chart';
import { shortDate } from '@/lib/dates';
import { inUnits, isWeight, weighedNow } from '@/lib/diary';
import { useDiary } from '@/lib/food';
import { thousands } from '@/lib/format';
import { usePrefs } from '@/lib/prefs';
import { Colors, useStyles, useTheme } from '@/lib/theme';
import { useToday } from '@/lib/today';
import type { IntakePeriod, Progress, WeightPeriod } from '@/lib/types';

type Tab = 'intake' | 'weight' | 'projection';
const TABS: [Tab, string][] = [
  ['intake', 'Intake'],
  ['weight', 'Weight'],
  ['projection', 'Projection'],
];
const DAYS: Record<WeightPeriod, number> = { month: 30, quarter: 91, year: 365 };
const GOAL: Record<string, string> = { cut: 'cut', maintain: 'maintain', bulk: 'bulk' };
type Horizon = '12' | '26' | '52';

/** Weight and calories over time, and where they lead. */
export default function ProgressScreen() {
  const router = useRouter();
  const params = useLocalSearchParams<{ tab?: Tab }>();
  const tab = TABS.some(([k]) => k === params.tab) ? (params.tab as Tab) : 'weight';
  const { units } = usePrefs();
  const [period, setPeriod] = useState<IntakePeriod>('week');
  const [weeks, setWeeks] = useState<Horizon>('12');
  const date = useToday();
  const { data, error, refetch } = useQuery({
    // Under 'food': whatever changes what was eaten, or the targets, changes this too.
    // Not by date: with no signal in the morning, yesterday's charts are better than none.
    queryKey: ['food', 'progress', units, period, weeks],
    queryFn: () =>
      api<Progress>('/macros/progress', { query: { units, date, period, weeks: Number(weeks) } }),
    placeholderData: keepPreviousData,
  });
  const targets = (
    <Empty
      title="Your targets come first"
      text="Answer a few questions, and this shows how your days compare and where they lead."
    >
      <Button
        title="Work out my targets"
        icon="pie-chart"
        onPress={() => router.push('/targets')}
      />
    </Empty>
  );
  return (
    <Page>
      <Segmented
        label="Progress"
        options={TABS}
        value={tab}
        onChange={(next) => router.setParams({ tab: next })}
      />
      {!data ? (
        <Waiting error={error} retry={refetch} />
      ) : tab === 'weight' ? (
        <Weight data={data} />
      ) : tab === 'intake' ? (
        data.intake ? (
          <Intake intake={data.intake} period={period} setPeriod={setPeriod} />
        ) : (
          targets
        )
      ) : data.projection ? (
        <Projection
          projection={data.projection}
          unit={data.unit}
          weeks={weeks}
          setWeeks={setWeeks}
        />
      ) : (
        targets
      )}
    </Page>
  );
}

function Weight({ data }: { data: Progress }) {
  const s = useStyles(make);
  const { c } = useTheme();
  const { units } = usePrefs();
  const [period, setPeriod] = useState<WeightPeriod>('quarter');
  const [weight, setWeight] = useState('');
  const [wrong, setWrong] = useState('');
  const [all, setAll] = useState(false);
  const { unit, today } = data;
  const now = useToday();
  const { ops, waiting, problem, weigh, unweigh } = useDiary();
  const log = () => {
    if (!isWeight(weight, units)) return setWrong('That doesn’t look like a weight.');
    weigh(weight);
    setWrong('');
    setWeight('');
  };
  const days = DAYS[period];
  const start = daysBefore(today, days);
  const points = data.weight.filter((p) => p.date >= start);
  const last = data.weight[data.weight.length - 1];
  // What the server hasn't heard yet is in the list; the chart gets it with the next answer.
  const here = weighedNow(ops);
  const rows = [
    ...data.weight.filter((p) => !here.has(p.date)),
    ...[...here].flatMap(([date, op]) =>
      op ? [{ date, weight: inUnits(op, units), mine: true }] : [],
    ),
  ].sort((a, b) => (a.date < b.date ? 1 : -1));
  return (
    <>
      <Card style={{ gap: 14 }}>
        <View style={{ flexDirection: 'row', alignItems: 'flex-end', gap: 10 }}>
          <View style={{ flex: 1 }}>
            <Field
              label={`Today's weight (${unit})`}
              placeholder={last ? last.weight.toFixed(1) : units === 'metric' ? '80.0' : '175.0'}
              value={weight}
              onChangeText={(v) => setWeight(v.replace(/[^\d.,]/g, ''))}
              keyboardType="decimal-pad"
              inputMode="decimal"
              maxLength={6}
              returnKeyType="done"
              onSubmitEditing={() => weight && log()}
            />
          </View>
          <Button title="Log" label="Log today's weight" disabled={!weight} onPress={log} />
        </View>
        {wrong || problem ? (
          <T kind="small" color={c.danger} accessibilityLiveRegion="polite">
            {wrong || problem}
          </T>
        ) : null}
      </Card>

      {last ? (
        <>
          <Segmented
            label="How far back"
            options={[
              ['month', 'Month'],
              ['quarter', '3 months'],
              ['year', 'Year'],
            ]}
            value={period}
            onChange={setPeriod}
          />
          <Card style={{ gap: 12 }}>
            <View>
              <T kind="title">
                {last.trend.toFixed(1)} <T muted>{unit}</T>
              </T>
              <T kind="small" muted>
                {data.moved[period]}
              </T>
            </View>
            {points.length > 1 ? (
              <>
                <LineChart
                  key={period}
                  values={points.map((p) => p.trend)}
                  dots={points.map((p) => p.weight)}
                  at={along(
                    points.map((p) => p.date),
                    today,
                    days,
                  )}
                  ends={[
                    shortDate(start),
                    shortDate(daysBefore(today, Math.floor(days / 2))),
                    today === now ? 'Today' : shortDate(today),
                  ]}
                  label={`Your weight. ${data.moved[period]}.`}
                  readout={(i) =>
                    `${shortDate(points[i].date)}: ${points[i].weight.toFixed(1)} ${unit}, trend ${points[i].trend.toFixed(1)}`
                  }
                />
                <Legend
                  items={[
                    ['line', 'Trend'],
                    ['dot', 'Weigh-ins'],
                  ]}
                />
              </>
            ) : null}
            <T kind="small" muted>
              Weight jumps around from day to day with water and salt. The trend evens that out, so
              go by the line. Your targets follow your latest weight.
            </T>
          </Card>
        </>
      ) : null}
      {rows.length ? (
        <View>
          <T kind="heading">Your weigh-ins</T>
          {(all ? rows : rows.slice(0, 7)).map((p) => (
            <View key={p.date} style={s.row}>
              <T style={{ flex: 1 }} muted>
                {p.date === now ? 'Today' : shortDate(p.date)}
                {waiting && 'mine' in p ? ' · waiting for signal' : ''}
              </T>
              <T kind="strong">
                {p.weight.toFixed(1)} {unit}
              </T>
              <IconButton
                icon="x-lg"
                size={13}
                color={c.muted}
                label={`Remove ${shortDate(p.date)}`}
                onPress={() => unweigh(p.date)}
              />
            </View>
          ))}
          {rows.length > 7 && !all ? (
            <Button title={`Show all ${rows.length}`} kind="quiet" onPress={() => setAll(true)} />
          ) : null}
        </View>
      ) : (
        <Empty
          title="Nothing weighed yet"
          text="Log your weight now and then. After a few times you'll see where it's really going."
        />
      )}
    </>
  );
}

function Intake(props: {
  intake: NonNullable<Progress['intake']>;
  period: IntakePeriod;
  setPeriod: (p: IntakePeriod) => void;
}) {
  const { intake, period, setPeriod } = props;
  const { bars, target, logged_days: logged } = intake;
  const year = intake.period === 'year';
  return (
    <>
      <Segmented
        label="How far back"
        options={[
          ['week', 'Week'],
          ['month', 'Month'],
          ['year', 'Year'],
        ]}
        value={period}
        onChange={setPeriod}
      />
      <Card style={{ gap: 12 }}>
        <View>
          <T kind="title">
            {logged ? thousands(intake.average_kcal) : '0'} <T muted>kcal a day</T>
          </T>
          <T kind="small" muted>
            {logged
              ? `${intake.days_on_target} of ${logged} logged ${logged === 1 ? 'day' : 'days'} on target`
              : 'Log a few days and your intake shows up here.'}
          </T>
        </View>
        <BarChart
          key={intake.period}
          bars={bars.map((b) => ({ key: b.key, value: b.kcal, short: b.short }))}
          target={target}
          tick={thousands}
          label={`Calories ${year ? 'by week' : 'by day'}, average ${thousands(intake.average_kcal)}, target ${thousands(target)}.`}
          readout={(i) => {
            const b = bars[i];
            const when = year ? `Week of ${b.label}` : b.label;
            if (!b.logged) return `${when}: nothing logged`;
            return `${when}: ${thousands(b.kcal)} kcal${year ? ' a day' : ''}${b.on_target ? ', on target' : ''}`;
          }}
        />
        <Legend items={[['goal', `Target ${thousands(target)} kcal`]]} />
      </Card>
    </>
  );
}

function Projection(props: {
  projection: NonNullable<Progress['projection']>;
  unit: string;
  weeks: Horizon;
  setWeeks: (w: Horizon) => void;
}) {
  const { projection, unit, weeks, setWeeks } = props;
  const { target, logged } = projection;
  const from = target.points[0];
  const to = target.points[target.points.length - 1];
  const change = to - from;
  const count = projection.weeks;
  const ends = ['Now', `${count / 2} weeks`, `${count} weeks`];
  const when = (i: number) => (i ? `Week ${i}` : 'Now');
  return (
    <>
      <Segmented
        label="How far ahead"
        options={[
          ['12', '12 weeks'],
          ['26', '6 months'],
          ['52', '1 year'],
        ]}
        value={weeks}
        onChange={setWeeks}
      />
      <Card style={{ gap: 12 }}>
        <View>
          <T kind="title">
            {to.toFixed(1)} <T muted>{unit}</T>
          </T>
          <T kind="small" muted>
            {`${change > 0 ? '+' : ''}${change.toFixed(1)} ${unit} in ${count} weeks at your ${thousands(target.kcal)} kcal ${GOAL[projection.goal] ?? ''} target`}
          </T>
        </View>
        <LineChart
          key={count}
          values={target.points}
          other={logged?.points}
          ends={ends}
          label={`Weight over ${count} weeks, from ${from} to ${to} ${unit}.`}
          readout={(i) =>
            `${when(i)}: ${target.points[i].toFixed(1)} ${unit}${logged ? ` (${logged.points[i].toFixed(1)} at your average)` : ''}`
          }
        />
        {logged ? (
          <Legend
            items={[
              ['line', 'At your target'],
              ['dashed', `At your ${thousands(logged.kcal)} kcal average`],
            ]}
          />
        ) : null}
        <T kind="small" muted>
          {logged ? '' : 'Log a few days of food to see where your eating is taking you, too. '}
          {target.stopped || logged?.stopped ? 'Lines stop at a healthy minimum weight. ' : ''}
          An estimate: it starts from your latest weight, and real weight wobbles from day to day.
        </T>
      </Card>
      {target.fat ? (
        <Card style={{ gap: 12 }}>
          <T kind="heading">Body fat, estimated</T>
          <LineChart
            key={count}
            values={target.fat}
            ends={ends}
            height={150}
            label={`Body fat over ${count} weeks, to ${target.fat[target.fat.length - 1]}%.`}
            readout={(i) => `${when(i)}: ${target.fat?.[i].toFixed(1)}%`}
          />
        </Card>
      ) : null}
    </>
  );
}

const make = (c: Colors) => ({
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    minHeight: 48,
    borderBottomWidth: 1,
    borderBottomColor: c.border,
  } as ViewStyle,
});
