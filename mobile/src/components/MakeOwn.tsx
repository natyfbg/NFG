import { View, ViewStyle } from 'react-native';

import type { SaveFrom } from '@/lib/saved';
import { useSaved } from '@/lib/saved';
import { Colors, useStyles } from '@/lib/theme';

import { SaveWorkout } from './SaveWorkout';
import { T } from './ui';

/** Under a workout: a copy of it that's theirs to change. */
export function MakeOwn({ from, id }: { from: SaveFrom; id?: string }) {
  const s = useStyles(make);
  const { data } = useSaved();
  if (!data) return null;
  return (
    <View style={s.box}>
      <View style={{ flex: 1 }}>
        <T kind="strong">Make it your own</T>
        <T kind="small" muted>
          Save a copy you can change
        </T>
      </View>
      <SaveWorkout small title="Save a copy" key={id ?? JSON.stringify(from)} from={from} />
    </View>
  );
}

const make = (c: Colors) => ({
  box: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    padding: 14,
    borderRadius: 18,
    borderWidth: 1,
    borderStyle: 'dashed',
    borderColor: c.borderStrong,
  } as ViewStyle,
});
