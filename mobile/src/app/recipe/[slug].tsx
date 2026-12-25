import { useQuery } from '@tanstack/react-query';
import { Stack, useLocalSearchParams, useRouter } from 'expo-router';
import { useState } from 'react';
import { View } from 'react-native';

import { Heart } from '@/components/Heart';
import { MACRO_NAMES, MacroName } from '@/components/Rings';
import { Button, Card, Chip, Footer, IconButton, Page, Sheet, T, Waiting } from '@/components/ui';
import { api } from '@/lib/api';
import { helping } from '@/lib/diary';
import { newEntryId, useDiary, useFoodDay } from '@/lib/food';
import { meal as mealWash, radius, useTheme } from '@/lib/theme';
import type { RecipeDetail } from '@/lib/types';

/** As the website says it. */
const GOALS: Record<string, string> = { cut: 'cut', maintain: 'maintain', bulk: 'bulk' };
const tile = {
  flex: 1,
  alignItems: 'center',
  gap: 2,
  paddingVertical: 10,
  borderRadius: radius.sm,
} as const;
const AMOUNTS: [number, string][] = [
  [0.5, 'Half'],
  [1, '1 serving'],
  [1.5, '1½'],
  [2, '2'],
  [3, '3'],
];

export default function RecipeScreen() {
  const { slug } = useLocalSearchParams<{ slug: string }>();
  const theme = useTheme();
  const { c } = theme;
  const router = useRouter();
  const [cooking, setCooking] = useState<number | null>(null);
  const [eating, setEating] = useState(false);
  const [amount, setAmount] = useState(1);
  const { data, error, refetch } = useQuery({
    queryKey: ['recipe', slug],
    staleTime: 60 * 60 * 1000,
    queryFn: () => api<RecipeDetail>(`/recipes/${slug}`),
  });
  const { add } = useDiary();
  const targets = useFoodDay().day?.targets;

  if (!data) {
    return (
      <Page>
        <Waiting error={error} retry={refetch} />
      </Page>
    );
  }
  const servings = cooking ?? data.servings;
  const goals = data.goals.map((g) => GOALS[g]).filter(Boolean);
  const part = (of: number, whole: number) => Math.round((100 * of) / (whole || 1));
  return (
    <>
      <Stack.Screen
        options={{ title: data.meal_label, headerRight: () => <Heart recipe={data.slug} /> }}
      />
      <Page
        footer={
          <Footer>
            <Button title="I ate this" icon="plus-lg" onPress={() => setEating(true)} />
          </Footer>
        }
      >
        <View
          style={{
            gap: 6,
            padding: 16,
            borderRadius: radius.lg,
            backgroundColor: mealWash(data.color, theme),
          }}
        >
          <T kind="title" accessibilityRole="header">
            {data.name}
          </T>
          {data.summary ? <T>{data.summary}</T> : null}
          <T kind="label">
            {[`${data.minutes} min`, data.wait, ...data.tag_labels].filter(Boolean).join(' · ')}
          </T>
        </View>

        <Card style={{ gap: 8 }}>
          <View style={{ flexDirection: 'row', gap: 10 }}>
            <T kind="label" muted style={{ flex: 1 }}>
              Per serving
            </T>
            {goals.length ? (
              <T kind="label" muted>
                Good for {goals.join(goals.length === 2 ? ' or ' : ', ')}
              </T>
            ) : null}
          </View>
          <View style={{ flexDirection: 'row', gap: 6 }}>
            <View style={[tile, { backgroundColor: c.inset }]}>
              <T kind="heading">{data.kcal}</T>
              <T kind="label" muted style={{ fontSize: 12 }}>
                kcal
              </T>
            </View>
            {MACRO_NAMES.map(([k, label]) => (
              <View key={k} style={[tile, { backgroundColor: c.inset }]}>
                <T kind="heading">
                  {data[k]}
                  <T kind="label"> g</T>
                </T>
                <MacroName name={k} label={label.toLowerCase()} small />
              </View>
            ))}
          </View>
          {targets ? (
            <T kind="small" muted>
              {part(data.protein, targets.protein)}% of your protein and{' '}
              {part(data.kcal, targets.kcal)}% of your calories for the day.
            </T>
          ) : null}
        </Card>

        <View style={{ gap: 6 }}>
          <View style={{ flexDirection: 'row', alignItems: 'center' }}>
            <T kind="heading" style={{ flex: 1 }}>
              Ingredients
            </T>
            <IconButton
              icon="dash-lg"
              label="Fewer servings"
              bg={c.inset}
              onPress={() => setCooking(Math.max(1, servings - 1))}
            />
            <T kind="strong" style={{ minWidth: 100, textAlign: 'center' }}>
              {servings} {servings === 1 ? 'serving' : 'servings'}
            </T>
            <IconButton
              icon="plus-lg"
              label="More servings"
              bg={c.inset}
              onPress={() => setCooking(Math.min(8, servings + 1))}
            />
          </View>
          {(data.ingredients[String(servings)] ?? []).map((line) => (
            <View
              key={line.text}
              style={{ paddingVertical: 9, borderBottomWidth: 1, borderBottomColor: c.border }}
            >
              <T>
                {line.text}
                {line.note ? <T kind="small" muted>{`  ${line.note}`}</T> : null}
              </T>
            </View>
          ))}
        </View>

        <View style={{ gap: 10 }}>
          <T kind="heading">Steps</T>
          {data.steps.map((text, i) => (
            <View key={i} style={{ flexDirection: 'row', gap: 12 }}>
              <T kind="strong" color={c.goldText} style={{ width: 18, lineHeight: 24 }}>
                {i + 1}
              </T>
              <T style={{ flex: 1 }}>{text}</T>
            </View>
          ))}
        </View>
        {data.tip ? (
          <Card>
            <T kind="label" muted>
              Tip
            </T>
            <T>{data.tip}</T>
          </Card>
        ) : null}
      </Page>

      <Sheet open={eating} onClose={() => setEating(false)} title="How much did you eat?">
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
          {AMOUNTS.map(([n, label]) => (
            <Chip key={n} label={label} on={n === amount} onPress={() => setAmount(n)} />
          ))}
        </View>
        <T muted>
          About {Math.round((data.kcal * amount) / 5) * 5} kcal ·{' '}
          {Math.round(data.protein * amount)} g protein
        </T>
        <Button
          title="Add to today"
          onPress={() => {
            add(helping(data, amount, newEntryId()));
            setEating(false);
            router.dismissTo({ pathname: '/food', params: { tab: 'today' } });
          }}
        />
      </Sheet>
    </>
  );
}
