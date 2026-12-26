import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { View } from 'react-native';

import { api } from '@/lib/api';
import { thousands } from '@/lib/format';
import { usePrefs } from '@/lib/prefs';
import { useToday } from '@/lib/today';
import type { IntakePeriod, Progress } from '@/lib/types';

import { BarChart, Legend } from './Chart';
import { Card, Segmented, T } from './ui';

export type Horizon = '12' | '26' | '52';

/** Calories and weight over time, for the charts on Macros and on Progress. */
export function useProgress(period: IntakePeriod, weeks: Horizon = '12') {
  const { units } = usePrefs();
  const date = useToday();
  return useQuery({
    // Under 'food': whatever changes what was eaten, or the targets, changes this too.
    // Not by date: with no signal in the morning, yesterday's charts are better than none.
    queryKey: ['food', 'progress', units, period, weeks],
    queryFn: () =>
      api<Progress>('/macros/progress', { query: { units, date, period, weeks: Number(weeks) } }),
    placeholderData: keepPreviousData,
  });
}

/** What was eaten against the target, a bar for every day (or week). */
export function Intake(props: {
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
