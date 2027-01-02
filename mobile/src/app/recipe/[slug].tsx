import { useQuery } from '@tanstack/react-query';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { useState } from 'react';
import { View } from 'react-native';

import { Heart } from '@/components/Heart';
import { Icon } from '@/components/Icon';
import { MACRO_NAMES, MacroName } from '@/components/Rings';
import { ShareAnd } from '@/components/ShareButton';
import { Button, Card, Chip, IconButton, Page, Sheet, T, Title, Waiting } from '@/components/ui';
import { api } from '@/lib/api';
import { helping } from '@/lib/diary';
import { newEntryId, useDiary, useFoodDay } from '@/lib/food';
import { legible, radius, useTheme } from '@/lib/theme';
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
const pill = { paddingHorizontal: 10, paddingVertical: 4, borderRadius: radius.pill } as const;
const step = {
  width: 26,
  height: 26,
  borderRadius: 13,
  alignItems: 'center',
  justifyContent: 'center',
} as const;
const tip = {
  flexDirection: 'row',
  gap: 10,
  padding: 14,
  borderRadius: radius.sm,
} as const;
const AMOUNTS: [number, string][] = [
  [0.5, 'Half'],
  [1, '1 serving'],
  [1.5, '1½ servings'],
  [2, '2 servings'],
  [3, '3 servings'],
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
  const strong = legible(data.color, theme);
  const servings = cooking ?? data.servings;
  const goals = data.goals.map((g) => GOALS[g]).filter(Boolean);
  const part = (of: number, whole: number) => Math.round((100 * of) / (whole || 1));
  return (
    <>
      <Page
        color={data.color}
        top={
          <View style={{ gap: 6 }}>
            <T kind="label" muted style={{ fontSize: 15 }}>
              {[data.meal_label, `${data.minutes} min`, data.wait].filter(Boolean).join(' · ')}
            </T>
            <Title
              action={
                <ShareAnd path={`/recipes/${data.slug}`}>
                  <Heart recipe={data.slug} />
                </ShareAnd>
              }
            >
              {data.name}
            </Title>
            {data.summary ? <T>{data.summary}</T> : null}
            {data.tag_labels.length ? (
              <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, paddingTop: 2 }}>
                {data.tag_labels.map((tag) => (
                  <View key={tag} style={[pill, { backgroundColor: c.surface }]}>
                    <T kind="note">{tag}</T>
                  </View>
                ))}
              </View>
            ) : null}
          </View>
        }
      >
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
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8, paddingTop: 4 }}>
            <Button
              title={AMOUNTS.find(([n]) => n === amount)?.[1] ?? ''}
              label="How much did you eat?"
              kind="line"
              opens
              style={{ flexGrow: 2, flexBasis: 132 }}
              onPress={() => setEating(true)}
            />
            <Button
              title="Add to today"
              icon="plus-lg"
              style={{ flex: 3 }}
              onPress={() => {
                add(helping(data, amount, newEntryId()));
                router.dismissTo({ pathname: '/food', params: { tab: 'today' } });
              }}
            />
          </View>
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
              style={{
                ...{ flexDirection: 'row', gap: 12, paddingVertical: 9 },
                ...{ borderBottomWidth: 1, borderBottomColor: c.border },
              }}
            >
              {line.item === undefined ? null : (
                <T kind="strong" style={{ width: 76, lineHeight: 24 }}>
                  {line.amount}
                </T>
              )}
              <T style={{ flex: 1 }}>
                {line.item ?? line.text}
                {line.note ? <T kind="small" muted>{`  (${line.note})`}</T> : null}
              </T>
            </View>
          ))}
        </View>

        <View style={{ gap: 10 }}>
          <T kind="heading">Method</T>
          {data.steps.map((text, i) => (
            <View key={i} style={{ flexDirection: 'row', gap: 12 }}>
              <View style={[step, { backgroundColor: strong }]}>
                <T kind="label" color={theme.dark ? c.bg : '#ffffff'}>
                  {i + 1}
                </T>
              </View>
              <T style={{ flex: 1 }}>{text}</T>
            </View>
          ))}
        </View>
        {data.tip ? (
          <View style={[tip, { backgroundColor: c.inset }]}>
            <View style={{ paddingTop: 2 }}>
              <Icon name="lightbulb" size={16} color={c.goldText} />
            </View>
            <T kind="small" style={{ flex: 1 }}>
              {data.tip}
            </T>
          </View>
        ) : null}
        <T kind="note" muted>
          Macros are worked out from the ingredients (USDA values) and rounded. Brands vary a
          little.
        </T>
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
        <Button title="Done" onPress={() => setEating(false)} />
      </Sheet>
    </>
  );
}
