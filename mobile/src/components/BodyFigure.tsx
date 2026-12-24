import { memo } from 'react';
import { View } from 'react-native';
import Svg, { Path } from 'react-native-svg';

import { cropFor, drawn, layers, pickView, SPLIT_MUSCLES, View as Side, WHOLE } from '@/lib/figure';
import { radius, useTheme, vivid, wash } from '@/lib/theme';

type Props = {
  primary: string[];
  secondary?: string[];
  color: string;
  /** The helping muscles' own colour, instead of a lighter `color`. */
  help?: string;
  width: number;
  height?: number;
  /** Force a side, or the whole figure instead of a crop around the muscles. */
  view?: Side;
  whole?: boolean;
};

/** A plain figure with the muscles that work in colour. Drawn on the phone: no download. */
export const BodyFigure = memo(function BodyFigure(props: Props) {
  const { c, dark } = useTheme();
  const primary = drawn(props.primary);
  const secondary = drawn(props.secondary ?? []);
  const view = props.view ?? pickView(primary, secondary);
  const shape = layers(view, primary, secondary);
  const color = vivid(props.color, dark);
  return (
    <Svg
      width={props.width}
      height={props.height ?? props.width}
      viewBox={props.whole ? WHOLE[view] : cropFor(view, primary)}
    >
      <Path d={shape.base} fill={c.body} />
      {shape.support ? (
        <Path d={shape.support} fill={props.help ?? color} fillOpacity={props.help ? 1 : 0.42} />
      ) : null}
      {shape.main ? <Path d={shape.main} fill={color} /> : null}
    </Svg>
  );
});

/** The small square beside an exercise's name. */
export function Thumb({
  works,
  color,
  size = 56,
}: {
  works: { primary: string[]; secondary: string[] };
  color: string;
  size?: number;
}) {
  const theme = useTheme();
  return (
    <View
      style={{
        width: size,
        height: size,
        borderRadius: radius.sm,
        backgroundColor: color.startsWith('#') ? wash(color, theme) : theme.c.inset,
        overflow: 'hidden',
      }}
    >
      <BodyFigure {...works} color={color} width={size} />
    </View>
  );
}

export function SplitFigure({
  split,
  color,
  size,
}: {
  split: string;
  color: string;
  size: number;
}) {
  const { main, support } = SPLIT_MUSCLES[split] ?? { main: [], support: [] };
  return <BodyFigure primary={main} secondary={support} color={color} width={size} />;
}
