import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { ScrollView, View, ViewStyle } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { GROUPS } from '@/art/mixer';
import { api } from '@/lib/api';
import { gutter, tint, useTheme } from '@/lib/theme';
import type { Mix } from '@/lib/types';
import { buzz } from '@/lib/workout';

import { BodyPicker } from './BodyPicker';
import { MOST } from './MixLine';
import { Modal } from './Modal';
import { NoSwipe } from './SwipeBack';
import { Button, Card, Chip, Footer, IconButton, T, Waiting } from './ui';

type Props = {
  open: boolean;
  onClose: () => void;
  /** The day it's for: "Friday". */
  day: string;
  level: string;
  env: string;
  onPick: (groups: string[]) => void;
};

/** The Muscle Mixer for one day of a program. */
export function MixPicker(props: Props) {
  return (
    <Modal
      visible={props.open}
      animationType="slide"
      onRequestClose={props.onClose}
      statusBarTranslucent
    >
      <NoSwipe>
        <Inside {...props} />
      </NoSwipe>
    </Modal>
  );
}

function Inside({ onClose, day, level, env, onPick }: Props) {
  const { c, dark } = useTheme();
  const edge = useSafeAreaInsets();
  const [picked, setPicked] = useState<string[]>([]);
  const { data, error, refetch, isPlaceholderData } = useQuery({
    queryKey: ['mix', level, env, picked],
    queryFn: () => api<Mix>('/mix', { query: { level, env, g: picked } }),
    enabled: picked.length > 0,
    placeholderData: keepPreviousData,
    gcTime: 30 * 60 * 1000,
  });
  const mix = picked.length ? data : undefined;
  const names = mix?.tiers.flatMap((t) => t.items.map((x) => x.name)) ?? [];
  const toggle = (key: string) => {
    buzz('tick');
    setPicked((old) =>
      old.includes(key) ? old.filter((k) => k !== key) : [...old, key].slice(-MOST),
    );
  };
  return (
    <View style={{ flex: 1, backgroundColor: c.bg, paddingTop: edge.top + 4 }}>
      <View style={head}>
        <T kind="heading" accessibilityRole="header" style={{ flex: 1 }} numberOfLines={1}>
          Mix for {day}
        </T>
        <IconButton icon="x-lg" label="Close" size={16} onPress={onClose} />
      </View>
      <ScrollView contentContainerStyle={{ paddingHorizontal: gutter, paddingBottom: 24, gap: 14 }}>
        <BodyPicker picked={picked} onTap={toggle} />
        <View style={row}>
          {GROUPS.map((g) => (
            <Chip
              key={g.key}
              label={g.label}
              dot={picked.includes(g.key) ? undefined : tint(g.color, dark)}
              fill={g.color}
              on={picked.includes(g.key)}
              onPress={() => toggle(g.key)}
            />
          ))}
        </View>
        {mix ? (
          <Card style={{ gap: 4, opacity: isPlaceholderData ? 0.5 : 1 }}>
            <T kind="strong">{mix.title}</T>
            <T kind="small" muted>
              {names.length
                ? names.join(' · ')
                : 'Nothing for this level and setting yet. Try another one.'}
            </T>
          </Card>
        ) : picked.length ? (
          <Waiting error={error} retry={refetch} />
        ) : (
          <T muted>Tap the muscles you want, on the body or below it.</T>
        )}
      </ScrollView>
      <Footer>
        <Button
          title={`Add to ${day}`}
          icon="plus-lg"
          disabled={!names.length || isPlaceholderData}
          onPress={() => onPick(picked)}
        />
      </Footer>
    </View>
  );
}

const row: ViewStyle = { flexDirection: 'row', flexWrap: 'wrap', gap: 8 };
const head: ViewStyle = {
  flexDirection: 'row',
  alignItems: 'center',
  paddingHorizontal: gutter,
  paddingBottom: 8,
};
