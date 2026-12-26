import { Pressable, ViewStyle } from 'react-native';

import { Colors, radius, useStyles, useTheme } from '@/lib/theme';

import { Icon } from './Icon';
import { T } from './ui';

/** The button beside a search box; says how many filters are on. */
export function FilterButton({ on, onPress }: { on: number; onPress: () => void }) {
  const s = useStyles(make);
  const { c } = useTheme();
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={on ? `Filters, ${on} on` : 'Filters'}
      onPress={onPress}
      style={({ pressed }) => [
        s.button,
        on ? { backgroundColor: c.ink, borderColor: c.ink } : null,
        pressed && { opacity: 0.7 },
      ]}
    >
      <Icon name="sliders" size={18} color={on ? c.onInk : c.text} />
      {on ? (
        <T kind="label" color={c.onInk}>
          {on}
        </T>
      ) : null}
    </Pressable>
  );
}

const make = (c: Colors) => ({
  button: {
    minWidth: 52,
    minHeight: 50,
    paddingHorizontal: 12,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 7,
    borderRadius: radius.pill,
    borderWidth: 1,
    borderColor: c.borderStrong,
    backgroundColor: c.surface,
  } as ViewStyle,
});
