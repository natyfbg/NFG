import { Pressable, View, ViewStyle } from 'react-native';

import { Colors, radius, useStyles, useTheme, wash } from '@/lib/theme';
import type { SessionCard } from '@/lib/types';

import { SplitFigure } from './BodyFigure';
import { T } from './ui';

/** A session: its name, a line or two under it, and its muscles at the right. Two in a row. */
export function SessionTile(props: {
  card: SessionCard;
  text: string;
  size: number;
  onPress: () => void;
  height?: number;
}) {
  const s = useStyles(make);
  const theme = useTheme();
  const { card, text, size, onPress, height = 94 } = props;
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={`${card.label}: ${card.covers}`}
      onPress={onPress}
      style={({ pressed }) => [
        s.card,
        { height, backgroundColor: wash(card.color, theme) },
        !theme.dark && { borderColor: 'transparent' },
        pressed && { opacity: 0.8 },
      ]}
    >
      <View style={s.figure} pointerEvents="none">
        <SplitFigure split={card.split} color={card.color} size={size} />
      </View>
      <T kind="heading">{card.label}</T>
      <T kind="small" muted style={{ marginTop: 'auto', fontSize: 12, lineHeight: 16 }}>
        {text}
      </T>
    </Pressable>
  );
}

const make = (c: Colors) => ({
  card: {
    flexGrow: 1,
    flexBasis: '46%',
    paddingVertical: 12,
    paddingHorizontal: 14,
    overflow: 'hidden',
    borderRadius: radius.lg - 2,
    borderWidth: 1,
    borderColor: c.border,
    backgroundColor: c.surface,
  } as ViewStyle,
  figure: { position: 'absolute', right: -10, bottom: -4 } as ViewStyle,
});
