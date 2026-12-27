import { useMutation, useQueryClient } from '@tanstack/react-query';
import { View } from 'react-native';

import { api } from '@/lib/api';
import { localDay } from '@/lib/outbox';
import { useTheme } from '@/lib/theme';
import type { Calculator, WeeklyCheck as Check } from '@/lib/types';

import { Icon } from './Icon';
import { MacroName } from './Rings';
import { Button, Card, T } from './ui';

/** The scale says the calories are off: what it did, the new target, and two buttons. */
export function WeeklyCheck({ check }: { check: Check }) {
  const { c } = useTheme();
  const queries = useQueryClient();
  const answer = useMutation({
    mutationFn: (body: { use: number } | { keep: true }) =>
      api<Calculator>('/macros/check', { body: { ...body, date: localDay(new Date()) } }),
    onSuccess: (next) => queries.setQueryData(['targets'], next),
    onSettled: () => queries.invalidateQueries({ queryKey: ['food'] }),
  });
  const picked = answer.isPending ? answer.variables : undefined;
  return (
    <Card style={{ gap: 9, borderColor: c.gold }}>
      <T kind="heading">{check.title}</T>
      <T kind="small" muted>
        {check.text}
      </T>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', columnGap: 16, rowGap: 5 }}>
        {check.macros.map((m) => (
          <View
            key={m.key}
            accessible
            style={{ flexDirection: 'row', alignItems: 'center', gap: 5 }}
          >
            <MacroName name={m.key} label={m.label} />
            {m.from !== m.to ? (
              <>
                <T kind="small" muted>
                  {m.from}
                </T>
                <Icon name="arrow-right" size={10} color={c.muted} />
              </>
            ) : null}
            <T kind="label">{m.to} g</T>
          </View>
        ))}
      </View>
      <View style={{ flexDirection: 'row', gap: 10, marginTop: 3 }}>
        <Button
          title={check.yes}
          busy={!!picked && 'use' in picked}
          disabled={answer.isPending}
          style={{ flex: 1, paddingHorizontal: 10 }}
          onPress={() => answer.mutate({ use: check.adjust })}
        />
        <Button
          title={check.no}
          kind="line"
          busy={!!picked && 'keep' in picked}
          disabled={answer.isPending}
          style={{ flex: 1, paddingHorizontal: 10 }}
          onPress={() => answer.mutate({ keep: true })}
        />
      </View>
      {answer.error ? (
        <T kind="small" color={c.danger} accessibilityLiveRegion="polite">
          {answer.error.message}
        </T>
      ) : null}
    </Card>
  );
}
