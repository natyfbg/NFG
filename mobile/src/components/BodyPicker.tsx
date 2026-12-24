import { memo, useRef } from 'react';
import { GestureResponderEvent, useWindowDimensions, View } from 'react-native';
import Svg, { Path } from 'react-native-svg';

import { GROUPS } from '@/art/mixer';
import { groupAt, groupShapes, type Side, toFigure, WHOLE } from '@/lib/figure';
import { gutter, useTheme, vivid } from '@/lib/theme';

import { Card, T } from './ui';

const COLOR = new Map(GROUPS.map((g) => [g.key, g.color]));
const SHAPES = { mf: groupShapes('mf'), mb: groupShapes('mb') };
const PAD = 12;
const tall = (width: number) => Math.round(width * 1.96);
/** How far beside a muscle a tap may land and still count, on the screen. */
const REACH = 16;
/** A finger that moved more than this was scrolling. */
const STILL = 10;

type Props = { picked: string[]; onTap: (group: string) => void };

/** The Muscle Mixer's body: tap a muscle on the front or the back. Screen readers get the
    same choices as buttons, in the Mixer's list. */
export function BodyPicker(props: Props) {
  const screen = useWindowDimensions();
  const width = Math.min((screen.width - 2 * gutter - 3 * PAD) / 2, 210);
  return (
    <Card style={{ padding: PAD, paddingBottom: 10 }}>
      <View
        accessibilityElementsHidden
        importantForAccessibility="no-hide-descendants"
        style={{ flexDirection: 'row', justifyContent: 'center', gap: PAD }}
      >
        <Half side="mf" name="Front" width={width} {...props} />
        <Half side="mb" name="Back" width={width} {...props} />
      </View>
    </Card>
  );
}

function Half({ side, name, width, picked, onTap }: Props & Size & { name: string }) {
  const height = tall(width);
  const down = useRef({ x: 0, y: 0 });
  const release = ({ nativeEvent: e }: GestureResponderEvent) => {
    if (Math.hypot(e.pageX - down.current.x, e.pageY - down.current.y) > STILL) return;
    const { x, y, scale } = toFigure(side, e.locationX, e.locationY, width, height);
    const group = groupAt(side, x, y, REACH / scale);
    if (group) onTap(group);
  };
  return (
    <View style={{ alignItems: 'center', gap: 4 }}>
      <View
        testID={`body-${side}`}
        onStartShouldSetResponder={() => true}
        onResponderGrant={({ nativeEvent: e }) => {
          down.current = { x: e.pageX, y: e.pageY };
        }}
        onResponderRelease={release}
        style={{ width, height }}
      >
        <MixFigure side={side} width={width} picked={picked} />
      </View>
      <T kind="small" muted>
        {name}
      </T>
    </View>
  );
}

type Size = { side: Side; width: number };

/** One side of the body, each picked muscle in its own colour. */
export const MixFigure = memo(function MixFigure(props: Size & { picked: string[] }) {
  const { c, dark } = useTheme();
  const { rest, groups } = SHAPES[props.side];
  return (
    // The taps belong to the box around it, so their place is always counted from its corner.
    <View pointerEvents="none">
      <Svg width={props.width} height={tall(props.width)} viewBox={WHOLE[props.side]}>
        <Path d={rest} fill={c.inset} />
        {groups.map(([key, d]) => (
          <Path
            key={key}
            d={d}
            fill={props.picked.includes(key) ? vivid(COLOR.get(key)!, dark) : c.body}
          />
        ))}
      </Svg>
    </View>
  );
});
