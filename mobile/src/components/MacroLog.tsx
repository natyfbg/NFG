import { ReactNode, useEffect, useRef, useState } from 'react';
import { TextInputInstance, useWindowDimensions, View } from 'react-native';

import { type Form, typed } from '@/lib/diary';
import { newEntryId, useDiary } from '@/lib/food';
import { thousands } from '@/lib/format';
import type { FoodDay, FoodEntry } from '@/lib/types';

import { type MacroKey, MACRO_NAMES } from './Rings';
import { Button, Field, PopUp, T } from './ui';

const BLANK: Form = { name: '', kcal: '', protein: '', carbs: '', fat: '' };
const UNDO = 8000;

/** Log grams without leaving the page: tapping Protein, Carbs or Fat (`children` gets what to
    call) opens a small form with that one ready to type in. */
export function MacroLog(props: {
  day: FoodDay;
  children: (pick: (key: MacroKey) => void) => ReactNode;
}) {
  const { day } = props;
  const { add, take } = useDiary();
  const tight = useWindowDimensions().width < 360;
  const [first, setFirst] = useState<MacroKey | null>(null);
  const [form, setForm] = useState(BLANK);
  const [problem, setProblem] = useState('');
  const [added, setAdded] = useState<FoodEntry | null>(null);
  const boxes = useRef<Partial<Record<MacroKey, TextInputInstance | null>>>({});
  useEffect(() => {
    if (!added) return;
    const timer = setTimeout(() => setAdded(null), UNDO);
    return () => clearTimeout(timer);
  }, [added]);

  const pick = (key: MacroKey) => {
    setForm(BLANK);
    setProblem('');
    setFirst(key);
  };
  const entry = typed(form, 'now');
  const save = () => {
    const line = typed(form, newEntryId());
    if ('problem' in line) return setProblem(line.problem);
    add(line);
    setAdded(line);
    setFirst(null);
  };
  // Sent already, it goes by the server's name for it.
  const mine = added && day.entries.find((e) => e.id === added.id || e.client === added.id);
  return (
    <>
      {props.children(pick)}
      {mine ? (
        <View
          accessibilityLiveRegion="polite"
          style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}
        >
          <T kind="small" muted style={{ flex: 1 }}>
            Added {grams(mine)}
          </T>
          <Button
            title="Undo"
            kind="line"
            small
            onPress={() => {
              take(mine.id);
              setAdded(null);
            }}
          />
        </View>
      ) : null}
      <PopUp
        open={!!first}
        onClose={() => setFirst(null)}
        onShow={() => first && boxes.current[first]?.focus()}
        title="Add to today"
      >
        <T kind="small" muted>
          How many grams did you have? Leave out what you don’t know.
        </T>
        <View style={{ flexDirection: 'row', gap: 10 }}>
          {MACRO_NAMES.map(([key, label]) => (
            <View key={key} style={{ flex: 1, gap: 4 }}>
              <Field
                ref={(box) => {
                  boxes.current[key] = box;
                }}
                label={`${label} (g)`}
                value={form[key]}
                onChangeText={(v) => {
                  setProblem('');
                  setForm({ ...form, [key]: v.replace(/[^\d.,]/g, '') });
                }}
                keyboardType="decimal-pad"
                inputMode="decimal"
                placeholder="0"
                maxLength={5}
                returnKeyType="done"
                onSubmitEditing={save}
              />
              <T kind="note" muted numberOfLines={1}>
                {Math.round(day.totals[key])}
                {day.targets ? ` of ${day.targets[key]}` : ''}
                {tight ? '' : ' so far'}
              </T>
            </View>
          ))}
        </View>
        {problem ? (
          <T kind="small" muted accessibilityLiveRegion="polite">
            {problem}
          </T>
        ) : null}
        <Button
          title={'problem' in entry ? 'Add' : `Add · ${thousands(entry.kcal)} kcal`}
          onPress={save}
        />
      </PopUp>
    </>
  );
}

/** "30 g protein, 12 g fat" */
const grams = (e: FoodEntry) =>
  MACRO_NAMES.filter(([key]) => e[key])
    .map(([key, label]) => `${Math.round(e[key])} g ${label.toLowerCase()}`)
    .join(', ');
