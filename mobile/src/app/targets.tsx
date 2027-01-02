import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useRouter } from 'expo-router';
import { ReactNode, useState } from 'react';
import { Pressable, View, ViewStyle } from 'react-native';

import { GOAL_MACROS } from '@/art/library';
import { SourcesLink } from '@/components/SourcesLink';
import { Button, Card, Field, Page, Segmented, Sheet, T, Title, Waiting } from '@/components/ui';
import { api, ApiError } from '@/lib/api';
import { maintenance, thousands } from '@/lib/format';
import { localDay } from '@/lib/outbox';
import { usePrefs } from '@/lib/prefs';
import { Colors, radius, useStyles, useTheme } from '@/lib/theme';
import type { Calculator, Macros, Option } from '@/lib/types';

const KEY = ['targets'];
const pairs = (list: Option[]) => list.map((o): [string, string] => [o.key, o.label]);

/** What the server said about each answer ("Enter an age from 18 to 90"). */
const problems = (e: Error | null): Record<string, string> =>
  ((e as ApiError | null)?.body as { error?: { fields?: Record<string, string> } } | undefined)
    ?.error?.fields ?? {};

/** Calories and macros for a goal: a few questions once, then yours to change. */
export default function Targets() {
  const { c } = useTheme();
  const queries = useQueryClient();
  const [asking, setAsking] = useState(false);
  const [byHand, setByHand] = useState(false);
  /** They just answered the questions: this is what they get. */
  const [fresh, setFresh] = useState(false);
  const router = useRouter();
  const { data, error, refetch } = useQuery({
    queryKey: KEY,
    queryFn: () => api<Calculator>('/macros/profile'),
  });
  const saved = (next: Calculator) => {
    queries.setQueryData(KEY, next);
    void queries.invalidateQueries({ queryKey: ['food'] });
  };
  const change = useMutation({
    mutationFn: (body: object) => api<Calculator>('/macros/targets', { body }),
    onSuccess: saved,
  });
  const forget = useMutation({
    mutationFn: () =>
      api<Calculator>('/macros/check', { body: { forget: true, date: localDay(new Date()) } }),
    onSuccess: saved,
  });

  if (!data) {
    return (
      <Page>
        <Waiting error={error} retry={refetch} />
      </Page>
    );
  }
  const { targets, options } = data;
  if (!targets || asking) {
    return (
      <Questions
        data={data}
        onSaved={(next) => {
          saved(next);
          setAsking(false);
          setFresh(true);
        }}
      />
    );
  }
  const goal = options.goals.find((g) => g.key === targets.goal);
  return (
    <Page top={<Title>Your targets</Title>}>
      <Segmented
        label="Goal"
        options={pairs(options.goals)}
        value={targets.goal}
        onChange={(v) => change.mutate({ goal: v })}
      />
      <Card style={{ gap: 14, opacity: change.isPending ? 0.5 : 1 }}>
        <View>
          <T kind="label" muted>
            {goal?.hint}
          </T>
          <T kind="big">
            {thousands(targets.kcal)} <T muted>kcal a day</T>
          </T>
        </View>
        <View style={{ flexDirection: 'row' }}>
          {(['protein', 'carbs', 'fat'] as const).map((k) => (
            <View key={k} style={{ flex: 1 }}>
              <T kind="heading">{targets[k]} g</T>
              <T kind="small" muted>
                {k}
              </T>
            </View>
          ))}
        </View>
        <T kind="small" muted>
          {targets.custom
            ? `Set by you. The calculator says ${thousands(targets.calculated.kcal)} kcal and ${targets.calculated.protein} g protein.`
            : maintenance(targets)}
        </T>
        {targets.adjusted && !targets.custom ? (
          <Button
            title="Back to the formula"
            kind="quiet"
            icon="arrow-counterclockwise"
            busy={forget.isPending}
            onPress={() => forget.mutate()}
          />
        ) : null}
      </Card>
      {change.error && !byHand ? (
        <T kind="small" color={c.danger}>
          {change.error.message}
        </T>
      ) : null}
      <Button
        title={fresh ? 'Use these targets' : 'Done'}
        icon="check-lg"
        busy={change.isPending}
        onPress={() => router.dismissTo({ pathname: '/food', params: { tab: 'today' } })}
      />
      <Button title="Change my answers" kind="line" onPress={() => setAsking(true)} />
      <Button title="Set them by hand" kind="line" onPress={() => setByHand(true)} />
      {targets.custom ? (
        <Button
          title="Back to the calculated ones"
          kind="quiet"
          onPress={() => change.mutate({ reset: true })}
        />
      ) : null}
      <Estimate />
      {byHand ? (
        <ByHand
          now={targets}
          errors={problems(change.error)}
          busy={change.isPending}
          onClose={() => {
            change.reset();
            setByHand(false);
          }}
          onSave={(body) => change.mutate(body, { onSuccess: () => setByHand(false) })}
        />
      ) : null}
    </Page>
  );
}

const Estimate = () => (
  <T kind="small" muted>
    An estimate for healthy adults. If you’re pregnant, under 18, or have a health condition or a
    history with food, check with a doctor or dietitian first. <SourcesLink />
  </T>
);

function ByHand(props: {
  now: Macros;
  errors: Record<string, string>;
  busy: boolean;
  onClose: () => void;
  onSave: (body: object) => void;
}) {
  const { now } = props;
  const [form, setForm] = useState({
    kcal: String(now.kcal),
    protein: String(now.protein),
    carbs: String(now.carbs),
    fat: String(now.fat),
  });
  const field = (key: keyof typeof form, label: string) => (
    <View style={{ flex: 1 }}>
      <Field
        label={label}
        value={form[key]}
        error={props.errors[key]}
        onChangeText={(v) => setForm({ ...form, [key]: v.replace(/\D/g, '') })}
        keyboardType="number-pad"
        maxLength={5}
      />
    </View>
  );
  return (
    <Sheet open onClose={props.onClose} title="Set your targets">
      <View style={{ flexDirection: 'row', gap: 10 }}>
        {field('kcal', 'Calories')}
        {field('protein', 'Protein (g)')}
      </View>
      <View style={{ flexDirection: 'row', gap: 10 }}>
        {field('carbs', 'Carbs (g)')}
        {field('fat', 'Fat (g)')}
      </View>
      <Button title="Save" busy={props.busy} onPress={() => props.onSave(form)} />
    </Sheet>
  );
}

function Questions({ data, onSaved }: { data: Calculator; onSaved: (next: Calculator) => void }) {
  const s = useStyles(make);
  const { c } = useTheme();
  const prefs = usePrefs();
  const was = data.profile;
  const [units, setUnits] = useState(was?.units ?? prefs.units);
  const text = (n: number | undefined) => (n === undefined ? '' : String(n));
  const [form, setForm] = useState({
    sex: was?.sex ?? '',
    age: text(was?.age),
    height_ft: text(was?.height_ft),
    height_in: text(was?.height_in),
    height_cm: text(was?.height_cm),
    weight_lb: text(was?.weight_lb),
    weight_kg: text(was?.weight_kg),
    activity: was?.activity ?? '',
    goal: was?.goal ?? GOAL_MACROS[prefs.goal] ?? 'maintain',
  });
  const save = useMutation({
    mutationFn: () =>
      api<Calculator>('/macros/profile', {
        body: { ...form, units, date: localDay(new Date()) },
      }),
    onSuccess: onSaved,
  });
  const errors = problems(save.error);
  const set = (key: keyof typeof form, value: string) => setForm({ ...form, [key]: value });
  const box = (key: keyof typeof form, label: string, error?: string) => (
    <View style={{ flex: 1 }}>
      <Field
        label={label}
        value={form[key]}
        error={error}
        onChangeText={(v) => set(key, v.replace(/[^\d.,]/g, ''))}
        keyboardType="decimal-pad"
        inputMode="decimal"
        maxLength={6}
      />
    </View>
  );
  const group = (label: string, children: ReactNode, error?: string) => (
    <View style={{ gap: 6 }}>
      <T kind="label">{label}</T>
      {children}
      {error ? (
        <T kind="small" color={c.danger}>
          {error}
        </T>
      ) : null}
    </View>
  );
  const imperial = units === 'imperial';
  return (
    <Page
      top={
        <View style={{ gap: 4 }}>
          <Title>Your targets</Title>
          <T muted>Six questions, then calories, protein, carbs and fat for your goal.</T>
        </View>
      }
    >
      {group(
        'Your goal',
        <Segmented
          label="Your goal"
          options={pairs(data.options.goals)}
          value={form.goal}
          onChange={(v) => set('goal', v)}
        />,
      )}
      {group(
        'Sex (it changes the formula)',
        <Segmented
          label="Sex"
          options={pairs(data.options.sexes)}
          value={form.sex}
          onChange={(v) => set('sex', v)}
        />,
        errors.sex,
      )}
      <Segmented
        label="Units"
        options={[
          ['imperial', 'Feet and pounds'],
          ['metric', 'Centimeters and kilos'],
        ]}
        value={units}
        onChange={setUnits}
      />
      <View style={{ flexDirection: 'row', gap: 10 }}>
        {box('age', 'Age', errors.age)}
        {imperial
          ? box('weight_lb', 'Weight (lb)', errors.weight)
          : box('weight_kg', 'Weight (kg)', errors.weight)}
      </View>
      <View style={{ flexDirection: 'row', gap: 10 }}>
        {imperial ? (
          <>
            {box('height_ft', 'Height (feet)', errors.height)}
            {box('height_in', 'and inches')}
          </>
        ) : (
          box('height_cm', 'Height (cm)', errors.height)
        )}
      </View>
      {group(
        'How active are you?',
        <View style={{ gap: 8 }} accessibilityRole="radiogroup">
          {data.options.activity.map((a) => {
            const on = a.key === form.activity;
            return (
              <Pressable
                key={a.key}
                accessibilityRole="radio"
                accessibilityState={{ checked: on }}
                onPress={() => set('activity', a.key)}
                style={[s.choice, on && { borderColor: c.text, borderWidth: 2, padding: 11 }]}
              >
                <T kind="strong">{a.label}</T>
                <T kind="small" muted>
                  {a.hint}
                </T>
              </Pressable>
            );
          })}
        </View>,
        errors.activity,
      )}
      {save.error && !Object.keys(errors).length ? (
        <T kind="small" color={c.danger}>
          {save.error.message}
        </T>
      ) : null}
      <Button title="Show my targets" busy={save.isPending} onPress={() => save.mutate()} />
      <Estimate />
    </Page>
  );
}

const make = (c: Colors) => ({
  choice: {
    padding: 12,
    borderRadius: radius.sm,
    borderWidth: 1,
    borderColor: c.border,
    backgroundColor: c.surface,
  } as ViewStyle,
});
