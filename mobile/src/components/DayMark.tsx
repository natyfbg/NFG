import { View } from 'react-native';

import { on as textOn, useTheme, wash } from '@/lib/theme';

import { Icon } from './Icon';
import { T } from './ui';

/** A training day's number in its own colour: filled for the one it's about. */
export function DayMark(props: { n: number; color: string; on: boolean; done: boolean }) {
  const theme = useTheme();
  const { n, color, on, done } = props;
  const ink = on ? textOn(color) : theme.c.text;
  return (
    <View
      style={{
        ...{ width: 34, height: 34, borderRadius: 17 },
        ...{ alignItems: 'center', justifyContent: 'center' },
        backgroundColor: on ? color : wash(color, theme),
      }}
    >
      {done ? (
        <Icon name="check-lg" size={16} color={ink} />
      ) : (
        <T kind="strong" color={ink}>
          {n}
        </T>
      )}
    </View>
  );
}
