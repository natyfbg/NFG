import { View } from 'react-native';

import { shade, useTheme } from '@/lib/theme';
import type { ProgramCard } from '@/lib/types';

/** A week as seven little blocks, the training days in their color. */
export function WeekStrip(props: {
  days: NonNullable<ProgramCard['week']>;
  height?: number;
  gap?: number;
}) {
  const { c } = useTheme();
  const { days, height = 8, gap = 4 } = props;
  const at = (n: number) => days.find((d, i) => (d.day ?? i) === n);
  return (
    <View style={{ flexDirection: 'row', gap }}>
      {Array.from({ length: 7 }, (_, n) => {
        const day = at(n);
        return (
          <View
            key={n}
            style={{
              flex: 1,
              height,
              borderRadius: height / 2,
              backgroundColor: day ? shade(day.color) : `${c.text}1c`,
            }}
          />
        );
      })}
    </View>
  );
}
