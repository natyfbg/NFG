import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { Stack, useLocalSearchParams } from 'expo-router';
import { useEffect, useState } from 'react';
import { Pressable, View, ViewStyle } from 'react-native';

import { GROUPS } from '@/art/mixer';
import { BodyPicker } from '@/components/BodyPicker';
import { ExerciseRow } from '@/components/ExerciseRow';
import { MOST } from '@/components/MixLine';
import { SaveWorkout } from '@/components/SaveWorkout';
import { SetupButton } from '@/components/Setup';
import { StartWorkout } from '@/components/StartWorkout';
import { Button, Chip, Page, Sheet, T, Waiting } from '@/components/ui';
import { api } from '@/lib/api';
import { usePrefs } from '@/lib/prefs';
import { tint, useTheme } from '@/lib/theme';
import type { Mix, StartFrom } from '@/lib/types';
import { buzz } from '@/lib/workout';

const LABEL = new Map(GROUPS.map((g) => [g.key, g.label]));
const names = (keys: string[]) => keys.map((k) => LABEL.get(k) ?? k).join(', ');

export default function Mixer() {
  const { dark } = useTheme();
  const { level, env } = usePrefs();
  // Muscles picked on Home's line come along.
  const { g } = useLocalSearchParams<{ g?: string }>();
  const [picked, setPicked] = useState<string[]>(() => g?.split(',').filter(Boolean) ?? []);
  const [settled, setSettled] = useState(picked);
  const [listOpen, setListOpen] = useState(false);

  const { data, error, refetch, isPlaceholderData } = useQuery({
    queryKey: ['mix', level, env, picked],
    queryFn: () => api<Mix>('/mix', { query: { level, env, g: picked } }),
    enabled: picked.length > 0,
    placeholderData: keepPreviousData,
    gcTime: 30 * 60 * 1000, // every tap is a new one: not worth a week on the phone
  });

  useEffect(() => {
    const timer = setTimeout(() => setSettled(picked), 700);
    return () => clearTimeout(timer);
  }, [picked]);

  const toggle = (key: string) => {
    buzz('tick');
    setPicked((old) =>
      old.includes(key) ? old.filter((k) => k !== key) : [...old, key].slice(-MOST),
    );
  };

  // Full Body, Cardio and Mobility show their own state, right under the body.
  const onBody = picked.filter((k) => GROUPS.some((g) => g.key === k && g.onBody));
  const mix = picked.length ? data : undefined;
  /** With one muscle picked, every row would say the same one. */
  const many = picked.length > 1 || picked[0] === 'full_body';
  const count = mix?.tiers.reduce((n, t) => n + t.items.length, 0) ?? 0;
  const chip = (key: string, label: string, color: string) => (
    <Chip
      key={key}
      label={label}
      dot={tint(color, dark)}
      on={picked.includes(key)}
      onPress={() => toggle(key)}
    />
  );

  const from: StartFrom = { from: 'mix', g: picked, level, env };
  return (
    <>
      <Stack.Screen
        options={{
          headerRight: () =>
            count ? <SaveWorkout key={JSON.stringify(from)} from={from} /> : null,
        }}
      />
      <Page
        footer={
          <StartWorkout
            from={from}
            trainKey={mix?.train_key ?? ''}
            disabled={!count || isPlaceholderData}
            ahead={settled === picked}
            note={count ? `${count} exercises · ${mix?.minutes} min` : undefined}
          />
        }
      >
        <View style={[row, { flexWrap: 'nowrap' }]}>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel="Pick muscles from a list"
            hitSlop={8}
            onPress={() => setListOpen(true)}
            style={{ flex: 1 }}
          >
            <T muted>
              Tap the muscles you want{'\n'}or{' '}
              <T style={{ textDecorationLine: 'underline' }}>use a list</T>
            </T>
          </Pressable>
          <SetupButton />
        </View>

        <BodyPicker picked={picked} onTap={toggle} />

        <View style={row}>
          {GROUPS.filter((g) => !g.onBody).map((g) => chip(g.key, g.label, g.color))}
        </View>

        {picked.length ? (
          <View style={{ gap: 12 }}>
            <View style={row}>
              {onBody.map((key) => (
                <Chip
                  key={key}
                  on
                  label={LABEL.get(key) ?? key}
                  icon="x-lg"
                  hint={`Remove ${LABEL.get(key)}`}
                  onPress={() => toggle(key)}
                />
              ))}
              {picked.length > 1 ? (
                <Button title="Clear" kind="quiet" small onPress={() => setPicked([])} />
              ) : null}
            </View>
            {mix ? (
              <View style={{ gap: 8, opacity: isPlaceholderData ? 0.5 : 1 }}>
                <T kind="heading">Your workout</T>
                {mix.tiers.map((tier) => (
                  <View key={tier.label} style={{ gap: 8 }}>
                    {tier.label ? (
                      <T kind="label" muted>
                        {tier.label}
                      </T>
                    ) : null}
                    {tier.items.map((item) => (
                      <ExerciseRow
                        key={item.slug}
                        item={item}
                        color="#6A44A8"
                        extra={many ? names([...item.hits.main, ...item.hits.also]) : ''}
                      />
                    ))}
                  </View>
                ))}
                {!count ? (
                  <T muted>Nothing for this level and setting yet. Try another one.</T>
                ) : null}
              </View>
            ) : (
              <Waiting error={error} retry={refetch} />
            )}
          </View>
        ) : null}
      </Page>

      <Sheet open={listOpen} onClose={() => setListOpen(false)} title="Pick muscles">
        <View style={row}>{GROUPS.map((g) => chip(g.key, g.label, g.color))}</View>
        <Button title="Done" onPress={() => setListOpen(false)} style={{ marginTop: 4 }} />
      </Sheet>
    </>
  );
}

const row: ViewStyle = { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: 8 };
