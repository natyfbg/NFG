import { ReactNode } from 'react';
import { Pressable, View, ViewStyle } from 'react-native';

import { Colors, radius, useStyles, useTheme } from '@/lib/theme';

import { Icon } from './Icon';
import { T } from './ui';

/** A line that opens something: a name, what's to say about it, maybe a picture. */
export function LinkRow(props: {
  title: string;
  text: string[];
  picture?: ReactNode;
  onPress: () => void;
}) {
  const s = useStyles(make);
  const { c } = useTheme();
  return (
    <Pressable
      accessibilityRole="button"
      onPress={props.onPress}
      style={({ pressed }) => [s.row, pressed && { opacity: 0.7 }]}
    >
      {props.picture}
      <View style={{ flex: 1, gap: 2 }}>
        <T kind="strong" numberOfLines={2}>
          {props.title}
        </T>
        <T kind="small" muted>
          {props.text.filter(Boolean).join(' · ')}
        </T>
      </View>
      <Icon name="chevron-right" size={14} color={c.muted} />
    </Pressable>
  );
}

const make = (c: Colors) => ({
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    minHeight: 72,
    padding: 10,
    paddingRight: 14,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: c.border,
    backgroundColor: c.surface,
  } as ViewStyle,
});
