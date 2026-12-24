import { memo, useEffect, useMemo } from 'react';
import Animated, {
  cancelAnimation,
  Easing,
  ReduceMotion,
  SharedValue,
  useAnimatedProps,
  useSharedValue,
  withDelay,
  withRepeat,
  withSequence,
  withTiming,
} from 'react-native-reanimated';
import Svg, { Path, PathProps } from 'react-native-svg';

import { pose } from '@/lib/motion';
import { FIGURE, shade, useTheme, vivid } from '@/lib/theme';
import type { Figure, FigureShape } from '@/lib/types';

const AnimatedPath = Animated.createAnimatedComponent(Path);
/** Rests at the end of a movement: a beat, or a while for something you hold. */
const [BEAT, HOLD] = [1, 14];

type Props = {
  figure: Figure;
  /** The shirt: the exercise's muscle colour. */
  color: string;
  playing?: boolean;
  /** Standing still, which drawn pose (0 is the start). */
  still?: number;
  width?: number | string;
  height?: number | string;
};

/** Someone doing the exercise, from start to end and back. The website plays the same
    drawing; here the phone moves the numbers itself, off the JavaScript thread. */
export const FormFigure = memo(function FormFigure(props: Props) {
  const { figure, playing = false, still = 0, width = '100%', height = '100%' } = props;
  const { dark } = useTheme();
  const at = useSharedValue(still);
  const last = Math.max(1, ...figure.shapes.map((s) => (s.n?.length ?? 1) - 1));

  useEffect(() => {
    if (!playing) return;
    const step = figure.step * 1000;
    const never = ReduceMotion.Never; // `playing` already follows the phone's setting
    const go = { duration: step * last, easing: Easing.linear, reduceMotion: never };
    const there = withDelay(step * BEAT, withTiming(last, go), never);
    const back = withDelay(step * (figure.hold ? HOLD : BEAT), withTiming(0, go), never);
    at.set(withRepeat(withSequence(never, there, back), -1, false, undefined, never));
    return () => cancelAnimation(at);
  }, [playing, figure, last, at]);

  const shirt = vivid(props.color, dark);
  const paint = useMemo(() => {
    const colors: Record<string, string> = {
      ...FIGURE[dark ? 'dark' : 'light'],
      shirt,
      'shirt-far': shade(props.color, 0.26),
      accent: shirt,
    };
    return (s: FigureShape): PathProps => ({
      fill: s.fill ? colors[s.fill] : 'none',
      ...(s.stroke && {
        stroke: colors[s.stroke],
        strokeWidth: s.width,
        strokeLinecap: s.round ? 'round' : 'butt',
        strokeLinejoin: 'round',
      }),
    });
  }, [dark, shirt, props.color]);

  return (
    <Svg width={width} height={height} viewBox={figure.box.join(' ')}>
      {figure.shapes.map((s, i) =>
        s.n ? (
          <Moving key={i} d={s.d} frames={s.n} at={at} paint={paint(s)} />
        ) : (
          <Path key={i} d={s.d} {...paint(s)} />
        ),
      )}
    </Svg>
  );
});

function Moving(props: {
  d: string;
  frames: number[][];
  at: SharedValue<number>;
  paint: PathProps;
}) {
  const { d, frames, at, paint } = props;
  const parts = useMemo(() => d.split('%'), [d]);
  const moving = useAnimatedProps(() => ({ d: pose(parts, frames, at.get()) }));
  return <AnimatedPath animatedProps={moving} {...paint} />;
}
